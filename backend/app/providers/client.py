import io
import json
import wave
import httpx
from ..config import Settings
from ..schemas import INTERPRETER_SYSTEM, Proposal


class ProviderError(Exception):
    def __init__(
        self,
        message="Inference is unavailable. Check model readiness and retry.",
        code="provider_unavailable",
        status=503,
    ):
        self.message, self.code, self.status = message, code, status


class Providers:
    def __init__(self, settings: Settings):
        self.settings = settings

    def client(self, provider):
        # Private inference traffic should go directly to the configured worker.
        return httpx.AsyncClient(
            timeout=self.settings.provider_timeout_seconds,
            trust_env=provider != "local",
        )

    def headers(self):
        key = self.settings.sarvam_api_key.strip()
        if not key:
            raise ProviderError(
                "Voice AI unavailable. API key not set. Use structured entry.",
                "missing_key",
            )
        return {"api-subscription-key": key}

    async def capabilities(self):
        providers = {
            role: getattr(self.settings, f"{role}_provider")
            for role in ("stt", "nlu", "tts")
        }
        local = {"state": "disabled", "roles": {}}
        if "local" in providers.values():
            local["state"] = "unavailable"
            try:
                async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
                    response = await client.get(self.settings.inference_url + "/status")
                    response.raise_for_status()
                    local = response.json()
            except (httpx.HTTPError, ValueError):
                pass
        result = {}
        for role, provider in providers.items():
            result[role] = {
                "provider": provider,
                **(
                    local.get("roles", {}).get(role, {"state": local["state"]})
                    if provider == "local"
                    else {
                        "state": "missing_key"
                        if self.settings.missing_sarvam_key(role)
                        else "configured"
                    }
                ),
            }
        return {"integrations": result, "local": local}

    async def transcribe(self, pcm: bytes, language: str):
        provider = self.settings.stt_provider
        local = provider == "local"
        headers = None if local else self.headers()
        async with self.client(provider) as client:
            if local:
                response = await client.post(
                    self.settings.inference_url + "/transcribe",
                    content=pcm,
                    params={"language": language},
                    headers={"Content-Type": "application/octet-stream"},
                )
            else:
                output = io.BytesIO()
                with wave.open(output, "wb") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(16000)
                    wav.writeframes(pcm)
                response = await client.post(
                    "https://api.sarvam.ai/speech-to-text",
                    headers=headers,
                    data={
                        "model": self.settings.sarvam_stt_model,
                        "mode": self.settings.sarvam_stt_mode,
                        "language_code": language,
                    },
                    files={"file": ("utterance.wav", output.getvalue(), "audio/wav")},
                )
            if not response.is_success:
                raise ProviderError(
                    "Speech recognition failed. Check voice services and try again."
                )
            text = response.json().get("transcript", "").strip()
            if not text:
                raise ProviderError(
                    "No clear speech was detected. Try again closer to the microphone.",
                    "no_speech",
                )
            return text

    async def interpret(self, text: str, context: dict, language: str):
        body = {"text": text, "context": context, "language": language}
        provider = self.settings.nlu_provider
        local = provider == "local"
        headers = None if local else self.headers()
        async with self.client(provider) as client:
            if local:
                response = await client.post(
                    self.settings.inference_url + "/interpret", json=body
                )
                if response.status_code == 422:
                    raise ProviderError(
                        "The interpretation was unclear. Please say it again.",
                        "invalid_interpretation",
                        422,
                    )
                if not response.is_success:
                    raise ProviderError()
                return Proposal.model_validate(response.json())
            response = await client.post(
                "https://api.sarvam.ai/v1/chat/completions",
                headers=headers,
                json={
                    "model": self.settings.sarvam_nlu_model,
                    "messages": [
                        {"role": "system", "content": INTERPRETER_SYSTEM},
                        {
                            "role": "user",
                            "content": json.dumps(body, ensure_ascii=False),
                        },
                    ],
                    "max_tokens": 600,
                    "temperature": 0.1,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "ledger_interpretation",
                            "strict": True,
                            "schema": Proposal.model_json_schema(),
                        },
                    },
                },
            )
            if not response.is_success:
                raise ProviderError()
            return Proposal.model_validate_json(
                response.json()["choices"][0]["message"]["content"]
            )

    async def speech(self, text, language):
        provider = self.settings.tts_provider
        local = provider == "local"
        headers = None if local else self.headers()
        async with self.client(provider) as client:
            url = (
                self.settings.inference_url + "/speech"
                if local
                else "https://api.sarvam.ai/text-to-speech/stream"
            )
            body = (
                {"text": text, "language": language}
                if local
                else {
                    "text": text,
                    "language_code": language,
                    "model": self.settings.sarvam_tts_model,
                    "speaker": self.settings.sarvam_tts_speaker,
                    "output_audio_codec": "linear16",
                    "speech_sample_rate": 24000,
                }
            )
            async with client.stream(
                "POST", url, json=body, headers=headers
            ) as response:
                if not response.is_success:
                    raise ProviderError("Speech synthesis is unavailable.")
                async for chunk in response.aiter_bytes():
                    yield chunk
