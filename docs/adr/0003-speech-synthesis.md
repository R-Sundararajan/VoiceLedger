# ADR 0003 — genuine spoken responses

Date: 2026-11-29. Status: **Proposed**, pending actual Tamil/English playback and intelligibility tests.

## Context

Clarification and confirmation must be audible synthesis. Installed browser voices vary; a text-only message or progress chime does not satisfy the voice workflow. Heavy local TTS increases cold start and memory risk.

## Decision

Propose explicit Sarvam `bulbul:v3`, speaker `shubh`, using server-rendered facts and native-script Tamil prompts. Pin request parameters rather than relying on a mutable default. Use short utterances. Document actual pronunciation/voice performance, including ₹ amounts, dates and customer names.

The [current API](https://docs.sarvam.ai/api-reference/text-to-speech/convert) also recommends newer `bulbul:v4-flash` for new integrations. v3 is a deliberate initial baseline because of its simple established named-voice contract; v4 uses another voice catalog. Evaluate v4 on the same prompt through the same adapter if onset/quality improves; this is a parameter/model decision, not another integration.

## Alternatives and consequences

Browser SpeechSynthesis is a small optional fallback only if a matching real voice is available and playback succeeds; local versus remote depends on the voice. No Tamil voice means explicit unavailability/language recovery, not silent English pronunciation. Indic Parler-TTS is ~0.94B/gated and larger to provision; newer Indic-Speak is larger/custom licensed. Piper's voice language/license must be checked independently. eSpeak NG is a possible compact keyless Tamil fallback with visibly lower/robotic quality after intelligibility and distribution review.

Pause recognition during playback and guard echo before auto resume. If playback fails, keep the card available and request an accessible acknowledgement/retry; do not mark speech as delivered.

## Gate / revisit

M1 actual generated audio; M3 real Android/Safari playback and no recapture. Measure meaningful first-playable response, not provider request completion alone. Switch only on evidence; no fabricated TTS benchmark.
