# Solo implementation plan and completion gates

Phase 0 proposal, 29 November 2026. The user requested a stop for review before Phase 1. **No application implementation is authorized by this document alone.** Follow [STATUS](STATUS.md) for actual progress and [REQUIREMENTS](REQUIREMENTS.md) for acceptance IDs.

## Deadline and scope strategy

The supplied deadline is 30 November, with no exact cutoff; the public page still says 27–29 November. Verify the registered dashboard immediately. Do not assume 30 November 23:59. At research time on 29 November evening IST, less than a comfortable development day may remain depending on the actual rule. Build a complete real voice-to-confirmed-payment slice before adding breadth; record limits candidly if time is insufficient.

Rough **engineering estimates**, not commitments: M1–M5 need ~11–19 focused hours; M6 needs another ~2–3 hours, for ~13–22 hours total before an additional submission contingency. Integration/debugging can exceed this. Optional local inference, notifications and PDF invoices are excluded from that estimate. If the actual cutoff is 29 November, this plan may not fit; reduce optional scope and verify eligibility instead of assuming a deadline extension.

## M0 — researched repository foundation

- **Objective:** reviewable architecture, requirements and handoff.
- **Scope:** environment inspection, primary-source research, contracts, ADRs, feasibility probe, Git initialization/public-remote check.
- **Dependencies:** supplied FAQ and request; read-only environment/network access.
- **Deliverables:** Phase 0 documents, configuration contract, ignored secrets/media and reproducible standard-library probe.
- **Acceptance tests:** links/JSON/ignore rules checked, probe passes, diff contains no secrets, no unimplemented feature described as working.
- **Complexity / branch:** medium research; bootstrap `main` in empty repository, then `docs/phase0-*` for later changes.
- **Failure/rollback:** preserve existing remote work; report auth/permission blockers, never force-push.
- **Completion gate:** owner reviews proposals; Phase 1 begins only after authorization.

## M1 — access, real-audio feasibility and no-key shell

- **Objective:** prove the highest-risk external prerequisites before polishing UI.
- **Scope:** start/check Docker Desktop; minimal FastAPI/static card and Compose; configuration/capabilities; one real recorded Tamil-English clip -> Sarvam STT -> strict schema -> actual TTS playback. This is genuine provider work, not the completed business flow.
- **Dependencies:** M0 review, Sarvam key/credits set locally, consenting speaker/microphone, exact cutoff verification.
- **Deliverables:** CPU image/Compose, safe defaults, health endpoints, bounded provider calls, version-pinned dependencies, sanitized timing record and codec findings.
- **Acceptance tests:** H03–H05 with `.env` absent and no GPU; missing/invalid key cannot crash shell. Genuine held-out Tamil name/amount/correction transcript and intelligible spoken question; compare codemix/verbatim if needed. No transcript fixtures in production.
- **Complexity / branch:** medium, E 2–4 h; `feat/runtime-and-provider-smoke`.
- **Failure/rollback:** stop provider work after a bounded trial if account/quality is unusable; evaluate one accessible replacement or optional local path, update ADR and remaining estimate. Do not download several candidates.
- **Completion gate:** real speech can traverse the provider boundary, plus clean no-key main-screen startup. This gate decides whether the proposed provider remains viable.

## M2 — confirmed financial vertical slice

- **Objective:** a valid job draft becomes exactly one persistent job/invoice/payment transaction.
- **Scope:** SQLite migrations/entities, deterministic arithmetic, reducer/patch semantics, unknowns, targeted question policy, evidence-bound interpretation and confirmation token/version/idempotency transaction. Text harness is permitted for development, not voice acceptance.
- **Dependencies:** M1 schema/provider smoke; CONTRACTS fixed before implementation.
- **Deliverables:** domain functions, persistence, current-summary renderer, one confirmed new-job path and audited operation lookup.
- **Acceptance tests:** A01/A04/A05; explicit zero versus unknown; ₹1,500/₹1,000/₹450 arithmetic; correction changes only expense/dependent figures; negated/stale confirmation; rollback, repeated request and two-key same-draft race; new customer creation only on commit.
- **Complexity / branch:** high, E 3–5 h; `feat/confirmed-job-ledger`.
- **Failure/rollback:** migration backup before existing-data changes; do not weaken confirmation or use model-calculated totals to save time. Roll back code with a safe migration path, not a dropped database.
- **Completion gate:** deterministic financial/integrity tests pass and database reopen preserves a confirmed transaction.

## M3 — actual half-duplex conversation on the job card

- **Objective:** the acceptance entry works by voice with minimal navigation.
- **Scope:** microphone permission, codec probing, recorder/VAD endpointing, states, synthesized clarification/summary, echo guard, auto resume, natural correction, positive voice confirmation and stop/text recovery.
- **Dependencies:** M1 real audio and M2 safe commit service.
- **Deliverables:** mobile-first Speak screen and complete A01 flow with real inference/DB writes.
- **Acceptance tests:** real microphone start/clarify/correct/confirm, assistant speech not recaptured, permission denial, silence/noise, playback rejection, timeout/network loss, duplicate/late turn handling. Confirm the actual ₹550 condition rather than infer expense-paid status.
- **Complexity / branch:** high, E 3–5 h; `feat/voice-job-session`.
- **Failure/rollback:** retain push-to-talk/manual stop if VAD fails; label the limitation. Avoid full-duplex/streaming rewrite. Never substitute prerecorded/canned answers.
- **Completion gate:** one unseen job can be entered/corrected/saved with real voice, and a second speaker/paraphrase succeeds without hardcoded strings.

## M4 — dues and later settlement

- **Objective:** complete job-to-payment continuity.
- **Scope:** business-scoped dues query, customer/invoice disambiguation, separate existing-invoice payment draft, atomic due/reminder resolution, explicit collection-date clarification and in-app reminder.
- **Dependencies:** M2/M3, existing-invoice contracts and tests.
- **Deliverables:** Dues screen/query and confirmed additional receipt workflow.
- **Acceptance tests:** A02/A03; two Rameshes, two invoices, ₹500 GPay receipt, unchanged job/invoice counts, zero balance/resolved reminder, overpayment and concurrent-payment rejection.
- **Complexity / branch:** medium/high, E 2–3 h; `feat/dues-and-settlement`.
- **Failure/rollback:** do not silently use FIFO allocation, merge duplicate names or create another invoice. Unclear target stays a draft/question.
- **Completion gate:** the full supplied core scenario, including later payment and no duplicates, passes against real records.

## M5 — deployment, privacy and real-device validation

- **Objective:** a judge/reviewer can run the honest prototype without setup surprises.
- **Scope:** persistent volume/restart, CPU-only no-key startup, provider degradation, limits/log redaction, local/hosted authorization, trusted-HTTPS mobile test, targeted latency trace and held-out evaluation.
- **Dependencies:** M1–M4. Security/input bounds begin in M1, not only here.
- **Deliverables:** deployment instructions, `.env.example` parity, observed compatibility/latency report, known-limitations list, reproducible clean-start command.
- **Acceptance tests:** T09–T14; fresh no-env checkout; restart with volume retains records; missing provider/GPU optional failures remain usable shell; no cross-business access; Android Chrome and iPhone Safari capability/playback tested when hardware available. Report unavailable device tests as unverified.
- **Complexity / branch:** medium/high, E 1–2+ h plus device availability; `fix/deployment-and-recovery`.
- **Failure/rollback:** keep loopback-only local mode if secure hosting cannot be completed. A live URL is optional. Avoid compressing financial or privacy gates to add features.
- **Completion gate:** H01/H03–H06 and core financial tests pass; empirical limits are documented.

## M6 — submission artifacts and freeze

- **Objective:** review and submit the actual prototype with accurate evidence.
- **Scope:** <=3 minute public/unlisted YouTube demonstration, rendered PDF pitch deck, public repository and final clean clone/run; live URL only if already safe/ready.
- **Dependencies:** M4/M5 complete, dashboard rule/deadline verified, owner submission access.
- **Deliverables:** concise problem -> real microphone/correction -> saved record -> later receipt -> impact demo, PDF deck, source/model acknowledgements and exact submission commit.
- **Acceptance tests:** accessible video link/duration, PDF pages visually checked, no visible keys/customer PII, demonstrated workflow matches current commit, Docker verification and known limitations reviewed before immutable submission.
- **Complexity / branch:** medium, reserve E 2–3 h; `docs/submission`.
- **Failure/rollback:** before verification fix/re-record errors; after verification respect immutability. Do not claim fake demo actions or silently change the referenced commit.
- **Completion gate:** final artifacts reviewed and submitted by the owner/authorized workflow. Phase 0 does not create or submit these artifacts.

## Optional M7 — keyless/local and polish, only after core gates

- **Objective:** improve independence or convenience without threatening the demonstration.
- **Scope:** choose **one** local ASR + Q4 interpreter, browser/eSpeak evaluated TTS, pinned/cacheable weights and optional CPU/GPU profile; alternatively PDF invoices/draft recovery/additional evaluated languages. No inventory/ERP expansion.
- **Dependencies:** all core tests green, hardware budget/free RAM, model/license/quantization review and enough time before cutoff.
- **Deliverables:** only the chosen optional feature, real evaluation and updated ADR/config docs.
- **Acceptance tests:** same A01/A02 with real inference, first-download/offline-cache behavior, unavailable local service leaves shell alive, no mocks; invoice PDF visually checked if chosen.
- **Complexity / branch:** high/uncertain, E 4–10+ h local inference; `feat/local-inference` or a separate narrow optional branch.
- **Failure/rollback:** profile off by default, revert optional provider without changing domain schema, never block required app startup on a model download.
- **Completion gate:** independently demonstrated benefit and no core regression; otherwise defer beyond hackathon.

## Future collaboration without conflicting ownership

Baseline is one developer. After M1 contracts stabilize, optional separate contributors can own frontend capture/card, narrow provider adapters, and consenting-speaker evaluation/docs. The domain integrator owns reducer/confirmation, shared Pydantic schema, migrations and operation semantics. Frontend consumes generated contracts; provider contributors do not edit financial write paths. Merge small branches behind green core tests; avoid simultaneous schema/migration edits and avoid assuming extra people in deadline estimates.

Stop scope in this order: additional languages/notifications/local profiles, PDF invoices, live hosting, then visual polish. Preserve real microphone, spoken clarification, correction, explicit confirmation, persistence, dues and settlement. If those cannot pass, report an incomplete prototype honestly rather than expanding a dashboard around a broken core.
