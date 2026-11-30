# Working on VoiceLedger

Inspect the repository, branch, Git status and existing code before editing. Preserve unrelated work. Read ignored `workflow.md` when present, then `docs/ARCHITECTURE.md`. Continue from actual code and verified behavior. If workflow context is absent in another clone, reconstruct it from source, tests and Git history. Update `workflow.md` after meaningful work; never commit it or `.local/`.

## Product and architecture

VoiceLedger is a voice-first job-to-payment assistant for Indian service professionals. Prioritize natural conversation, concise spoken clarification, contextual correction, one final confirmation and later settlement of existing invoices. Text is an accessibility/recovery path. Avoid inventory, ERP, payment execution and generic chatbot scope.

Use a modular monolith with React/TypeScript/Vite, FastAPI/Pydantic and SQLAlchemy/Alembic. Local Docker uses persistent SQLite and a separate inference worker. The app-only hosted image uses PostgreSQL and supports structured manual entry with optional cloud AI. Public ungated weights initialize automatically into persistent local caches. Cloud providers are explicit optional selections. Mobile browsers are thin clients.

## Integrity and security

- AI proposes intent/facts; it never executes SQL, calculates authoritative balances or controls ledger writes. Validate schemas, evidence, field bounds and entity references.
- Store integer paise, INR and Asia/Kolkata defaults. Unknown differs from explicit zero. Billed revenue, receipts, incurred costs and paid costs are distinct.
- Require unambiguous positive confirmation of the latest version-bound summary. Corrections invalidate confirmation. Negated, stale, ambiguous or cancelled commands cannot save.
- Commit records, audit and idempotency results atomically. Reject a replay with different payload, two keys committing one draft and concurrent overpayment.
- Keep equivalent write serialization and compatibility with existing database revisions on both engines. Exercise financial and authorization changes on SQLite and PostgreSQL.
- Resolve duplicate customer/invoice names explicitly. Bind drafts, operation recovery and audio to the browser session. The server selects the shared ledger.
- Later payments settle existing invoices. A reported UPI receipt neither transfers funds nor independently verifies a payment.
- Keep secrets server-side. Never commit environment secrets, recordings, customer data or private benchmarks. Do not retain raw audio or log transcripts by default.
- Local mode is loopback-only. Hosted mode is a shared public showcase with a dedicated fictional-data ledger. Require trusted HTTPS, automatic browser sessions, origin/CSRF checks and bounded requests/audio.

## Voice, operation and tests

Use genuine microphone input and inference. Tentative transcript feedback cannot alter confirmed financial state. Keep half-duplex capture muted during playback, resume safely and provide prominent stop/cancel plus permission/text recovery. Stop tracks on navigation/background/error. Never substitute fake inference or transactions for unavailable models.

`docker compose up` must show the main screen without .env, keys, GPU or manually downloaded weights. Model initialization is background work with explicit readiness/errors. Document every supported variable in `.env.example`. Do not claim offline/device/language support or latency without evidence.

Test financial invariants, corrections, negation/version/expiry, idempotency races, authorization, persistence, real audio transport and failures. Test doubles belong only in isolated tests. Report model/microphone/device checks separately from fixtures. Use focused branches/scoped commits; never force-push or overwrite user work. Public docs describe product behavior and operation; private schedules, progress, experiments and continuity stay in ignored storage.
