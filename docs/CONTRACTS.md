# Proposed shared contracts

Status: design contract for review, not an implemented API. Schema changes must update the domain tests, frontend types and ADRs together. Python Pydantic models should generate JSON Schema/OpenAPI and TypeScript types; avoid manually maintaining two divergent schemas.

## Ownership and representation

- Every durable business record carries `business_id`; session authentication supplies it. Requests do not choose it. Cross-record references must match the same business, enforced with composite foreign keys or equivalent transactional checks plus tests.
- IDs are UUID strings; amounts are nonnegative integer paise (`*_paise`) within a documented safe bound of 1,000,000,000 paise for MVP fields. Reject booleans/floats as integers. API consumers must not calculate authoritative totals.
- Unknown values are `null`; omitted patch fields mean unchanged. An explicit `clear` operation removes a known draft value. Arrays are edited by stable draft item ID, not overwritten by an LLM's new full draft.
- Dates are `YYYY-MM-DD`; events use UTC RFC3339 timestamps. Resolve relative dates using a recorded local date and `Asia/Kolkata`. Store original phrase and resolved date separately.
- Domain schema version begins at `1`. Clients send `expected_version`; the server returns the new version on accepted changes. `409` means conflict, not a retry with automatically overwritten state.

## Interpretation proposal

Allowed intent enum: `new_job`, `update_draft`, `query_dues`, `record_payment`, `confirm`, `cancel`, `unknown`. Provider output is an untrusted proposal containing:

```json
{
  "schema_version": 1,
  "intent": "update_draft",
  "changes": [
    {
      "field": "expense_amount",
      "draft_item_id": "server-supplied-item-id",
      "operation": "set",
      "value_text": "450 rupees",
      "evidence_text": "material cost 450"
    }
  ],
  "customer_mention": null,
  "invoice_mention": null,
  "ambiguities": [],
  "confirmation_evidence": null
}
```

The example demonstrates the wire shape; it is not a production response or canned interpretation. The actual strict schema restricts fields, operation/value unions and collection sizes, forbids extra keys and validates evidence as a substring/span of the current turn. Provider output cannot set balances, ownership, database IDs, summary tokens or commit status. A supplied draft item ID must match server-issued candidates. Ambiguous reference to one of multiple material expenses triggers a question.

Amount normalization is a deterministic second step from exact text and optional normalized decimal strings. Never accept an LLM's arithmetic. “One and a half thousand” can normalize to 150,000 paise only through a tested grammar; unfamiliar or conflicting amounts require clarification. Model confidence is not calibrated evidence and cannot authorize a write.

## Provider interfaces

| Interface | Input | Output / responsibility |
| --- | --- | --- |
| `STT.transcribe` | Bounded audio bytes, validated MIME, language hint, correlation ID | Final transcript, optional provider confidence/timestamps, actual provider/model metadata; never a business write |
| `Interpreter.interpret` | Current turn, relevant draft snapshot/candidates, intent schema, local reference date | Validated proposal or typed interpretation error; no arbitrary tools/SQL |
| `TTS.synthesize` | Server-rendered response text, BCP-47 language, voice | Audio bytes/stream, codec and metadata; browser alternative exposes verified voice capability |

All interfaces expose availability (`ready`, `missing_key`, `initializing`, `unavailable`, `unsupported_language`) and typed failures (`timeout`, `auth`, `quota`, `rate_limited`, `invalid_output`, `network`). No silent fallback between providers or languages. Log timing/provider metadata without audio, transcript or secrets. Initial adapters: Sarvam STT, NLU and TTS; browser TTS is the only small optional adapter. No adapters for all researched providers.

## Planned HTTP boundary

| Method / route | Contract |
| --- | --- |
| `GET /health/live` | Process is alive; no upstream calls |
| `GET /health/ready` | Database reachable/migrated; no dependency on AI availability |
| `GET /api/v1/capabilities` | Sanitized provider/language/auth state, never keys or raw error bodies |
| `POST /api/v1/sessions` | Create a voice/text session and draft context, no financial record |
| `POST /api/v1/sessions/{id}/turns` | Multipart bounded audio or a strictly separate text-recovery request; `turn_id`, `expected_version`, optional active summary token |
| `GET /api/v1/drafts/{id}` | Authorized snapshot including unknowns, totals, pending question and version |
| `POST /api/v1/drafts/{id}/confirm` | Explicit manual recovery confirmation; `expected_version`, `summary_token`, `Idempotency-Key` |
| `POST /api/v1/drafts/{id}/cancel` | Invalidate summary and draft; no financial write |
| `GET /api/v1/dues` | Committed, authorized outstanding invoices; no generated/fake rows |
| `GET /api/v1/operations/{key}` | Reconcile a lost commit acknowledgement without reapplying it |

The voice-turn path uses the same confirmation service after independently validating positive confirmation against the active summary; it cannot trust a client `confirmed=true`. Never expose a generic model-to-database endpoint. Initial transport can be bounded request/response with progress states; add SSE only if measurements justify intermediate server updates. A recorder `timeslice` is not proof of streaming STT.

Error body: `{ "code": "stale_draft", "message": "Review the updated summary.", "retryable": false, "correlation_id": "..." }`. Use `401/403` for auth/ownership, `409` for state/idempotency conflict, `413/415` for audio size/codec, `422` for business validation, `429` for rate limits, `503` for unavailable inference. Hide provider response bodies from users/logs if they may contain PII.

## Summary and commit binding

1. Validate required fields, customer/invoice selection, amount/date resolution and draft version.
2. Build a canonical summary from server facts and calculated totals. Issue an opaque token bound to business, session, draft ID, version, summary digest and expiry (initial proposal: five minutes).
3. Make the summary available visually and through real speech. Record successful playback or an explicit accessible/manual acknowledgement. If playback fails, do not pretend the summary was heard.
4. Accept only an unambiguous positive confirmation after this summary. A correction, cancellation, uncertain/negated phrase or older token returns to clarification. A fresh summary token never carries across financial edits.
5. Start a short database write transaction. Recheck authorization, version, active token, expiry, current invoice due and draft not already committed. Consume confirmation and insert financial rows, audit and idempotency result atomically.
6. Commit, then say/show saved. If the response is lost, reconcile by idempotency key. Same key with a different request hash conflicts. Unique `(business_id, draft_id)` commit identity prevents two different keys committing one draft.

Duplicate turn delivery also has unique `(session_id, turn_id)` identity. Interpret each accepted turn once; late provider responses for older versions cannot mutate the latest draft. Providers/network calls must finish outside database write transactions.

## Minimal required fields

New job: resolved/new customer proposal, work description, explicit billed amount, payment status (unpaid/partial/paid), receipt amount if any and method for a positive receipt. A collection date is asked when a balance is promised; an unspecified date can remain visibly unknown for an ordinary unpaid job. Expense amount/status may remain unknown if not spoken; known incurred cost with unknown paid status cannot generate a numeric net-cash figure. An explicit material-expense zero is different from no expense information.

Later payment: one selected existing invoice, positive receipt amount within remaining due, receipt method and explicit confirmation. New job/service fields are invalid in this write operation. Keep original service wording alongside any normalized label.
