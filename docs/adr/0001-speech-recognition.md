# ADR 0001 — primary speech recognition

Date: 2026-11-29. Status: **Proposed**, pending access and real microphone/language evaluation.

## Context

Tamil-English names, costs and corrections are the primary risk. The deadline and CPU-only judging path make multi-model local initialization expensive. Wispr's official API exists but its [quickstart](https://api-docs.wisprflow.ai/quickstart) requires approved organization access; Flow desktop dictation is not an embeddable entitlement.

## Decision

Recommend Sarvam `saaras:v4`, utterance REST initially, `codemix` mode and evaluated Tamil/English language hint. [Current reference](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe) documents v4 and the relevant modes. Keep final transcripts and correction evidence; evaluate verbatim if normalization erases important meaning. A provider language list does not establish Tanglish quality.

Use `STT.transcribe` contract with typed errors, bounded audio and explicit availability. No key means unavailable STT, not a fake transcript. The app main screen cannot depend on this provider succeeding.

## Alternatives and consequences

Faster-Whisper multilingual small INT8 is the only proposed local fallback candidate; whisper.cpp is a native alternative, not another required integration. IndicConformer is language-directed/gated; newer Indic-Transcribe has custom/gated terms and needs separate review. Browser SpeechRecognition is device/service dependent and may be remote. Google/Azure are viable with existing account access but add setup not justified yet.

Cloud path has network/cost/retention dependency, but zero local weight downloads and one shared provider account. No benchmark or accuracy claim is adopted.

## Gate / revisit

M1: actual Tamil-English audio, unseen financial entities, correction and negation through STT; record errors/latency. Revisit if access fails, evidence is lost, code-mixed critical entities fail or retention is unsuitable. Any local weight download must declare size/RAM/license/revision first. See RESEARCH/model manifest.
