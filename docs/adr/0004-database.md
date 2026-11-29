# ADR 0004 — SQLite for the initial ledger

Date: 2026-11-29. Status: **Proposed**, pending real application migration/integrity tests.

## Context

One service professional and a single application process need durable transactional storage, not distributed infrastructure. PostgreSQL improves concurrent multi-process writes but introduces a service, credentials, initialization and deployment maintenance.

## Decision

Use SQLite in a named local Docker volume, SQLAlchemy 2 mappings and Alembic migrations. Enable foreign keys on every connection, WAL and a bounded busy timeout. Use integer paise/check constraints, scoped foreign keys, unique idempotency identities and atomic short write transactions. Do not call providers while holding a write lock. One app worker initially; compute invoice balances from confirmed receipts.

SQLite has one writer even in WAL mode. `BEGIN IMMEDIATE`/equivalent serialization plus version checks must protect due/receipt changes. Do not place the DB on an unverified network filesystem or share its volume across replicas. Use an online backup mechanism to account for WAL state.

## Alternatives and consequences

PostgreSQL becomes appropriate for multiple application replicas, meaningful write contention, managed multi-tenant requirements or a demonstrated operational need. A small hosted app can still use SQLite with persistent local disk and backups. JSON files/browser localStorage do not provide the required write integrity. No Redis/message broker is needed.

The Phase 0 temporary probe shows SQLite primitives, not a validated application ORM/migration implementation. [SQLite's own guidance](https://sqlite.org/whentouse.html) informs deployment choice.

## Gate / revisit

M2/M4: real migrations, rollback, concurrent invoice receipts, stale summary and duplicate-key tests. M5: container restart/volume persistence. Revisit on actual concurrency/replica requirements; preserve database-independent domain rules and a tested migration/export path.
