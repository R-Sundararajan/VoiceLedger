from dataclasses import dataclass
import os
from .voice_languages import GUIDES


def flag(name: str, default: bool) -> bool:
    value = os.getenv(name, str(default)).lower()
    if value not in ("true", "false"):
        raise ValueError(f"{name} must be true or false")
    return value == "true"


@dataclass
class Settings:
    database_path: str = ".local/voiceledger.sqlite3"
    database_url: str = ""
    app_mode: str = "local"
    owner_access_token: str = ""
    public_origin: str = ""
    local_proxy_network: str = ""
    inference_url: str = "http://127.0.0.1:8001"
    default_language: str = "ta-IN"
    stt_provider: str = "local"
    nlu_provider: str = "local"
    tts_provider: str = "local"
    sarvam_api_key: str = ""
    sarvam_stt_model: str = "saaras:v4"
    sarvam_stt_mode: str = "codemix"
    sarvam_nlu_model: str = "sarvam-105b-conversations"
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_tts_speaker: str = "shubh"
    provider_timeout_seconds: int = 180
    max_audio_seconds: int = 20
    vad_silence_ms: int = 800
    session_ttl_hours: int = 12

    def missing_sarvam_key(self, role: str) -> bool:
        return (
            getattr(self, f"{role}_provider") == "sarvam"
            and not self.sarvam_api_key.strip()
        )

    @classmethod
    def from_env(cls):
        values = {}
        for name, field in cls.__dataclass_fields__.items():
            raw = os.getenv(name.upper())
            if raw is not None:
                values[name] = int(raw) if isinstance(field.default, int) else raw
        settings = cls(**values)
        if settings.app_mode == "hosted" and not settings.public_origin:
            settings.public_origin = os.getenv("RENDER_EXTERNAL_URL", "")
        if settings.default_language not in GUIDES:
            raise ValueError("DEFAULT_LANGUAGE must be a supported voice input locale")
        if settings.app_mode not in ("local", "hosted"):
            raise ValueError("APP_MODE must be local or hosted")
        if any(
            getattr(settings, key) not in ("local", "sarvam")
            for key in ("stt_provider", "nlu_provider", "tts_provider")
        ):
            raise ValueError("Provider must be local or sarvam")
        if not 1 <= settings.max_audio_seconds <= 60:
            raise ValueError("MAX_AUDIO_SECONDS must be between 1 and 60")
        if not 200 <= settings.vad_silence_ms <= 3000:
            raise ValueError("VAD_SILENCE_MS must be between 200 and 3000")
        return settings
