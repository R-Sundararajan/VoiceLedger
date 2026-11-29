# Contributing

Read [AGENTS.md](AGENTS.md), [STATUS](docs/STATUS.md) and the relevant ADR before changing the design. Phase 0 contains no application. Phase 1 requires the owner's review/authorization.

Use one focused branch such as `feat/confirmed-ledger` or `feat/microphone-session`. Keep main reviewable and working at its documented maturity level. Commit cohesive changes with messages such as `docs: define provider and confirmation contracts`. Push normally; never force-push shared history. Review the current diff before staging and never sweep unrelated user files into a commit.

Solo development is the schedule baseline. If contributors become available, give frontend/audio, provider adapters and evaluation separate ownership after agreeing on [contracts](docs/CONTRACTS.md). One integration owner handles the domain reducer and migrations. Communicate schema changes before dependent work; do not create competing migration heads.

For an implementation PR, state the user-visible behavior, related acceptance IDs, validation performed and remaining limits. A financial change needs invariant/idempotency/authorization tests; an audio change needs real-device evidence. Test doubles belong only in tests. Do not claim microphone, language, startup or latency validation from synthetic fixtures.

Update STATUS with what actually works. An architectural change needs an ADR, contract adjustments and matching requirements/tests. Research links must identify provenance and access date. Do not copy competitor source without a verified license; public GitHub visibility is not permission. The repository's own license remains an owner decision.
