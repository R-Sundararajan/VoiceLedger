# Architecture

VoiceLedger is a modular monolith with a React browser client, FastAPI application and transactional storage. The full local configuration uses SQLite and a private model worker. The lightweight hosted configuration uses PostgreSQL and optional cloud providers. Both configurations share the same ledger logic and structured entry forms.

```mermaid
flowchart LR
  Browser[Browser microphone and job card] --> API[FastAPI]
  API --> STT[Local multilingual STT]
  STT --> Interpreter[Strict structured interpretation]
  Interpreter --> Domain[Deterministic reducer and validation]
  Domain --> Confirmation[Version-bound confirmation]
  Confirmation --> DB[(SQLite or PostgreSQL)]
  Domain --> TTS[Localized facts and local synthesis]
  TTS --> Browser
```

The browser is a thin client. AI models and caches live on the server, initialize in the background and report availability independently of application/storage readiness. Public ungated weights are cached in persistent storage; no external account is required by the default pipeline.

Compose separates the light application process from a private inference worker so model initialization or failure cannot prevent the main screen from loading. The worker has no database access or published port. One inference operation runs at a time. CPU execution is the default; a separate Compose override enables CUDA. Model residency is automatic or explicitly configured, and weights/runtime caches survive container recreation.

The selected pipeline uses Faster-Whisper large-v3-turbo with Silero speech filtering, Qwen3-4B-Instruct-2507 Q4 for multilingual extraction, and Svara Q4 plus the SNAC codec for natural local speech. The interpreter receives a bounded draft context and schema instructions; strict Pydantic validation and literal current-turn evidence checks reject malformed or unsupported output. One bounded JSON retry is allowed. Conservative deterministic paths handle unambiguous short answers and single-fact corrections. They do not replace open-ended interpretation.

Speech-only preprocessing expands Tamil currency amounts, paise and resolved dates into words. It changes pronunciation text, while database amounts remain exact integer paise and the visible card retains numeric formatting.

Model output proposes facts and intent. Application code resolves customers/invoices, normalizes dates and amounts, computes integer-paise totals and controls confirmation. Tentative transcripts never alter authoritative state. Corrections invalidate the previous summary. Confirmed transactions atomically write connected records, audit and replay identity. A later receipt settles a selected existing invoice rather than creating a new job.

SQLite begins write transactions with `BEGIN IMMEDIATE`. PostgreSQL uses a transaction-scoped advisory lock shared by every ledger writer. The lock covers draft creation, version and replay checks, and the invoice-balance read before inserting a receipt. Existing uniqueness constraints provide an additional check on duplicate writes. Alembic uses the same revision sequence on both engines. PostgreSQL's integer columns replace the SQLite-specific type predicates, with the amount bounds intact.

The hosted app starts after database migrations and serves the manual workflow with blank AI credentials. Capability checks contact the model worker only when a local provider is selected. A missing synthesis key yields a text response with no speech ID. [Hosted setup](RENDER.md)

Voice sessions are half-duplex, with capture, interpretation, playback and safe resumption. Prominent stop/cancel and text recovery remain available. The hosted demo uses trusted HTTPS and automatically issues browser sessions for private drafts and CSRF protection on a shared public ledger. Credentials stay server-side. Raw audio is transient and transcripts are excluded from normal logs.

The browser continuously resamples its actual capture rate to 16 kHz signed PCM, then sends bounded chunks over a session-bound WebSocket. Utterance completion triggers real recognition and the interface displays final transcripts. The server streams 24 kHz synthesized PCM for Web Audio playback. Listening resumes after playback and an echo guard.
