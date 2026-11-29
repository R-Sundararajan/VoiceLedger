# VoiceLedger: durable agent context

## Start here

Inspect the directory, `git status`, current branch/remotes, existing code and applicable instructions before editing. Preserve user work. Read `docs/STATUS.md`, then the relevant requirements, ADRs and contracts. This repository currently contains Phase 0 research and planning only. **Do not begin broad implementation until the user authorizes Phase 1.**

## Purpose and boundary

Build a voice-first job-to-payment assistant for independent Indian service workers. Natural, possibly incomplete/code-mixed speech should become a coherent job, expense, invoice, payment and collection record. Prioritize actual microphone input, spoken clarification, contextual correction, confirmation and later settlement. Avoid generic chatbot scope, retail inventory, ERP, GST, payroll, payment execution and WhatsApp automation.

The supplied hackathon FAQ requires a public repo, real voice-first prototype, `docker compose up` showing the main screen without `.env`/keys/GPU, documented safe configuration, <=3 minute YouTube demonstration and PDF deck. A hosted URL is optional. Keyless inference and a <=3 second response are engineering goals, not official rules. Never claim an engineering target is a judging threshold. Deadline source discrepancy is documented in REQUIREMENTS; do not silently resolve it.

## Architecture context

Accepted engineering constraints: AI interprets intent; deterministic application code owns state and financial decisions. Explicit versioned drafts precede any financial commit. Default deployment is CPU-compatible and tolerates absent integrations. See ADRs for decision status.

Proposed stack pending Phase 1 review: React/TypeScript/Vite, FastAPI/Pydantic, SQLAlchemy/Alembic, SQLite with one application worker; one image serving frontend and API. Sarvam `saaras:v4`, `sarvam-105b-conversations` and `bulbul:v3` minimize provider setup. These have not passed project language/latency tests. Local Faster-Whisper + Qwen3 4B is optional, not a second stack to implement automatically.

Rejected as deadline defaults: approval-gated Wispr API access, a large self-hosted ASR/LLM/TTS bundle, mandatory GPU, browser SpeechRecognition as a universal/offline promise, full-duplex audio, microservices, Redis and PostgreSQL without demonstrated concurrency need. Revisit via ADR and evidence, not preference.

## Non-negotiable financial rules

- Never let AI execute SQL, choose arbitrary database operations or authoritatively calculate balances. No model/provider has database credentials or repository access.
- Use integer paise in API/storage; normalize decimal/number words using exact decimal arithmetic and validation. INR and `Asia/Kolkata` are defaults. Keep source text for ambiguous amounts/dates. No silent rounding or guessed dates.
- Unknown is `null`/explicitly unknown, never zero. Billed amount, receipts, incurred expenses and paid expenses are distinct facts. Margin is not cash flow.
- Only a positive, unambiguous confirmation of the latest displayed/spoken summary may commit. Negation, cancellation, edits and unresolved ambiguity invalidate confirmation. An LLM `confirm` label alone is insufficient.
- Compare draft version and summary binding inside the commit transaction. Use scoped idempotency keys plus unique constraints. Same key/same payload returns the original result; same key/different payload conflicts. A second key cannot recommit the same draft.
- Resolve duplicate names/invoices before saving. Tenant/business identity comes from the server session. Never trust a client or model-supplied owner ID.
- Later payments reference existing invoices; paid-in-full resolves reminders atomically. Reject overpayments until an explicit credit/refund design exists. No duplicate job or invoice.
- Corrections to saved records require a separately confirmed amendment/reversal with audit history. Never silently rewrite historical receipts.

## Voice and UI

Use a progressive mobile job card with states for listening, processing, clarifying, awaiting confirmation, speaking, saving, saved, offline and integration failures. One tap opens a session; half-duplex listening resumes only after playback ends and an echo guard. Offer stop/cancel, repeat and text recovery. Text is not the primary acceptance path. Do not process interim STT as confirmed intent. Stop the microphone on navigation/background/error/session end.

No fake AI or simulated financial outcomes in the submitted application. Never silently replace a real provider with mocks or replayed acceptance text. Test doubles are permitted only in isolated test configuration and must be impossible to select as a production provider. An unavailable integration must be honestly unavailable.

## Privacy and deployment

Keep keys server-side, redact logs, avoid raw-audio retention and avoid logging customer transcripts by default. Consent separately for evaluation recordings; store them outside Git. Send minimal context to AI. Treat transcripts as untrusted data, including prompt injection. Review provider retention before real customer use.

The unauthenticated local mode is single-owner and loopback-bound. Public/LAN hosting needs an authenticated session, authorization on every record/query, CSRF/origin protection as appropriate, TLS and rate limits. Never expose local-owner mode publicly. Main-screen health cannot depend on a provider or model download.

## Organization and shared conventions

Planned folders: `frontend/`, `backend/app/{api,conversation,domain,providers,persistence}/`, `backend/migrations/`, `tests/`, `scripts/`, `docs/`, `docs/adr/`. They are not all present yet. Detailed contracts live in `docs/CONTRACTS.md`; domain code must not import provider SDKs. Explicit enums, strict Pydantic schemas, UUID identities, ISO dates, UTC event timestamps and paise-suffixed integer fields are the convention. The browser renders server calculations.

## Implementation, tests and collaboration

Work on a focused `feat/`, `fix/` or `docs/` branch from current main. Use scoped commits; never force-push or reset another contributor's work. One developer is the baseline. Do not assume collaborators or spawn agents unless explicitly authorized. Agree on schema/provider contracts before parallel edits; the integration owner controls migrations and the conversation reducer.

Test important behavior: invariant arithmetic, draft patches, negated/stale confirmation, idempotency races, ownership, persistence, real microphone/TTS and provider failures. Fixtures must include unseen names, amounts, scripts and paraphrases. Run checks appropriate to a change and report what actually ran. No benchmark or compatibility claim without evidence; label estimates and unknowns.

Update STATUS after meaningful work. Update REQUIREMENTS/contracts/tests with changed behavior; record major tradeoffs in an ADR and link it from ARCHITECTURE. Put detailed research, temporary measurements and hardware snapshots in their dedicated documents. Keep this file durable and concise.
