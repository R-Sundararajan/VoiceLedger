# Contributing

Read [AGENTS.md](AGENTS.md) and [architecture](docs/ARCHITECTURE.md), inspect existing work and use focused feature/fix branches. Make scoped commits; never force-push shared history or include unrelated changes.

Keep provider adapters separate from financial authority. Schema changes update API types, migrations and tests together. Financial changes need confirmation, invariant, ownership and idempotency tests. Audio changes need transport tests and clearly identified real-device evidence. Test doubles cannot be production providers.

Keep internal workflow context and experiments in ignored `workflow.md` / `.local/`. Never commit secrets, customer data or recordings. When local workflow context is absent, reconstruct it from source, tests and Git history. Update public docs to describe actual behavior and operating requirements.
