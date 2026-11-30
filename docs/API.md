# Application API

The machine-readable OpenAPI schema is available at `/openapi.json`. Bootstrap automatically issues an HttpOnly, SameSite=Strict browser session cookie, with Secure set in hosted mode. Mutations require a matching `Origin` and the bootstrap response's `csrf_token` in `X-CSRF-Token`. The server selects the ledger. Hosted visitors share its confirmed records, and each browser session has its own draft and confirmation recovery.

| Endpoint | Behavior |
| --- | --- |
| `GET /health/live` | Process liveness |
| `GET /health/ready` | Readiness after storage initialization, independent of inference. Hosted probes allow PostgreSQL compute to sleep. |
| `GET /api/bootstrap` | Establish or resume a browser session and return card, records, capabilities and CSRF token |
| `GET /api/state` | Current session's active draft and this business's records/dues |
| `GET /api/capabilities` | Selected provider and initialization/availability per stage; no secrets |
| `POST /api/turns` | Text recovery through the same real interpreter and deterministic engine |
| `POST /api/drafts/{id}/confirm` | Explicit manual recovery confirmation of a current version/token with idempotency key |
| `POST /api/drafts/manual` | Review structured `fields` without inference. Supply an open `invoice_id` to begin a payment. Returns a draft and speech ID. |
| `POST /api/drafts/cancel` | Cancel the matching `draft_id` and `expected_version` |
| `GET /api/invoices/{id}` | Ledger invoice, recorded receipts, methods, dates and remaining balance |
| `GET /api/operations/{key}` | Reconcile a confirmation whose acknowledgement was lost |
| `GET /api/speech/{id}` | Authorized, short-lived server-authored response as signed-16-bit little-endian 24 kHz mono PCM |
| `WS /api/voice` | Browser audio session with origin, session and initial CSRF validation |

A text turn supplies `text`, `turn_id`, `draft_id`, `expected_version`, `language` and the current `summary_token` when confirming. A response contains a validated draft, response text/kind, speech ID and any committed operation or dues result. Conflict responses require reviewing the updated state rather than blindly repeating a write with a new key.

The voice socket first accepts `{ "csrf_token": "..." }`, then sends `ready`. Each utterance begins with a `begin` message containing a fresh `turn_id`, current `draft_id`, `expected_version`, `language` and summary token. Binary frames are **16 kHz mono signed-16-bit little-endian PCM**, resampled continuously from the actual browser AudioContext rate. `end` finalizes the utterance. The server returns processing status, a genuine final transcript, then a result or typed error. Recognition runs after utterance completion; transport streaming does not create synthetic partial transcripts.

Pause capture during response playback. After playback and an echo guard, a new utterance may begin. Stop microphone tracks and close the socket on cancellation/navigation/backgrounding. On lost connection, fetch current state and reconcile an uncertain confirmation by its original operation key. Never automatically replay a stale confirmation.

Amounts are integer paise, dates are local ISO dates and unknown values are null. Responses use `401/403` for authorization/origin failure, `409` for stale/conflicting writes, `422` for invalid facts and `503` for unavailable inference. Error bodies use a safe `code` and `message`; provider bodies/transcripts are not reflected in logs.

Browser JSON bodies are limited to 32 KiB before parsing (`413` when exceeded). Audio is limited by `MAX_AUDIO_SECONDS`. Bootstrap and socket openings have per-address rate limits. Ledger mutations and inference requests also have per-address and per-session limits. Confirmation tokens expire after five minutes. Speech response identifiers are session-bound and expire after five minutes.

To begin a draft, send a null draft ID and version zero. Subsequent turns and structured edits require the exact ID and version returned by the server. Structured money inputs are decimal rupee strings. An omitted field is preserved, null clears it, and "0" explicitly records zero. A review never posts a receipt. Confirm its latest version and token to write the transaction.

When a selected Sarvam stage lacks its API key, capabilities report `missing_key` for that stage. A missing speech synthesis key yields `speech_id: null` on text responses. Structured review, confirmation and invoice queries operate independently of inference.

If the browser cannot open the voice WebSocket, the client captures one bounded utterance and submits the same PCM format to `POST /api/transcriptions?language=hi-IN`. This endpoint requires a session, matching origin and CSRF token, and an `application/octet-stream` body. It returns the transcript only. The client submits the transcript through the version-bound turn endpoint. The bootstrap response includes available input locales and the command guide for each.
