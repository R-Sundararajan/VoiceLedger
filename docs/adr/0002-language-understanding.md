# ADR 0002 — hybrid interpretation and deterministic authority

Date: 2026-11-29. Status: **Proposed implementation/provider; accepted constraint that AI cannot control finances or writes.**

## Context

Rules alone are brittle for unseen names, services and code-mixed correction. A model alone can overlook negation or produce plausible but wrong totals. JSON validity does not make a transaction correct.

## Decision

Use a strict-schema interpreter to propose intent/evidence/whitelisted patches, followed by deterministic amount/date normalization, customer/invoice resolution, reducer and validation. Propose Sarvam `sarvam-105b-conversations` on documented V1 chat with strict JSON Schema, bounded context/output and no unnecessary reasoning. Validate every result independently; never accept balances/SQL/ownership/commit flags from a model.

Bypass model interpretation only for safe, unambiguous narrow grammar such as cancel, repeat and an amount answering the explicit pending slot. Conservative confirmation still requires the latest summary binding and negation/ambiguity checks. Never implement production exact-match acceptance utterances.

## Alternatives and consequences

Traditional NLP/NER/form frameworks require domain/language data and training/setup. Borrow explicit slot/question patterns without the framework. All-turn cloud LLM adds unnecessary calls; small Qwen3 4B Q4 can later implement the same interface but needs semantic evaluation and model provisioning. End-to-end voice agents obscure boundaries and add scope.

Use server-authored localized response templates populated with validated facts. This limits hallucinated financial explanations. Local templates are real application prompts, not simulated AI interpretation.

## Gate / revisit

Pass held-out intent/patch, amount/date ambiguity, unseen names and negated confirmation tests. Verify exact model's strict-schema behavior with a real call. A failed/invalid proposal returns a concise recovery question; it does not write. [Contracts](../CONTRACTS.md), [Sarvam documentation](https://docs.sarvam.ai/api/token-factory/chat-completions) and TEST_PLAN define the boundary.
