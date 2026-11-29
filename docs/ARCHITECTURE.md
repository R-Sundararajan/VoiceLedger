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

Model output proposes facts and intent. Application code resolves customers/invoices, normalizes dates and amounts, computes integer-paise totals and controls confirmation. Tentative transcripts never alter authoritative state. Corrections invalidate the previous summary. Confirmed transactions atomically write connected records, audit and replay identity. A later receipt settles a selected existing invoice rather than creating a new job.

Voice sessions are half-duplex: capture, finalize, interpret, speak and safely resume. Prominent stop/cancel and text recovery remain available. Network hosting requires authenticated sessions, origin checks and trusted HTTPS. Credentials stay server-side; raw audio is transient and transcripts are excluded from normal logs.
