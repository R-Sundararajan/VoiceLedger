from __future__ import annotations

from collections import defaultdict, deque
from contextlib import asynccontextmanager
import hashlib
import ipaddress
from pathlib import Path
import secrets
import time
from urllib.parse import urlsplit
from uuid import uuid4
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from sqlalchemy import select, delete
from sqlalchemy.exc import OperationalError, TimeoutError as DatabaseTimeout
from starlette.concurrency import run_in_threadpool
import httpx
from .config import Settings
from .database import Database
from .domain import DomainError, Ledger
from .models import AuthSession, Draft, Operation, Turn
from .providers.client import Providers, ProviderError
from .schemas import (
    ConfirmRequest,
    TurnRequest,
    LoginRequest,
    ManualRequest,
    DraftTarget,
)
from .short_answers import interpret_short_answer, complete_explicit_amounts
from .http_limits import BoundedJSON
from .streams import ManagedStream
from .voice_languages import InputLanguage, language_options, reply_language


def create_app(settings=None, providers=None):
    settings = settings or Settings.from_env()
    db = Database(settings.database_path, settings.database_url)
    ledger = Ledger(db)
    inference = providers or Providers(settings)
    messages = {}
    rate_windows = defaultdict(deque)

    @asynccontextmanager
    async def lifespan(app):
        try:
            db.migrate()
            with db.session(write=True) as session:
                session.execute(
                    delete(AuthSession).where(AuthSession.expires_at < int(time.time()))
                )
                session.execute(
                    delete(Turn).where(Turn.created_at < int(time.time()) - 86400)
                )
            app.state.storage_ready = True
            yield
        finally:
            app.state.storage_ready = False
            db.engine.dispose()

    app = FastAPI(
        title="VoiceLedger",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.add_middleware(BoundedJSON)
    app.state.db, app.state.ledger = db, ledger
    app.state.storage_ready = False

    def check_network(connection):
        host = connection.client.host if connection.client else ""
        if settings.app_mode == "local":
            try:
                address = ipaddress.ip_address(host)
                proxy = bool(
                    settings.local_proxy_network
                    and address in ipaddress.ip_network(settings.local_proxy_network)
                )
                requested_host = urlsplit(
                    "//" + connection.headers.get("host", "")
                ).hostname
                local_host = requested_host == "localhost"
                try:
                    local_host = (
                        local_host
                        or ipaddress.ip_address(requested_host or "").is_loopback
                    )
                except ValueError:
                    pass
                if not address.is_loopback and not (proxy and local_host):
                    raise DomainError(
                        "Local mode is restricted to loopback. Configure hosted mode for phone/network access.",
                        "local_only",
                        403,
                    )
            except ValueError:
                raise DomainError("Local access is unavailable.", "local_only", 403)

    def origin_ok(connection):
        origin = connection.headers.get("origin")
        host = connection.headers.get("host", "")
        expected = (
            settings.public_origin.rstrip("/")
            if settings.app_mode == "hosted"
            else f"http://{host}"
        )
        if settings.app_mode == "hosted" and not expected.startswith("https://"):
            return False
        return bool(origin and origin.rstrip("/") == expected)

    def auth(connection, mutation=False):
        check_network(connection)
        raw = connection.cookies.get("voiceledger_session", "")
        if not raw or (
            settings.app_mode == "hosted" and not settings.owner_access_token.strip()
        ):
            raise DomainError("Sign in to continue.", "unauthorized", 401)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        with db.session() as session:
            owner = session.get(AuthSession, digest)
            if not owner or owner.expires_at < int(time.time()):
                raise DomainError("Sign in to continue.", "unauthorized", 401)
            if mutation and (
                not origin_ok(connection)
                or not secrets.compare_digest(
                    connection.headers.get("x-csrf-token", ""), owner.csrf
                )
            ):
                raise DomainError(
                    "Request origin or security token is invalid.", "csrf", 403
                )
            return owner

    def rate_limit(owner):
        window = rate_windows[owner.id]
        now = time.monotonic()
        while window and window[0] < now - 60:
            window.popleft()
        if len(window) >= 20:
            raise DomainError(
                "Too many requests. Wait a moment and try again.", "rate_limit", 429
            )
        window.append(now)

    def with_speech(owner, result):
        if settings.missing_sarvam_key("tts"):
            return {**result, "speech_id": None}
        now = time.time()
        for key in list(messages):
            if messages[key][3] < now - 300:
                del messages[key]
        result = dict(result)
        speech_id = str(uuid4())
        messages[speech_id] = (
            owner.id,
            result["response_text"],
            reply_language(result["language"]),
            now,
        )
        return {**result, "speech_id": speech_id}

    async def process(owner, body):
        rate_limit(owner)
        replay = await run_in_threadpool(
            ledger.replay, owner.business_id, owner.id, body
        )
        if replay:
            return with_speech(owner, replay)
        context = await run_in_threadpool(
            ledger.context, owner.business_id, owner.id, body
        )
        # No write occurs until a validated proposal reaches the deterministic engine.
        proposal = interpret_short_answer(
            body.text, context, body.language
        ) or await inference.interpret(body.text, context, body.language)
        proposal = complete_explicit_amounts(proposal, body.text)
        result = await run_in_threadpool(
            ledger.apply, owner.business_id, owner.id, body, proposal
        )
        return with_speech(owner, result)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "microphone=(self), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self' ws: wss:; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; frame-ancestors 'none'"
        )
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request, error):
        return JSONResponse(
            {"code": error.code, "message": error.message}, status_code=error.status
        )

    @app.exception_handler(ProviderError)
    async def provider_error(request, error):
        return JSONResponse(
            {"code": error.code, "message": error.message}, status_code=error.status
        )

    @app.exception_handler(OperationalError)
    @app.exception_handler(DatabaseTimeout)
    async def database_error(request, error):
        return JSONResponse(
            {
                "code": "storage_unavailable",
                "message": "Ledger storage is temporarily unavailable. Retry the same request.",
            },
            status_code=503,
        )

    @app.exception_handler(httpx.HTTPError)
    async def network_error(request, error):
        return JSONResponse(
            {
                "code": "provider_unavailable",
                "message": "Inference connection failed. Your confirmed records are safe; check model readiness and retry.",
            },
            status_code=503,
        )

    @app.exception_handler(ValidationError)
    async def interpretation_error(request, error):
        return JSONResponse(
            {
                "code": "invalid_interpretation",
                "message": "The interpretation was unclear. Please say it again.",
            },
            status_code=422,
        )

    @app.exception_handler(RequestValidationError)
    async def request_error(request, error):
        return JSONResponse(
            {
                "code": "invalid_request",
                "message": "Invalid request format or field value.",
            },
            status_code=422,
        )

    @app.get("/health/live")
    def live():
        return {"status": "alive"}

    @app.get("/health/ready")
    def ready():
        if not app.state.storage_ready:
            return JSONResponse({"status": "initializing"}, status_code=503)
        # Startup already verified PostgreSQL. Frequent platform probes must
        # allow hosted compute to sleep and leave connection checks to ledger requests.
        if not db.postgres:
            with db.session() as session:
                session.connection().exec_driver_sql("SELECT 1")
        return {"status": "ready"}

    @app.get("/api/bootstrap")
    async def bootstrap(request: Request):
        check_network(request)
        try:
            owner = auth(request)
            response = JSONResponse(
                {
                    "authenticated": True,
                    "csrf_token": owner.csrf,
                    **ledger.state(owner.business_id, owner.id),
                    **await inference.capabilities(),
                    "language": settings.default_language,
                    "voice_languages": language_options(),
                    "max_audio_seconds": settings.max_audio_seconds,
                    "vad_silence_ms": settings.vad_silence_ms,
                }
            )
        except DomainError as exc:
            if exc.status != 401:
                raise
            if settings.app_mode != "local":
                return {
                    "authenticated": False,
                    "login_required": True,
                    **await inference.capabilities(),
                }
            owner, token = new_session()
            response = JSONResponse(
                {
                    "authenticated": True,
                    "csrf_token": owner.csrf,
                    **ledger.state(owner.business_id, owner.id),
                    **await inference.capabilities(),
                    "language": settings.default_language,
                    "voice_languages": language_options(),
                    "max_audio_seconds": settings.max_audio_seconds,
                    "vad_silence_ms": settings.vad_silence_ms,
                }
            )
            response.set_cookie(
                "voiceledger_session",
                token,
                httponly=True,
                samesite="strict",
                secure=False,
                max_age=settings.session_ttl_hours * 3600,
            )
        return response

    def new_session():
        token = secrets.token_urlsafe(32)
        owner = AuthSession(
            id=hashlib.sha256(token.encode()).hexdigest(),
            business_id="owner",
            csrf=secrets.token_urlsafe(32),
            expires_at=int(time.time()) + settings.session_ttl_hours * 3600,
        )
        with db.session(write=True) as session:
            session.add(owner)
        return owner, token

    @app.post("/api/login")
    def login(request: Request, body: LoginRequest):
        check_network(request)
        if (
            not origin_ok(request)
            or not settings.owner_access_token.strip()
            or not secrets.compare_digest(
                body.token.encode(), settings.owner_access_token.encode()
            )
        ):
            raise DomainError(
                "Unable to sign in. Check the owner token and trusted origin.",
                "unauthorized",
                401,
            )
        owner, token = new_session()
        response = JSONResponse({"authenticated": True, "csrf_token": owner.csrf})
        response.set_cookie(
            "voiceledger_session",
            token,
            httponly=True,
            samesite="strict",
            secure=settings.app_mode == "hosted",
            max_age=settings.session_ttl_hours * 3600,
        )
        return response

    @app.get("/api/state")
    def state(request: Request):
        owner = auth(request)
        return ledger.state(owner.business_id, owner.id)

    @app.get("/api/capabilities")
    async def capabilities(request: Request):
        auth(request)
        return await inference.capabilities()

    @app.post("/api/turns")
    async def turn(request: Request, body: TurnRequest):
        return await process(auth(request, True), body)

    @app.post("/api/drafts/{draft_id}/confirm")
    def confirm(request: Request, draft_id: str, body: ConfirmRequest):
        owner = auth(request, True)
        operation = ledger.confirm(owner.business_id, owner.id, draft_id, body)
        return {"operation": operation, **ledger.state(owner.business_id, owner.id)}

    @app.post("/api/drafts/manual")
    def manual(request: Request, body: ManualRequest):
        owner = auth(request, True)
        return with_speech(owner, ledger.manual(owner.business_id, owner.id, body))

    @app.post("/api/drafts/cancel")
    def cancel(request: Request, body: DraftTarget):
        owner = auth(request, True)
        return ledger.cancel(owner.business_id, owner.id, body)

    @app.get("/api/invoices/{invoice_id}")
    def invoice_detail(request: Request, invoice_id: str):
        return ledger.detail(auth(request).business_id, invoice_id)

    @app.get("/api/operations/{key}")
    def operation(request: Request, key: str):
        owner = auth(request)
        with db.session() as session:
            result = session.scalar(
                select(Operation).where(
                    Operation.business_id == owner.business_id, Operation.key == key
                )
            )
            if not result:
                raise DomainError("Operation not found.", "not_found", 404)
            draft = session.get(Draft, result.draft_id)
            if draft.session_id != owner.id:
                raise DomainError("Operation not found.", "not_found", 404)
            return result.result

    @app.get("/api/speech/{speech_id}")
    async def speech(request: Request, speech_id: str):
        owner = auth(request)
        if settings.missing_sarvam_key("tts"):
            raise ProviderError(
                "Speech playback unavailable. API key not set.", "missing_key"
            )
        message = messages.get(speech_id)
        if not message or message[0] != owner.id or message[3] < time.time() - 300:
            raise DomainError(
                "Spoken response expired. Use repeat to hear the current summary.",
                "not_found",
                404,
            )
        rate_limit(owner)
        return ManagedStream(
            inference.speech(message[1], message[2]),
            media_type="application/octet-stream",
            headers={"X-Audio-Sample-Rate": "24000", "X-Audio-Encoding": "pcm_s16le"},
        )

    async def recognize(audio, language):
        if len(audio) < 3200 or len(audio) % 2:
            raise DomainError(
                "That recording was too short. Wait for Listening, then speak.",
                "no_speech",
            )
        transcript = await inference.transcribe(bytes(audio), language)
        if not transcript.strip() or len(transcript) > 2000:
            raise DomainError("Try a shorter, clear sentence.", "invalid_transcript")
        return transcript

    @app.post("/api/transcriptions")
    async def transcribe_recording(request: Request, language: InputLanguage):
        owner = auth(request, True)
        if settings.missing_sarvam_key("stt"):
            raise ProviderError(
                "Speech recognition unavailable. API key not set. Use structured entry.",
                "missing_key",
            )
        rate_limit(owner)
        if request.headers.get("content-type") != "application/octet-stream":
            raise DomainError("Expected 16 kHz mono PCM.", "audio_format", 415)
        audio = bytearray()
        async for chunk in request.stream():
            if len(audio) + len(chunk) > settings.max_audio_seconds * 32000:
                raise DomainError("Try a shorter sentence.", "request_too_large", 413)
            audio.extend(chunk)
        return {"text": await recognize(audio, language)}

    @app.websocket("/api/voice")
    async def voice(socket: WebSocket):
        try:
            owner = auth(socket)
            if not origin_ok(socket):
                raise DomainError("Invalid origin", "csrf", 403)
        except DomainError:
            await socket.close(code=1008)
            return
        await socket.accept()
        try:
            hello = await socket.receive_json()
            if not secrets.compare_digest(str(hello.get("csrf_token", "")), owner.csrf):
                await socket.close(code=1008)
                return
            if settings.missing_sarvam_key("stt"):
                await socket.send_json(
                    {
                        "type": "error",
                        "code": "missing_key",
                        "message": "Speech recognition unavailable. API key not set. Use structured entry.",
                    }
                )
                await socket.close(code=1008)
                return
            await socket.send_json({"type": "ready"})
            audio = bytearray()
            header = None
            while True:
                if owner.expires_at < int(time.time()):
                    await socket.close(code=1008)
                    break
                message = await socket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                if "bytes" in message and message["bytes"] is not None:
                    if not header:
                        await socket.close(code=1008)
                        break
                    audio.extend(message["bytes"])
                    if len(audio) > settings.max_audio_seconds * 32000:
                        await socket.send_json(
                            {
                                "type": "error",
                                "message": "The utterance is too long. Try a shorter sentence.",
                            }
                        )
                        audio.clear()
                        header = None
                    continue
                import json

                event = json.loads(message.get("text") or "{}")
                if event.get("type") == "begin":
                    header = TurnRequest(
                        text="voice",
                        draft_id=event.get("draft_id"),
                        turn_id=event["turn_id"],
                        expected_version=event["expected_version"],
                        language=event["language"],
                        summary_token=event.get("summary_token"),
                    )
                    audio.clear()
                elif event.get("type") == "end" and header:
                    try:
                        await socket.send_json({"type": "processing"})
                        transcript = await recognize(audio, header.language)
                        await socket.send_json(
                            {"type": "transcript", "text": transcript, "final": True}
                        )
                        header.text = transcript
                        result = await process(owner, header)
                        await socket.send_json({"type": "result", **result})
                    except (DomainError, ProviderError) as exc:
                        await socket.send_json(
                            {"type": "error", "message": exc.message, "code": exc.code}
                        )
                    except (httpx.HTTPError, ValidationError, ValueError):
                        await socket.send_json(
                            {
                                "type": "error",
                                "message": "Speech processing failed. Review the card and retry.",
                            }
                        )
                    finally:
                        audio.clear()
                        header = None
        except (WebSocketDisconnect, ValueError, KeyError):
            return

    frontend = Path(__file__).parents[2] / "frontend" / "dist"
    # Container assets are colocated with the application, native builds use repo root.
    if not frontend.is_dir():
        frontend = Path(__file__).parents[1] / "static"
    if frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app()
