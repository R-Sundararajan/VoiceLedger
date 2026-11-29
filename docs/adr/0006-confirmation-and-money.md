# ADR 0006 — financial authority and confirmed atomic writes

Date: 2026-11-29. Status: **Accepted project constraint; implementation pending.**

## Context

Voice can be incomplete, mistaken, negated, duplicated or delayed. ₹1,500 billed with ₹1,000 received and ₹450 incurred cost describes different revenue/receivable/cash facts. A fluent model response cannot authorize a financial mutation.

## Decision

Use strict integer paise, unknowns distinct from zero and deterministic financial formulas. Persist versioned conversational drafts separately from financial/customer records. Confirm only the latest canonical summary, bound to authenticated business/session, draft/version, digest and expiry. A correction invalidates it. No positive-confirmation substring matching and no trust in a bare model label.

Atomically recheck authorization/version/due, consume confirmation, create the connected financial rows, audit and idempotency result. Unique business+draft prevents two different keys committing a draft; same key/different payload conflicts. New customers are also created only on confirmed commit. Later payment refers to a selected existing invoice and resolves its reminder when settled. No implicit FIFO allocation or invented invoice.

## Alternatives and consequences

Immediate save after extraction is rejected. LLM-authored SQL/totals/owner IDs are rejected. Optimistic UI may show a draft but never “saved” before database commit. An uncertain response is reconciled with the original operation ID. A saved-record correction needs an audited, separately confirmed amendment; silent historical edits are out of scope.

These rules may add a clarification/confirmation turn. That cost is intentional. Incurred-versus-paid material status must remain visible, including conditional ₹550 net cash in the acceptance example.

## Validation

M2/M4 must test negation, unknowns, stale/expired summary, duplicate/reordered requests, simultaneous payments, rollback and same-name resolution. The temporary Phase 0 probe demonstrates primitives only; it cannot mark the application compliant. Contracts/requirements/test plan must stay aligned with this ADR.
