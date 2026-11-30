import secrets
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.providers import client as provider_client


def test_hosted_manual_entry_without_inference(database_options, monkeypatch):
    def unexpected_ai_client(*args, **kwargs):
        raise AssertionError(
            "A keyless, cloud-only deployment attempted to contact an inference provider"
        )

    monkeypatch.setattr(provider_client.httpx, "AsyncClient", unexpected_ai_client)
    origin = "https://ledger.example"
    settings = Settings(
        **database_options,
        app_mode="hosted",
        public_origin=origin,
        owner_access_token=secrets.token_urlsafe(32),
        stt_provider="sarvam",
        nlu_provider="sarvam",
        tts_provider="sarvam",
    )
    app = create_app(settings)
    with TestClient(app, base_url=origin) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 200
        if app.state.db.postgres:

            def unexpected_health_session(*args, **kwargs):
                raise AssertionError("Readiness probes must not wake hosted PostgreSQL")

            with monkeypatch.context() as readiness:
                readiness.setattr(app.state.db, "session", unexpected_health_session)
                assert client.get("/health/ready").json() == {"status": "ready"}
        boot = client.get("/api/bootstrap").json()
        assert boot["login_required"] and not boot["authenticated"]
        assert boot["local"]["state"] == "disabled"
        assert {
            role: state["state"] for role, state in boot["integrations"].items()
        } == {
            "stt": "missing_key",
            "nlu": "missing_key",
            "tts": "missing_key",
        }
        assert client.get("/api/state").status_code == 401
        assert (
            client.post(
                "/api/drafts/manual", json={"expected_version": 0, "fields": {}}
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/login", headers={"Origin": origin}, json={"token": "தமிழ்"}
            ).status_code
            == 401
        )
        login = client.post(
            "/api/login",
            json={"token": settings.owner_access_token},
            headers={"Origin": origin},
        )
        assert login.status_code == 200
        assert all(
            flag in login.headers["set-cookie"].lower()
            for flag in ("httponly", "secure", "samesite=strict")
        )
        headers = {"Origin": origin, "X-CSRF-Token": login.json()["csrf_token"]}
        assert client.get("/api/capabilities").json()["local"]["state"] == "disabled"

        with client.websocket_connect(
            "wss://ledger.example/api/voice", headers={"Origin": origin}
        ) as voice:
            voice.send_json({"csrf_token": headers["X-CSRF-Token"]})
            assert voice.receive_json()["code"] == "missing_key"
        turn = client.post(
            "/api/turns",
            headers=headers,
            json={
                "text": "Finished a repair for Meena",
                "turn_id": str(uuid4()),
                "expected_version": 0,
            },
        )
        assert turn.status_code == 503 and turn.json()["code"] == "missing_key"
        assert client.get("/api/speech/unavailable").json()["code"] == "missing_key"
        transcription = client.post(
            "/api/transcriptions?language=ta-IN",
            headers={**headers, "Content-Type": "application/octet-stream"},
            content=b"\0\0" * 4000,
        )
        assert (
            transcription.status_code == 503
            and transcription.json()["code"] == "missing_key"
        )

        entry = {
            "expected_version": 0,
            "fields": {
                "customer": "Demo Workshop",
                "service": "Filter repair",
                "billed": "800.50",
                "received": "500",
                "method": "cash",
                "material": "125",
            },
        }
        rejected = client.post(
            "/api/drafts/manual",
            headers={**headers, "Origin": "https://other.example"},
            json=entry,
        )
        assert rejected.status_code == 403
        review = client.post("/api/drafts/manual", headers=headers, json=entry)
        assert review.status_code == 200, review.text
        reviewed = review.json()
        assert reviewed["speech_id"] is None
        assert client.get("/api/state").json()["records"] == []
        draft = reviewed["draft"]
        confirmed = client.post(
            f"/api/drafts/{draft['id']}/confirm",
            headers=headers,
            json={
                "expected_version": draft["version"],
                "summary_token": draft["summary_token"],
                "idempotency_key": str(uuid4()),
            },
        )
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["operation"]["outstanding_paise"] == 30050
        settings.owner_access_token = ""
        assert client.get("/api/state").status_code == 401


def test_render_external_origin_is_used_only_as_fallback(monkeypatch):
    monkeypatch.setenv("APP_MODE", "hosted")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://demo.onrender.com")
    monkeypatch.delenv("PUBLIC_ORIGIN", raising=False)
    assert Settings.from_env().public_origin == "https://demo.onrender.com"
    monkeypatch.setenv("PUBLIC_ORIGIN", "https://ledger.example")
    assert Settings.from_env().public_origin == "https://ledger.example"
