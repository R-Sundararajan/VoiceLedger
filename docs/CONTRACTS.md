# Data and provider boundaries

- IDs are server-generated. The server selects the ledger and associates drafts and confirmation recovery with the browser session.
- Amounts use integer `*_paise` fields; null means unknown. Omitted proposal fields are unchanged; explicit clear operations remove a draft value.
- Dates are local ISO dates; events use UTC timestamps. Relative dates use a recorded Asia/Kolkata reference and appear as concrete dates in summaries.
- Updates require an expected version; confirmation also binds a current summary token and idempotency key. Conflicts require review.
- Interpretation uses strict schemas and current-turn evidence. Models cannot author balances, owner IDs, SQL, confirmation tokens or save status.
- Providers expose initialization/ready/error states and bounded typed failures. Local mode never requires cloud credentials; changing provider is explicit.
- Transcripts and audio are excluded from normal logs. Raw audio is not retained.
