# ADR 0005 — small CPU-compatible Compose deployment

Date: 2026-11-29. Status: **Proposed topology; accepted no-key main-screen startup constraint.**

## Context

Supplied FAQ requires `docker compose up` showing the main screen without `.env` or real keys. A GPU or optional provider cannot be necessary for startup. The current development engine is stopped; no app/container exists in Phase 0.

## Decision

One multi-stage image: Node builds the TypeScript frontend, Python/FastAPI serves its assets and API. One default Compose app service with a named SQLite data volume; publish loopback only. No mandatory inference/database sidecars, GPU reservation, model download or external health dependency. Configuration has code/Compose defaults and no required `env_file`.

Readiness checks database/migrations, liveness checks process, capability status reports missing keys and unavailable providers. Lazily/boundedly initialize integrations; a failed optional model import does not take down the shell. First build still requires image/package network access; keyless is not air-gapped installation.

## Alternatives and consequences

Separate frontend server + API adds a service/origin without MVP benefit. PostgreSQL/Redis/multiple model services increase setup risk. Add one optional Ollama/local inference profile only after core gates, with persistent model cache, explicit initialization size/license/revision and no default dependency edge. GPU override must be opt-in and independently tested.

TLS/auth are required when exposing to phone/LAN/public users. A small reverse proxy or existing trusted HTTPS host is optional deployment infrastructure. Do not tunnel unauthenticated local-owner mode. ARM64 support is a test target, not a Phase 0 verification.

## Gate / revisit

M1/M5: clean CPU checkout, absent `.env`, absent provider key/GPU, accessible main screen, persistent volume, optional-provider failure and no fake inference. Use [Compose documentation](https://docs.docker.com/compose/gettingstarted/) and exact dependency/image pins during implementation. No Compose scaffold is added during Phase 0 just to imply this gate passed.
