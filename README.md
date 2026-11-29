# VoiceLedger

A voice-first job-to-payment assistant for independent Indian service professionals.

Electricians, plumbers, carpenters, mechanics and repair technicians often track work, material costs and customer dues across notebooks, memory and WhatsApp. VoiceLedger is intended to turn a natural conversation into a connected job, invoice, expense and payment record, with contextual corrections and explicit confirmation.

The differentiator is reliable job-to-payment continuity: a later payment settles the existing invoice instead of creating another sale. This is a focused service-worker workflow, not a generic chatbot or a full ERP. Similar voice bookkeeping products already exist; see the [research](docs/RESEARCH.md).

## Current status

**Phase 0 foundation only — 29 November 2026. No application, Docker image or working voice pipeline has been implemented.** Architecture proposals require review before Phase 1. The only executable code is a small, disposable SQLite/arithmetic feasibility probe; it is not the business engine.

Start each session with [STATUS](docs/STATUS.md) and [AGENTS.md](AGENTS.md). Verified results and outstanding gates live in STATUS, not in aspirational feature lists.

## Intended workflow

1. Tap once and describe completed work in Tamil/English or another evaluated language.
2. Watch a job card fill progressively; unknown values stay visibly unknown.
3. Answer short spoken questions about missing payment information or ambiguity.
4. Correct a field naturally without replacing unrelated information.
5. Hear and review the current summary, then explicitly confirm to save.
6. Ask who owes money, then record a confirmed later payment against the original invoice.

For the reference ₹1,500 job, ₹1,000 receipt and ₹450 material expense: dues are ₹500 and margin before other expenses is ₹1,050. Net cash after materials is ₹550 **only if those materials have actually been paid**. Recording a GPay/UPI receipt records the worker's assertion; it does not transfer funds or verify a bank payment.

## Hackathon context

Track: Livelihoods and Small Business, [Scaler × Wispr India Runs on Voice](https://hackos.scaler.com/wispr/).

The supplied Round 2 FAQ requires a voice-first working prototype, public GitHub repository, Docker Compose startup without real credentials, a YouTube demo of at most three minutes and a PDF deck. A live URL is optional. These are submission requirements, not claims about this repository today.

**Deadline discrepancy:** the supplied FAQ says 30 November 2026; the public landing page lists Round 2 as 27–29 November and does not expose the detailed build FAQ. Verify the exact cutoff and time in the registered submission dashboard before scheduling the build. The supplied FAQ remains the working authority; see [REQUIREMENTS](docs/REQUIREMENTS.md#official-requirements-and-source-precedence).

## Proposed implementation and deployment

- Mobile browser: React, TypeScript and Vite; genuine microphone capture through `getUserMedia` and `MediaRecorder`; half-duplex conversation with automatic utterance boundaries and a manual stop fallback.
- One Python/FastAPI application serves the built frontend and API. Pydantic validates interpretation proposals; a deterministic engine controls drafts, confirmation and money.
- SQLite on a named Docker volume; one application process, short transactions and idempotent confirmation.
- Proposed primary AI: Sarvam `saaras:v4` STT, `sarvam-105b-conversations` structured interpretation, `bulbul:v3` TTS. One server-side API key; availability and actual Tanglish quality remain untested.
- Optional local fallback after the vertical slice: Faster-Whisper multilingual `small` INT8, Ollama Qwen3 4B Q4, and an available browser voice or evaluated eSpeak NG. It is not promised as a deadline deliverable.

In Phase 1, the required default command will be:

```sh
docker compose up
```

**That command is not runnable in Phase 0: no Compose file exists yet.** The planned CPU-only default must show the real main screen and integration status without `.env`, model downloads or API keys. Missing AI displays “key not set”; it must never produce fabricated transcripts, records or assistant replies. A full keyless voice pipeline is a separate engineering objective, not a submission prerequisite.

For future cloud-enabled use, copy [`.env.example`](.env.example) to `.env` and set the key locally. All variables are provisional contracts until implemented. Never commit real keys. Mobile microphone access needs trusted HTTPS; phone access over a laptop's plain HTTP LAN address is insufficient.

## Phase 0 checks

Python 3.11+ with only the standard library:

```sh
python scripts/phase0_probe.py
```

The probe uses a temporary database, not project/customer data. [Recorded results](docs/benchmarks/phase0-probe.json) demonstrate SQLite primitives and acceptance arithmetic only. No speech benchmark has been run.

## Documentation

| Document | Purpose |
| --- | --- |
| [STATUS](docs/STATUS.md) | Current state, verified work, blockers, next action |
| [REQUIREMENTS](docs/REQUIREMENTS.md) | Official rules, MVP scope and traceable acceptance criteria |
| [RESEARCH](docs/RESEARCH.md) | Competitors, source inspection, provider alternatives and evidence limits |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Components, conversation states, money rules, data and security |
| [CONTRACTS](docs/CONTRACTS.md) | Proposed provider/API/schema contracts and ownership boundaries |
| [FEASIBILITY](docs/FEASIBILITY.md) | Hardware, compatibility, weighted decision and latency budgets |
| [IMPLEMENTATION_PLAN](docs/IMPLEMENTATION_PLAN.md) | Ordered milestones, gates, rollback and solo build schedule |
| [TEST_PLAN](docs/TEST_PLAN.md) | Automated, microphone, financial and comparative evaluations |
| [Model manifest](docs/research/model-manifest.json) | Observed model revisions, licenses and access gates |
| [ADRs](docs/adr/README.md) | Durable architecture decisions, including proposals awaiting review |
| [CONTRIBUTING](CONTRIBUTING.md) | Branching, scoped changes and future collaboration |

The project has not selected a repository software license yet. Public visibility is not a grant to reuse third-party source, model weights or voices.
