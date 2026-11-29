# Requirements and acceptance criteria

Baseline: 29 November 2026. Status: proposed product specification, with supplied hackathon constraints treated as requirements. All application acceptance tests are pending. See [STATUS](STATUS.md).

## Official requirements and source precedence

`H-FAQ` means the detailed official FAQs supplied by the owner in the Phase 0 request. They have not been independently recovered from a public page. `H-WEB` means the [official public landing page](https://hackos.scaler.com/wispr/), accessed 29 November 2026. The landing page says detailed submission rules are released per round; it does not expose the supplied Docker/build FAQ. Treat H-FAQ as authoritative unless newer, dated official instructions establish a change.

The supplied Round 2 close is **30 November 2026, exact time unspecified**. H-WEB lists Round 2 as 27–29 November. Neither page freshness nor a crawl date proves that one supersedes the other. Verify the registered dashboard's exact cutoff and timezone immediately; do not assume midnight or promise another full day. No login, submission or organizer contact was performed in Phase 0.

| ID | Official constraint | Evidence | Acceptance / submission evidence |
| --- | --- | --- | --- |
| H01 | Voice is the end user's main input; deliver a working prototype | H-FAQ; H-WEB theme | Genuine microphone end-to-end task, not typed/replayed demo |
| H02 | Any language/stack permitted; no published mandatory latency, accuracy, accent or language threshold in supplied FAQ | H-FAQ | Do not invent judging thresholds; document evaluated languages |
| H03 | `docker compose up` shows main screen with no `.env`, real keys or dedicated GPU; no mandatory template | H-FAQ | Clean CPU-only start and main-screen screenshot/browser inspection |
| H04 | Document every supported environment variable with safe values; commit no real secrets | H-FAQ | `.env.example` matches implementation config and secret scan passes |
| H05 | Missing credential features may show “key not set” | H-FAQ | Application stays up; each unavailable capability is identified |
| H06 | GitHub repository must be public | H-FAQ | Verify repository visibility before submitting |
| H07 | Public/unlisted YouTube demonstration <=3 minutes and a PDF pitch deck | H-FAQ | Check video accessibility/duration and open rendered PDF |
| H08 | Live link optional; verified submission becomes immutable | H-FAQ | Final acceptance and artifacts checked before verification/submission |
| H09 | Livelihoods and Small Business track; deadline supplied as 30 November 2026 | Owner's selected track / H-FAQ | Confirm dashboard cutoff; submit under the correct track |

Requiring a fully functional keyless AI pipeline, offline mobile inference or full-duplex conversation would add scope beyond these rules.

## Product MVP

MVP language priority: Tamil-English/Tanglish and Indian English. Hindi-English is a second evaluation lane, not a promised supported language until measured. A provider's language list is not evidence that this product understands code mixing reliably.

| ID | Requirement | Traceable acceptance |
| --- | --- | --- |
| P01 | Real microphone session, real STT and real synthesized assistant speech | A01; T01/T02 in TEST_PLAN |
| P02 | Interpret unseen natural turns into a versioned draft, without memorized commands | A01/A03; T03/T04 |
| P03 | Ask one concise question for a missing critical field; merge answers into the same draft | A01; T04 |
| P04 | Corrections change only named fields and deterministic dependent totals | A01; T05 |
| P05 | Explicit unambiguous confirmation of current summary is mandatory | A01/A04; T06/T09 |
| P06 | Persistent, connected customer/job/expense/invoice/payment records | A01/A02; T08/T10 |
| P07 | Read outstanding dues from committed records and settle existing invoices | A02; T07/T08 |
| P08 | Distinguish revenue, receipts, receivables, incurred/paid costs, margin and cash | A01/A05; T08 |
| P09 | Customer/invoice ambiguity is clarified before writes | A03; T07 |
| P10 | Cancellation, permission/network/provider error recovery and text accessibility path | A04/A06; T11/T12 |
| P11 | Resolve a collection date explicitly and maintain an in-app reminder record | A01/A02; T07/T08 |
| P12 | No customer/financial record before confirmation; persisted drafts are permitted | A04; T06/T09 |

The minimal reminder in P11 is a due-date row/in-app due indicator and resolution on settlement. Notifications, background delivery and WhatsApp reminders are optional. This preserves the core acceptance scenario while deferring a reminder-delivery subsystem.

## Acceptance scenarios

### A01 — corrected, partially paid job

Use the supplied utterances as examples, never as production lookup strings. Test with different consenting speakers and additional unseen names/services/amounts.

1. With a real microphone, say the equivalent of “Ramesh veetla inniku wiring work mudichen. Total 1500 rupees. Material cost 400.” Create only a conversational draft. Customer/service/billed/cost fields appear; receipt and payment status remain unknown.
2. Assistant asks how much was paid using actual synthesized speech. Reply “1000 cash kudutharu. Balance Friday tharuvaru.” Attach the receipt and collection-date proposal to this draft.
3. Reply “Illa, material cost 450.” Expense becomes 45,000 paise; customer, service, bill and receipt remain unchanged. Invalidate any earlier confirmation summary.
4. Resolve “Friday” against the session's explicit `Asia/Kolkata` reference date. For a fixed reference of Sunday **29 November 2026**, next Friday is **4 December 2026**. Speak/display the actual date and clarify if same-day/next-week semantics are ambiguous. Never anchor to a server's UTC date by accident.
5. The summary names the customer, work, ₹1,500 billed, ₹1,000 cash received, ₹450 expense, ₹500 due and resolved collection date. “Seri, save pannidu” (or an unseen unambiguous equivalent) confirms the current summary.
6. After successful atomic commit, display one customer selection, one job, one invoice, the expense, one receipt and the due reminder. Margin before other costs is ₹1,050. **If material cost is confirmed paid**, net cash after materials is ₹550. If paid status is unknown, label net cash unknown/conditional and offer clarification; do not invent a ₹450 cash outflow.

The acceptance fixture that asserts ₹550 explicitly sets expense-paid status to paid. The original spoken cost alone does not establish that fact. No amount becomes zero because it was omitted.

### A02 — actual dues and later GPay receipt

Ask the equivalent of “Yaaru yaaru balance kudukkanum?” Retrieve only this business's outstanding invoices. Say “Ramesh balance 500 GPay pannitaru.” Resolve the existing invoice, show/speak the ₹500 proposed receipt and require fresh confirmation. After commit, total receipts are 150,000 paise, balance is zero and reminder is resolved. Job and invoice counts are unchanged. Payment method is UPI; source label can retain GPay. This records reported receipt, not a verified transfer.

If Ramesh has multiple unpaid invoices, ask which job/invoice. Do not silently allocate to the oldest invoice. Repeated confirmation or a retry after lost acknowledgement returns the same receipt without another write.

### A03 — generalization and ambiguity

Use held-out customers, colloquial services, number words, native/Latin scripts and negation. Two customers with the same name require a non-sensitive discriminator. “Fifteen or fifty?”, “next Friday” with unclear reference, or a disputed payment amount requires clarification. A model-generated customer ID never bypasses ownership lookup.

### A04 — no premature or unsafe writes

“Don't save”, “save pannadhe”, “not yet”, background speech, silence and cancellation produce no financial write. A correction followed by a stale confirmation cannot commit. Cancellation may mark/delete a draft but cannot create a customer, job or invoice. Restart/retry cannot duplicate a commit. A post-save correction starts an explicitly confirmed amendment, not an unnoticed rewrite.

### A05 — unknown and independent financial facts

Missing receipt is unknown; “nothing received” is explicit zero. Expenses incurred but unpaid reduce margin, not cash. Payment cannot exceed the current invoice due in the MVP; reject and clarify instead of silently applying credit. Zero-price work is allowed only if explicitly stated. Negative bills/payments/refunds are outside the initial write path.

### A06 — honest degraded startup

Without keys, internet or a GPU, the main screen still loads through Compose once implemented. It shows real database/provider status. Missing STT/NLU prevents the affected voice operation with a clear recovery message; text input does not secretly substitute fake interpretation. Browser TTS can be used only with an actual matching voice and an explicit capability state. No test-double provider appears in production choices.

## Engineering objectives, not official rules

| ID | Objective | Evaluation |
| --- | --- | --- |
| Q01 | Approximately <=3 seconds end-of-speech to first meaningful spoken response on a supported warm path | Measure median/P95 per stage; budget in FEASIBILITY; not achieved |
| Q02 | One tap starts, auto endpoint detection and half-duplex auto resume | Count taps, accidental captures and clarification turns |
| Q03 | Zero financial invariant violations and duplicate commits in adversarial tests | Concurrency, stale version, atomic rollback and replay tests |
| Q04 | Mobile-first card with unknowns and accessible states | Real Android/iPhone testing, keyboard/screen-reader checks |
| Q05 | Minimal PII/audio retention and authenticated hosted access | Security tests and data-lifecycle inspection |
| Q06 | Fully keyless voice operation where feasible | Optional local profile must pass the same actual voice evaluation |

## Optional and excluded

Desirable after the complete vertical slice: PDF invoice, notification delivery, draft recovery across sessions, additional evaluated languages, optional local inference. Draft version persistence for integrity is essential; polished draft recovery UI is optional.

Out of scope: appointments, inventory, GST/tax compliance, payroll, actual UPI transfers, bank verification, extensive analytics, WhatsApp automation, model training, full offline mobile inference, multi-service distributed infrastructure and full-duplex interruption handling.

Phase 0 delivers researched documents, repository foundation and bounded feasibility probes. Creating a runnable application, pitch PDF or video belongs to later milestones and must not be represented as complete here.
