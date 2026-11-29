# Architecture

VoiceLedger is a modular monolith: a React browser client, FastAPI application and transactional SQLite database. Local inference supplies multilingual speech recognition, strict contextual interpretation and natural speech synthesis. Optional cloud adapters implement the same narrow interfaces; they cannot control financial records.

```mermaid
flowchart LR
  Browser[Browser microphone and job card] --> API[Authenticated FastAPI]
  API --> STT[Local multilingual STT]
  STT --> Interpreter[Strict structured interpretation]
  Interpreter --> Domain[Deterministic reducer and validation]
  Domain --> Confirmation[Version-bound confirmation]
  Confirmation --> DB[(Persistent SQLite)]
  Domain --> TTS[Localized facts and local synthesis]
  TTS --> Browser
```

The browser is a thin client. AI models and caches live on the server, initialize in the background and report availability independently of application/storage readiness. Public ungated weights are cached in persistent storage; no external account is required by the default pipeline.

Compose separates the light application process from a private inference worker so model initialization or failure cannot prevent the main screen from loading. The worker has no database access or published port. One inference operation runs at a time. CPU execution is the default; a separate Compose override enables CUDA. Model residency is automatic or explicitly configured, and weights/runtime caches survive container recreation.

The selected pipeline uses Faster-Whisper large-v3-turbo with Silero speech filtering, Qwen3-4B-Instruct-2507 Q4 for multilingual extraction, and Svara Q4 plus the SNAC codec for natural local speech. The interpreter receives a bounded draft context and schema instructions; strict Pydantic validation and literal current-turn evidence checks reject malformed or unsupported output. One bounded JSON retry is allowed. Conservative deterministic paths handle unambiguous short answers and single-fact corrections. They do not replace open-ended interpretation.

Speech-only preprocessing expands Tamil currency amounts, paise and resolved dates into words. It changes pronunciation text, while database amounts remain exact integer paise and the visible card retains numeric formatting.

Model output proposes facts and intent. Application code resolves customers/invoices, normalizes dates and amounts, computes integer-paise totals and controls confirmation. Tentative transcripts never alter authoritative state. Corrections invalidate the previous summary. Confirmed transactions atomically write connected records, audit and replay identity. A later receipt settles a selected existing invoice rather than creating a new job.

Voice sessions are half-duplex: capture, finalize, interpret, speak and safely resume. Prominent stop/cancel and text recovery remain available. Network hosting requires authenticated sessions, origin checks and trusted HTTPS. Credentials stay server-side; raw audio is transient and transcripts are excluded from normal logs.

The browser continuously resamples its actual capture rate to 16 kHz signed PCM, then sends bounded chunks over an authenticated WebSocket. Utterance completion triggers real recognition; the interface shows final transcripts rather than fabricated partial output. The server streams 24 kHz synthesized PCM for Web Audio playback. Listening resumes only after playback and an echo guard.
