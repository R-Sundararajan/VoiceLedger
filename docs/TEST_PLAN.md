# Test and evaluation plan

All application tests below are **planned**. The standard-library [Phase 0 probe](../scripts/phase0_probe.py) covers only SQLite primitives and arithmetic; its success is not application acceptance. Track real executions in STATUS and benchmark records with configuration and failures.

## Layered automated and real-world tests

| ID | Requirement / scenario | Test and pass evidence |
| --- | --- | --- |
| T01 | H01/P01 genuine microphone | Real browser mic, human utterance not seen in fixtures, provider metadata/timing, real saved draft/record. File-upload tests alone do not satisfy it |
| T02 | P01 spoken clarification/confirmation | Audible synthesized question and current-summary playback on actual device; playback error prevents automatic listening/assumed acknowledgement |
| T03 | P02 multilingual/generalization | Held-out Tamil-English/native Tamil/Indian-English and optional Hindi-English recordings; new names/services/amounts, no acceptance-string branches |
| T04 | P02/P03 incomplete form filling | Job missing receipt prompts one question; answer merges into same draft. Off-topic/new-job interruptions do not replace current state silently |
| T05 | P04 contextual correction | Change material 400 -> 450 and compare unrelated fields; multiple expenses require target selection; native/Latin-script correction/negation variants |
| T06 | P05/P12 confirmation | Positive current confirmation saves; negated/uncertain/mixed clauses, background “yes”, expired summary and cancellation do not. A model `confirm` label alone cannot save |
| T07 | P07/P09/P11 resolution | Duplicate names/invoices, relative Friday around midnight/local timezone, same-day Friday/next Friday ambiguity, explicit date in summary |
| T08 | P06–P08/P11 finance | Partial/full/no receipt, incurred-but-unpaid costs, unknown paid status, exact paise decimals, maximum/range limits, unsupported fraction, overpayment; settlement resolves reminder without creating job/invoice |
| T09 | Q03 concurrency/replay | Same turn twice, same key twice, same key/different payload, two keys/same draft, two payments racing current due, stale draft versions, late inference result; zero duplicate financial rows |
| T10 | P06/H03 persistence | Real app DB and Compose named volume survive container recreation. Rollback leaves no orphan customer/job; foreign-key/business-scope checks enabled on each connection |
| T11 | P10 browser permissions/state | Permission denied/revoked, wrong device, silent capture, long clip, background tab/phone lock, unsupported codec, assistant echo; explicit recovery and stopped tracks |
| T12 | P10/H05 network/provider errors | Missing/invalid key, quota exhaustion, 429/Retry-After, timeout, malformed schema, unsupported language, connection loss before/after commit; reconcile uncertain acknowledgement by original operation key |
| T13 | H03/H04 CPU/keyless deployment | Fresh checkout with no `.env` and no keys/GPU: `docker compose up`; real main screen, live/ready endpoints, capability failures explicit. No fake data seeding in normal startup |
| T14 | Q05 security/privacy | Cross-business IDs/queries blocked; hosted missing auth locked; no secrets in bundle/image/logs; CSRF/origin/size/decode limits; raw-audio temp cleanup and draft TTL on success/failure |
| T15 | Q01/Q02 UX/latency | Per-stage monotonic timing, meaningful speech onset, task time/taps and clarifications; compare same tasks using manual entry |

Unit tests target domain invariants and reducer behavior; integration tests target real SQLite transactions and HTTP/provider failure boundaries. Test doubles are permitted in isolated automated tests and must not be selectable in production. A passing mocked STT integration is not a language or microphone result.

Money assertions: bill 150,000 paise; receipts 100,000; material incurred 45,000; due 50,000; margin 105,000. If materials paid 45,000, net cash 55,000. Unknown paid cost => unknown net cash. Second receipt 50,000 => receipts 150,000, due zero, reminder resolved; job/invoice count remains one. Use property tests where useful for nonnegative bounded bills/receipts and exact integer totals, plus explicit adversarial tests; do not merely mirror implementation lines.

## Consenting-speaker evaluation set

Begin with a **small feasibility set**: 3–5 consenting speakers, ~30–50 utterances and at least 10 complete multi-turn tasks. It can reveal blockers, not establish population-level accuracy. Expand toward 100–150 utterances/25–30 tasks only if the core build is ready. Report actual sample sizes, speaker distribution and confidence/limitations.

Record real speech with consent explaining purpose, storage duration, provider upload and deletion. Use pseudonymous speaker IDs and fictional customer details; speech itself remains genuine. Store raw recordings outside Git in access-controlled storage with a consent manifest; use a proposed short retention period such as seven days for hackathon evaluation, then delete unless separately agreed. No actual customer financial data is necessary.

Stratify Tamil-English versus Tamil versus Indian English; optionally Hindi-English. Include native-script output, transliterated text in recovery tests, fast/slow speech, workshop noise at documented conditions, varied microphones, unseen customer names and payment terms. Include “illa”, “not”, “don't save”, “save pannadhe”, ambiguity in fifteen/fifty, number words, paise, “one and a half thousand”, “no money yet”, promised Friday and a correction to an already summarized draft. These are seed categories, not a finite production phrase list.

Split by **speaker and scenario template**, not random clips from the same script. Keep at least one speaker and new entities/paraphrases held out from prompts/rules. Avoid recording the exact acceptance sentences repeatedly and treating memorization as generalization. A human native speaker reviews references and intended facts; double-review financial/date labels where possible. Record all exclusions and failed tasks.

Evaluation labels: utterance transcript, language/mix, intent, evidence spans, patch target/value, ambiguity/negation, expected next state/question, explicit confirmation polarity, invoice candidate/selection, final committed facts and expected row counts. Date cases freeze a reference local date/timezone. Keep both intended meaning and ASR text so interpretation can be evaluated independently from ASR.

## Metrics and reporting

| Metric | Definition / caution | Initial goal, not result |
| --- | --- | --- |
| WER / character error | Reference/aligned transcript error; report tokenization and script normalization, preserve financial tokens | Diagnostic by language/noise; no universal WER gate |
| Critical-entity accuracy | Exact billed/receipt/expense amount, customer/invoice identity and date matches; separately report omissions/inventions | Aim >=95% on small held-out set, report raw numerator/denominator |
| Intent / patch accuracy | Correct intent plus target/operation/value; corrections must preserve untouched fields | Aim >=95%, with adversarial negation report |
| Task success | Entire task reaches correct confirmed durable state with no duplicate/orphan records | Aim >=90% small-set feasibility; every financial commit must satisfy invariants |
| Clarification turns | Count mandatory and avoidable questions, unresolved tasks and user corrections | Track distribution; fewer questions cannot justify guessing |
| Response latency | Speech end -> meaningful first playable response; median/P95, by stage, cold/warm/provider/device | Median ~<=3 s, P95 <=6 s as engineering targets |
| Task duration / interactions | First tap -> correct commit, total taps/typed interventions, including failures and retries | Compare with manual baseline; no invented speedup |
| Financial correctness / duplicates | Invariant violations, wrong-target writes, duplicate job/invoice/payment count | Zero violations/duplicates in tests and observed demos |

Record model ID/revision or provider response metadata, prompt/schema revision, date, client/browser version, sample rate/codec, server hardware, network condition, clip duration, trial count and errors. Use monotonic clocks for stage duration; client measures actual playback onset and total task time. Do not sum mixed client/server wall clocks as a latency trace. A chime or filler response does not end the meaningful-response stopwatch.

For small samples P95 is unstable: state the percentile method and sample size; report per-trial values and timeouts rather than a polished percentile alone. Do not silently remove cold starts, retries or failed speech turns from success/latency reporting.

## Manual baseline and first experiments

Use matched tasks: new partially paid job with material cost/correction, dues query and later payment. Have the same participants complete voice and a small equivalent manual entry form in counterbalanced order to reduce practice effects. Match final facts and confirmation safeguards. Measure time, interactions, errors and assistance needed; include participant familiarity with typing/language. With a few speakers report case studies, not a statistically established productivity gain.

First Phase 1 experiments, timeboxed to roughly 30–60 minutes: one native Tamil speaker's unseen 5–12 second clip, one correction and one negated confirmation through actual STT/schema/TTS; then one phone's HTTPS permission/codec/playback path. If the primary fails, evaluate one alternative on the same clips, update the ADR and stop expanding the provider matrix. Model-download experiments need an explicit size/RAM/necessity statement before initiation.

Submission verification is a final gate: clean CPU/keyless startup, real unedited core task evidence, repository visibility/commit, video <=3 minutes, PDF visually checked and no secrets. The supplied rules make successful verification immutable; do not submit first and plan to repair afterward.
