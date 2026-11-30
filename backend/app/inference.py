"""Private local inference service. No ledger access or production test doubles."""

from contextlib import asynccontextmanager
import gc
import json
import os
from pathlib import Path
import threading
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from .config import flag
from .voice_languages import InputLanguage
from .providers.downloads import initialize, MANIFEST
from .schemas import INTERPRETER_SYSTEM, Proposal
from .providers.structured import parse_local_proposal
from .speech_text import speech_text
from .streams import ManagedStream


class Engine:
    def __init__(self):
        self.root = Path(os.getenv("MODEL_CACHE", ".local/models"))
        self.threads = max(1, min(int(os.getenv("INFERENCE_THREADS", "4")), 32))
        self.device = os.getenv("INFERENCE_DEVICE", "cpu")
        if self.device not in ("cpu", "cuda"):
            raise ValueError("INFERENCE_DEVICE must be cpu or cuda")
        residency = os.getenv("KEEP_MODELS_LOADED", "auto").lower()
        if residency not in ("true", "false", "auto"):
            raise ValueError("KEEP_MODELS_LOADED must be auto, true or false")
        available = 0
        if hasattr(os, "sysconf"):
            available = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
            memory_info = Path("/proc/meminfo")
            if memory_info.is_file():
                for line in memory_info.read_text().splitlines():
                    if line.startswith("MemAvailable:"):
                        available = min(available, int(line.split()[1]) * 1024)
            limit = Path("/sys/fs/cgroup/memory.max")
            if limit.is_file() and limit.read_text().strip().isdigit():
                used = Path("/sys/fs/cgroup/memory.current")
                available = min(
                    available,
                    int(limit.read_text().strip())
                    - (int(used.read_text()) if used.is_file() else 0),
                )
        self.keep = (
            residency == "true" or residency == "auto" and available >= 14 * 1024**3
        )
        if self.device == "cuda" and residency == "auto":
            import torch

            self.keep = (
                torch.cuda.is_available()
                and torch.cuda.mem_get_info()[0] >= 12 * 1024**3
            )
        self.status = {
            "state": "initializing",
            "residency": "resident" if self.keep else "sequential",
            "roles": {
                k: {"state": "initializing", "model": v["repo"]}
                for k, v in MANIFEST.items()
                if k != "snac"
            },
        }
        self.lock = threading.Lock()
        self.initialization_lock = threading.Lock()
        self.models = {}

    def prepare(self):
        if not self.initialization_lock.acquire(blocking=False):
            return
        try:
            self.status["state"] = "initializing"
            initialize(self.root, self.report)
            self.status["state"] = "ready"
        except Exception:
            self.status["state"] = "error"
            self.status["message"] = (
                "Model initialization failed. Check network, free storage and inference logs, then restart to retry."
            )
            for role in self.status["roles"].values():
                if role["state"] != "ready":
                    role["state"] = "error"
        finally:
            self.initialization_lock.release()

    def report(self, role, state, filename, percent):
        # Playback needs both the voice weights and codec. Downloads run in manifest order.
        if role == "tts" and state == "ready":
            state, filename, percent = "initializing", "Preparing audio codec", 0
        if role == "snac":
            role = "tts"
        self.status["roles"][role].update(state=state, file=filename, percent=percent)

    def require(self, role):
        if self.status["roles"][role]["state"] != "ready":
            raise HTTPException(503, "Local models are initializing or unavailable.")

    def release(self):
        if not self.keep:
            for name, model in self.models.items():
                if name in ("nlu", "tts"):
                    model.close()
            self.models.clear()
            gc.collect()
            if self.device == "cuda":
                import torch

                torch.cuda.empty_cache()

    def llama(self, role):
        if role not in self.models:
            from llama_cpp import Llama

            filename = MANIFEST[role]["files"][0]["name"]
            self.models[role] = Llama(
                model_path=str(self.root / role / filename),
                n_ctx=4096,
                n_batch=64,
                n_threads=self.threads,
                n_threads_batch=self.threads,
                n_gpu_layers=-1 if self.device == "cuda" else 0,
                verbose=False,
            )
        return self.models[role]

    def transcribe(self, pcm, language):
        import numpy as np
        from faster_whisper import WhisperModel

        with self.lock:
            try:
                if "stt" not in self.models:
                    self.models["stt"] = WhisperModel(
                        str(self.root / "stt"),
                        device=self.device,
                        compute_type="int8" if self.device == "cpu" else "float16",
                        cpu_threads=self.threads,
                        num_workers=1,
                    )
                audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
                segments, _ = self.models["stt"].transcribe(
                    audio,
                    language=language.split("-")[0],
                    task="transcribe",
                    beam_size=3,
                    vad_filter=True,
                    condition_on_previous_text=False,
                    temperature=0,
                )
                return " ".join(
                    segment.text.strip()
                    for segment in segments
                    if segment.no_speech_prob < 0.75
                ).strip()
            finally:
                self.release()

    def interpret(self, body):
        with self.lock:
            try:
                model = self.llama("nlu")
                specification = Proposal.model_json_schema()
                # Copying exact values is enough for provenance; the adapter supplies
                # evidence from those same input spans, reducing repeated generation.
                specification["$defs"]["Change"]["properties"].pop("evidence")
                specification["$defs"]["Change"]["required"].remove("evidence")
                schema = json.dumps(
                    specification, ensure_ascii=False, separators=(",", ":")
                )
                system = INTERPRETER_SYSTEM.replace(
                    "Each change's evidence must be an exact substring of CURRENT TURN. value must copy",
                    "Each change's value must be an exact substring of CURRENT TURN. Copy",
                )
                system += (
                    "\nDo not output evidence keys; exact value spans establish evidence. OUTPUT JSON SCHEMA: "
                    + schema
                )
                for attempt in range(2):
                    retry = (
                        ""
                        if not attempt
                        else "\nPrevious output was invalid. Return one complete JSON object matching the schema, without commentary."
                    )
                    result = model.create_chat_completion(
                        messages=[
                            {"role": "system", "content": system + retry},
                            {
                                "role": "user",
                                "content": json.dumps(body, ensure_ascii=False),
                            },
                        ],
                        temperature=0,
                        max_tokens=450,
                    )
                    try:
                        choice = result["choices"][0]
                        if choice["finish_reason"] == "length":
                            raise ValueError(
                                "Interpretation exceeded its bounded output"
                            )
                        return parse_local_proposal(
                            choice["message"]["content"], body["text"]
                        )
                    except (ValueError, KeyError):
                        if attempt:
                            raise
            finally:
                self.release()

    def speech(self, text, language, cancelled=None):
        import numpy as np
        import torch
        from snac import SNAC

        text = speech_text(text, language)
        with self.lock:
            try:
                if cancelled is not None and cancelled.is_set():
                    return
                torch.set_num_threads(self.threads)
                model = self.llama("tts")
                if "snac" not in self.models:
                    self.models["snac"] = (
                        SNAC.from_pretrained(str(self.root / "snac"))
                        .to(self.device)
                        .eval()
                    )
                codec = self.models["snac"]
                label = {"ta-IN": "Tamil", "hi-IN": "Hindi", "en-IN": "English"}[
                    language
                ]
                prompt = (
                    [128259]
                    + model.tokenize(f"{label} (Female): {text}".encode(), add_bos=True)
                    + [128009, 128260]
                )
                codes, emitted = [], 0

                def decode(end):
                    nonlocal emitted
                    start = max(0, emitted - 4)
                    block = codes[start * 7 : end * 7]
                    layers = [[], [], []]
                    for offset in range(0, len(block), 7):
                        group = block[offset : offset + 7]
                        values = [
                            token - 128266 - level * 4096
                            for level, token in enumerate(group)
                        ]
                        if any(v < 0 or v >= 4096 for v in values):
                            raise ValueError("Invalid generated audio codes")
                        layers[0].append(values[0])
                        layers[1].extend([values[1], values[4]])
                        layers[2].extend([values[2], values[3], values[5], values[6]])
                    with torch.inference_mode():
                        samples = (
                            codec.decode(
                                [
                                    torch.tensor(layer, device=self.device).unsqueeze(0)
                                    for layer in layers
                                ]
                            )
                            .squeeze()
                            .cpu()
                            .numpy()
                        )
                    step = len(samples) // (end - start)
                    # Keep one group for right context except at end of stream.
                    ready = end - 1
                    output = samples[(emitted - start) * step : (ready - start) * step]
                    emitted = ready
                    return (np.clip(output, -1, 1) * 32767).astype("<i2").tobytes()

                for generated, token in enumerate(
                    model.generate(
                        prompt, temp=0.65, top_p=0.9, top_k=40, repeat_penalty=1.1
                    )
                ):
                    if cancelled is not None and cancelled.is_set():
                        return
                    if generated >= min(3000, 4096 - len(prompt) - 16):
                        raise ValueError(
                            "Speech exceeded its bounded output; shorten the response"
                        )
                    if token == 128258:
                        break
                    if token >= 128266:
                        codes.append(token)
                    if len(codes) >= 2800:
                        raise ValueError("Speech exceeded its bounded audio duration")
                    if len(codes) % 28 == 0 and len(codes) >= 28:
                        yield decode(len(codes) // 7)
                groups = len(codes) // 7
                codes = codes[: groups * 7]
                if groups > emitted:
                    # Final rendering supplies the final held group with a duplicate
                    # right-context group; decoded duration remains deterministic.
                    codes.extend(codes[-7:])
                    yield decode(groups + 1)
                if not groups:
                    raise ValueError("No speech was generated")
            finally:
                self.release()


engine = Engine()


@asynccontextmanager
async def lifespan(app):
    if flag("AUTO_INITIALIZE_MODELS", True):
        threading.Thread(target=engine.prepare, daemon=True).start()
    else:
        engine.status["state"] = "disabled"
        for role in engine.status["roles"].values():
            role["state"] = "disabled"
    yield


app = FastAPI(title="VoiceLedger local inference", lifespan=lifespan)


class InterpretationInput(BaseModel):
    text: str = Field(max_length=2000)
    context: dict
    language: InputLanguage


class SpeechInput(BaseModel):
    text: str = Field(min_length=1, max_length=1200)
    language: str


@app.get("/status")
def status():
    return engine.status


@app.post("/transcribe")
async def transcribe(request: Request, language: InputLanguage = "ta-IN"):
    engine.require("stt")
    raw = await request.body()
    if (
        len(raw) < 3200
        or len(raw) > 16000 * 2 * 60
        or len(raw) % 2
    ):
        raise HTTPException(422, "Expected bounded 16 kHz mono signed-16-bit PCM.")
    try:
        transcript = await run_in_threadpool(engine.transcribe, raw, language)
    except Exception:
        raise HTTPException(
            503,
            "Local speech recognition failed. Check runtime availability and retry.",
        ) from None
    return {"transcript": transcript}


@app.post("/interpret")
async def interpret(body: InterpretationInput):
    engine.require("nlu")
    try:
        return await run_in_threadpool(engine.interpret, body.model_dump())
    except (ValueError, KeyError):
        raise HTTPException(
            422,
            "The interpretation did not pass strict validation. Clarify the utterance.",
        ) from None
    except Exception:
        raise HTTPException(
            503, "Local interpretation failed. Check runtime availability and retry."
        ) from None


@app.post("/speech")
def speech(body: SpeechInput):
    engine.require("tts")
    if body.language not in ("ta-IN", "en-IN", "hi-IN"):
        raise HTTPException(422, "Unsupported language")
    cancelled = threading.Event()
    return ManagedStream(
        engine.speech(body.text, body.language, cancelled),
        on_close=cancelled.set,
        media_type="application/octet-stream",
        headers={"X-Audio-Sample-Rate": "24000"},
    )
