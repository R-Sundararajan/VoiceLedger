# Proposed architecture

Phase 0 proposal, 29 November 2026. Financial/confirmation boundaries are accepted project constraints; provider and implementation selections await review. See [ADRs](adr/README.md), [contracts](CONTRACTS.md) and [status](STATUS.md). Nothing in this diagram is an implemented application yet.

## System and trust boundaries

```mermaid
flowchart LR
  subgraph Client[Mobile or laptop browser]
    Mic[Real microphone / permission]
    Capture[Recorder + utterance detection]
    Card[Progressive job card]
    Play[Real audio playback / optional browser TTS]
    Recovery[Text / stop / cancel recovery]
    Mic --> Capture
  end
  subgraph App[Single FastAPI application process]
    API[Authenticated API / limits]
    STT[STT adapter]
    NLU[Interpretation adapter]
    Reducer[Deterministic conversation reducer]
    Domain[Validation / money / entity resolution]
    Confirm[Version-bound confirmation service]
    TTS[Prompt renderer + TTS adapter]
    DB[(SQLite /data volume)]
    API --> STT --> NLU --> Reducer --> Domain
    Domain --> TTS
    Domain --> Confirm --> DB
    DB --> Domain
  end
  subgraph External[Untrusted external inference boundary]
    Cloud[Sarvam speech / structured chat / synthesis]
  end
  Capture -->|HTTPS bounded audio| API
  Recovery --> API
  API -->|Authoritative snapshot| Card
  TTS --> Play
  STT <-.-> Cloud
  NLU <-.-> Cloud
  TTS <-.-> Cloud
```

The frontend is a thin view/capture client. It never controls ownership or authoritative balances. Models receive the current turn, bounded draft context and limited candidate names/identifiers; they return proposals. They cannot call arbitrary tools, SQL or ledger writes. Provider availability is independent from app/database readiness.

## Responsibilities and stack rationale

| Layer | Proposed component | Responsibility / why |
| --- | --- | --- |
| Mobile UI | React + TypeScript + Vite, native CSS | Small explicit session/card state, accessible feedback; compiled static assets need no Node server |
| Audio | `getUserMedia`, MediaRecorder, Web Audio; half-duplex | Real microphone and automatic end-of-utterance; broad practical capture path with codec detection |
| API | Python 3.11+, FastAPI/Pydantic | Typed contracts, convenient speech tooling, validated schema output |
| Interpretation | Sarvam conversations-model adapter + deterministic guards | Generalize language while keeping financial control in code; one cloud account |
| Conversation | Pure reducer + explicit draft state | Testable partial updates, question policy, disambiguation and confirmation invalidation |
| Domain | Integer-paise functions and command services | Exact arithmetic, business invariants, invoice resolution and audit |
| Persistence | SQLAlchemy 2 + Alembic, SQLite | Migrations/constraints without a database service; one worker and short writes |
| TTS | Explicit Bulbul v3 request; optional capability-tested browser voice | Actual spoken questions/summaries; template content comes from validated facts |
| Deployment | One multi-stage image, one default Compose service | Node only at frontend build; Python serves assets/API; CPU-only and no model downloads by default |

These libraries are selections for planning, not dependencies installed by Phase 0. Pin compatible versions and an image digest when building Phase 1. Use ordinary HTTP clients rather than a large agent framework; one adapter can map each endpoint's strict schema. Avoid mandatory SSE, WebSockets, queues or distributed workers until measurements justify them.

## Audio pipeline and turn-taking

1. The first user tap requests permission, initializes playback within the user gesture and starts a visible listening session. Request mono/echo cancellation/noise suppression where supported; the actual device sample rate and codec still need detection.
2. Probe MediaRecorder MIME types. Chrome/Edge often supply WebM/Opus; Safari may supply MP4/AAC. Do not force unsupported types. Use Web Audio energy/silence tracking initially, with a ~200 ms preroll, minimum speech and ~650 ms trailing silence; all are tuning proposals. Cap turns at 20 seconds and provide manual stop/push-to-talk.
3. Send a bounded utterance with `turn_id` and expected draft version. Validate file/container/decoded duration, not only extension. The initial cloud endpoint accepts several media formats; normalize to mono 16 kHz PCM only if the selected provider needs it. A future bounded FFmpeg decoder must have a timeout and no shell interpolation.
4. STT supplies a **final** transcript. Reject empty/low-information/silence captures rather than inventing speech. Interim text, if later supported, is visibly tentative and cannot change financial state.
5. Normalize and interpret the turn, apply a whitelisted patch, resolve entities/dates, calculate totals and choose the next question. Publish the updated card. Provider responses for superseded versions are discarded.
6. Render concise assistant text from server facts in the selected language, with native-script Indic words for TTS. Synthesize actual audio; a progress chime or “processing” label is not the meaningful response for latency measurement.
7. Pause capture/recognition during playback. On ended playback, apply a short echo guard and resume listening only if the session is still active, visible and healthy. Do not blindly resume after a failure, user stop or background transition. A spoken cancellation cannot be heard during half-duplex playback: provide a prominent stop/cancel control.

Tradeoffs: push-to-talk is reliable in noise but costs taps; retain it as recovery. Utterance VAD is a reasonable first automatic path, but silence is not proof the worker finished a business thought. Incremental transcription adds progressive feedback; true streaming STT can reduce post-speech work but complicates partial/final sequencing. Full-duplex adds echo cancellation and interruption races; defer it. If workshop noise defeats energy detection, evaluate Silero ONNX on the same audio before expanding scope.

Handle denied permission with specific browser recovery and text entry; do not loop permission prompts. Network loss stops capture/upload safely, retains only a permitted local draft/turn reference and reconciles commit status after reconnect. Never auto-replay a stale confirmation. Temporary audio is deleted after processing on success, timeout or error.

## Conversation state

Business state and audio state are orthogonal. A draft may await confirmation while audio is speaking; do not flatten this into contradictory UI booleans.

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Collecting: new job or payment intent
  Collecting --> Clarifying: required fact missing
  Clarifying --> Collecting: valid answer / patch
  Collecting --> Disambiguating: multiple customer or invoice matches
  Disambiguating --> Collecting: explicit selection
  Collecting --> AwaitingConfirmation: validated current summary issued
  AwaitingConfirmation --> Collecting: correction invalidates summary
  AwaitingConfirmation --> Saving: current positive confirmation
  Saving --> Saved: atomic database commit
  Saving --> RecoverableError: failure or uncertain acknowledgement
  RecoverableError --> Saved: idempotency lookup proves commit
  RecoverableError --> Collecting: no commit / review required
  Collecting --> Cancelled: cancel
  Clarifying --> Cancelled: cancel
  Disambiguating --> Cancelled: cancel
  AwaitingConfirmation --> Cancelled: cancel
  Saved --> Idle: begin next action
  Cancelled --> Idle: begin again
```

Audio state enum: `idle`, `requesting_permission`, `listening`, `processing`, `speaking`, `offline`, `error`. Business state additionally exposes `clarifying`, `awaiting_confirmation`, `saving`, `saved`. Availability is a separate capability object. Read-only dues queries go through authorization and a deterministic query service without creating a financial draft or new invoice.

Critical question priority: customer/work/bill, receipt status and method, ambiguity in amounts/dates, then optional cost-paid facts. Ask one targeted question at a time. A new request while a draft is active must resolve whether to continue, cancel or start another; never silently replace the draft. A later receipt has its own payment draft referencing an existing invoice.

## Data relationships

```mermaid
erDiagram
  BUSINESS ||--o{ CUSTOMER : owns
  BUSINESS ||--o{ CONVERSATION_DRAFT : scopes
  CUSTOMER ||--o{ SERVICE_JOB : requests
  SERVICE_JOB ||--|| INVOICE : billed_by
  SERVICE_JOB ||--o{ EXPENSE : incurs
  INVOICE ||--o{ PAYMENT : receives
  INVOICE ||--o{ REMINDER : schedules
  CONVERSATION_DRAFT ||--o| COMMIT_OPERATION : confirms
  COMMIT_OPERATION ||--o{ AUDIT_EVENT : records
  BUSINESS ||--o{ AUDIT_EVENT : owns
```

| Entity | Core fields / constraints |
| --- | --- |
| Business | ID, display name, currency/timezone; one local owner initially |
| Customer | ID/business, display name, normalized matching key, optional non-sensitive discriminator; names deliberately not globally unique |
| ServiceJob | ID/business/customer, original service description, optional normalized label, completed local date, source commit; one initial invoice per job |
| Invoice | ID/business/job, billed paise, issued date; unique job and human-readable invoice number within business |
| Expense | ID/business/job, category/description, incurred paise, paid paise nullable, incurred date and paid date if known; `0 <= paid <= incurred` when known |
| Payment | ID/business/invoice, positive paise, method enum `cash/upi/bank/other`, provider label such as GPay, receipt date, source commit; immutable append-only receipts in MVP |
| Reminder | ID/business/invoice, resolved local due date, `pending/resolved/cancelled` state, resolution timestamp; at most one active collection reminder per invoice |
| ConversationDraft | ID/business/session, kind `new_job/payment`, version, structured draft JSON, source/evidence/provenance, selected entity IDs, pending question, summary digest/token/expiry, state, committed operation ID; TTL for uncommitted material |
| CommitOperation | ID/business/draft, idempotency key, request digest, committed result IDs; unique business+key and business+draft |
| AuditEvent | ID/business/operation, timestamp, actor, event type and minimal before/after facts; no raw audio or secrets |
| SessionTurn (temporary) | ID/session/turn ID, base version, transcript/proposal if retained, provider/model/timing metadata, disposition; unique session+turn ID and draft TTL |

All foreign keys must be enabled on every SQLite connection; use migrations, foreign-key integrity checks and business-scoped relationships. DB integer/type/check constraints supplement application validation. Name matching normalizes Unicode/spacing and ranks candidates but never merges customers from a fuzzy match alone. Only create a customer as part of the confirmed transaction; a name in a draft is not a saved customer.

For invoices, outstanding is derived as bill minus committed receipts. If caching an invoice balance, update and recheck it in the same serialized transaction and prove it cannot drift. Prefer computed balances in the small MVP. Expense-paid details are an MVP bounded representation; split supplier payments and multiple expense payments only when needed.

## Financial rules

```text
revenue_billed = invoice.billed_paise
receipts = sum(committed invoice payments)
outstanding = revenue_billed - receipts
job_margin_before_other_costs = revenue_billed - incurred material expenses
net_cash_after_materials = receipts - paid material expenses
```

If any required operand is unknown, return unknown or an explicitly conditional value. Do not turn an unknown expense into zero. An unpaid expense still reduces margin. These are job-level figures before other costs/taxes, not a full profit-and-loss or bank balance.

Reference values: 150,000 − 100,000 = 50,000 paise due; 150,000 − 45,000 = 105,000 margin; if paid expense is 45,000, 100,000 − 45,000 = 55,000 net cash. Another 50,000 confirmed receipt makes dues zero. Reject negative values, unsupported precision, conflicting stated balances and overpayment rather than fabricating a reconciliation.

## Atomic commit and concurrency

Complete inference before acquiring a DB write lock. Begin an immediate/serialized write transaction, recheck summary/version and authorization, compare-and-swap the draft, insert business rows, payment/reminder state, audit and idempotency result, then commit. On any constraint/validation failure, roll back all changes, including customer creation.

SQLite WAL permits readers during a writer, but still has one writer. Use a bounded busy timeout/retry policy for lock contention; never retry a write without its original idempotency key. A paid invoice due is checked inside the same write transaction, preventing concurrent overpayment. Use one Uvicorn worker initially and one persistent local volume. PostgreSQL becomes appropriate for multiple replicas, sustained write contention or managed multi-tenant hosting; it is not needed to demonstrate a single worker's job lifecycle. [SQLite deployment guidance](https://sqlite.org/whentouse.html) supports this distinction.

## Mobile interface

Primary screen: large start/stop voice control and a progressive job card. Visible fields: customer, completed work, bill, material cost, receipts/method, due/date, margin, paid-cost-dependent net cash and confirmation status. Unknown fields say “Not yet known” in the chosen language; zero says ₹0. Expand a short transcript/history only when useful for correction.

Keep navigation to **Speak**, **Dues**, and a small **Settings/help** entry for language, integration status and permission recovery. No dashboard/charts. The dues list opens a specific invoice for voice settlement. Include one accessible text recovery drawer; visual/manual confirmation is a recovery path, not the demo's primary input. Status must use text and icons, not color alone; announce state changes without repeatedly reading sensitive totals unexpectedly.

## Security and lifecycle

- Local default: published port bound to `127.0.0.1`, one explicit local business, no pretend multi-user security. The main screen and capability list are safe without external credentials.
- Hosted/LAN: authenticated owner session, TLS, same-origin requests, record-level business authorization and rate limits. Proposed minimal single-owner token exchange establishes a short-lived HttpOnly/SameSite cookie; protect mutations with Origin/CSRF checks. No auth token in URLs, localStorage or model prompts. A missing hosted token locks protected APIs; do not open the database to make startup pass.
- Capture only after consent; show recording status. Do not persist raw audio by default. Keep transient uploads bounded/in memory or in a private temporary directory cleaned on all exit paths. Redact logs; disable transcript logging by default. TTL uncommitted drafts/source turns after 24 hours; keep committed business facts/audit under an explicit owner retention/export/delete policy.
- Provider calls disclose data leaving the device. Send minimal relevant records, not the full ledger. Review each provider's retention/training settings before real customer use. Public demo uses consenting/synthetic business identities, while input and inference remain real.
- Use non-root runtime, no Docker socket mount, no arbitrary provider URL from the browser, parameterized SQL and secret-free images/build arguments. Back up SQLite with its online backup mechanism; do not copy an active WAL database file alone.

## Deployment topology and resilience

Default: browser -> single app container -> named SQLite volume. Multi-stage Node frontend build + Python CPU runtime. Migrations finish before readiness, but provider initialization is lazy/bounded and never an import-time fatal dependency. Liveness checks the process; readiness checks DB/migrations; capability status reports AI degradation separately. A first image build requires network/package access, but the main screen must never wait for multi-GB model initialization.

Compose defaults use `${VAR:-default}` and no required `env_file`. Include every consumed variable in `.env.example`. Local URL will be `http://localhost:8000`; mobile uses a trusted HTTPS host/reverse proxy or explicitly configured secure tunnel with auth. An optional TLS proxy is deployment configuration, not a second mandatory app service. Do not expose an unauthenticated tunnel.

Optional local inference later: bounded Faster-Whisper in a CPU-compatible optional dependency/profile; one Ollama service with persistent model cache, opt-in model initialization, pinned artifact/checksum and clear download size. GPU override/profile explicitly opts into CUDA/NVIDIA Container Toolkit; the default Compose graph references no GPU requirement. Optional-service failure cannot hold the main screen hostage. ARM64 is a build/test target, not verified today; CUDA path is NVIDIA/Linux-specific and must be tested under WSL2 separately.
