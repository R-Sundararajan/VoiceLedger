# Feasibility, resource budgets and decision

Assessment date: 29 November 2026, Asia/Kolkata. **No ASR, LLM, TTS, microphone or end-to-end latency benchmark was run.** All resource and timing budgets below are estimates or identified upstream measurements. Phase 0 measured hardware/tool availability and disposable SQLite primitives only.

## Development environment: observed

Read-only probes used PowerShell/CIM, `nvidia-smi`, Docker/Compose/WSL CLIs, Python module discovery and small public metadata requests. Initial sandbox CIM/WSL queries were denied; approved read-only queries returned the actual values. Initial zero/null CIM output was invalid and is not a hardware measurement.

| Item | Observed result | Implication |
| --- | --- | --- |
| OS | Windows 11 Pro, build 26300, 64-bit | Use Linux containers through Docker Desktop/WSL2 |
| CPU | AMD Ryzen 7 7840HS, 8 cores / 16 logical processors | Suitable for app development and bounded CPU model experiments |
| RAM | 15.29 GiB visible; about 4.09 GiB free at inspection | Nominal 16 GB class; free headroom is currently too tight for several resident models |
| GPU | NVIDIA RTX 4060 Laptop, 8,188 MiB total / 6,686 MiB free, driver 592.82 | Optional accelerated ASR/4B interpretation plausible; container CUDA and combined model fit unverified |
| Disk | D: ~73.59 GiB free; C: ~212.61 GiB free | Enough for a selected experiment; Docker/WSL disk location and image expansion still matter |
| Docker | CLI 29.6.1, context `desktop-linux`; engine pipe unavailable | Installed client does not establish working containers; Docker Desktop/engine stopped |
| Compose | `docker compose version` => v5.3.0 | Command exists; no application Compose file or startup test yet |
| WSL | Default version 2; `docker-desktop` and `Ubuntu-24.04`, both stopped | WSL2 installed; no Linux/CUDA/container workload exercised |
| Git | 2.55.0.windows.3; Credential Manager helper and configured author | GitHub connector confirms public repo and push permission; actual Git push checked at completion |
| Python / Node | Python 3.11.9; Node v24.18.0 | Enough for standard-library probes and future frontend build |
| Inference | `torch` importable in current Python; Faster-Whisper, CTranslate2, Transformers, ONNX Runtime and llama_cpp not importable | Package discovery is not a usable GPU runtime test |
| Ollama | No CLI on PATH, no running process found, usual executable path absent; cache directories empty | No usable local Ollama model/runtime established; no installation performed |

No heavyweight dependencies installed. No model weights downloaded. No credentials read or published. Docker was not started as a side effect of research.

## Resource comparison

**D** = upstream documentation/metadata; **E** = our capacity estimate, not a benchmark. Download sizes differ by format/revision; runtime includes allocations beyond weights. GiB and decimal GB are not interchangeable. Model-specific resource figures do not include OS, Docker, app and simultaneous models.

| Configuration | Weight download / disk | Runtime RAM | GPU VRAM | Cold / warm expectations |
| --- | --- | --- | --- | --- |
| Primary cloud-backed app | No local AI weights; image/build cache E ~0.5–1.5 GB, excluding toolchain cache | E ~0.3–0.8 GiB app, provision 1–2 GiB server initially | None | E warm app startup seconds; first image pull/build minutes; inference depends on network/vendor |
| Faster-Whisper `small`, CPU INT8 | E ~0.5 GB order of magnitude for converted model; verify exact artifact before download | D upstream small INT8 benchmark 1,477 MB; E reserve 1.5–2.5 GiB in our worker | None | E cached load 2–15 s, warm short clip 1–6+ s depending duration/CPU/settings; not measured here |
| whisper.cpp base / small | D FP-format table: 142 / 466 MiB disk, ~388 / 852 MB model memory | App/decoder adds overhead; E reserve ~0.7–1.5 GiB | None on CPU | Small quantizations may fit better; Tanglish quality/short-clip latency unknown |
| Qwen3 4B Q4 local | E ~2.3–3 GB GGUF; upstream F16 roughly 8 GB and is not the intended download | E ~3.5–5.5 GiB for bounded 2K–4K context plus runtime | E ~3–5 GiB if offloaded; keep KV/context bounded | E cached load 3–20 s; short structured generation 2–15+ s CPU, faster GPU plausible but unmeasured |
| IndicConformer 600M | D 600M; E FP32 weight floor ~2.4 GB, artifacts may be larger; gated | E 3–5+ GiB | E 2–4+ GiB if supported | CPU compatibility/performance and mixed-English quality need a separate experiment |
| Indic Parler-TTS | D 937.8M F32 => ~3.75 GB weight floor, plus text encoder/runtime artifacts; gated | E 5–8+ GiB | E 3–6+ GiB depending precision and utterance | Autoregressive generation; CPU conversational onset not established |
| Indic-Transcribe Core / Indic-Speak | D ~1.22B / ~3.30B parameters; E FP16 floors ~2.45 / ~6.60 GB; gated/custom terms | E multi-GB, exact runtime unknown | Unverified | More recent options; not anonymous/default-download candidates |
| Browser voice + compact VAD | No server weights; installed browser voices vary; optional Silero model order of MB | E tens of MB incremental for capture/VAD, device dependent | None required | Voice/language may be absent or network-backed; API presence is insufficient |
| Optional complete local fallback | E ~3–4 GB selected ASR+Q4 weights, plus images; provision 8–12 GB disk headroom | E 6–9 GiB combined app/models plus OS/WSL overhead | CPU possible; GPU E ~5–7+ GiB combined, not proven to fit | E 10–40+ s cached combined initialization; warm response may be 4–20+ s CPU |

The [Faster-Whisper benchmark](https://github.com/SYSTRAN/faster-whisper#benchmark) processes a 13-minute reference recording, not these short turns: its small CPU INT8 result is 1m42s/1,477 MB. Its large GPU table is for an RTX 3070 Ti, not this laptop. Do not scale those timings linearly into a promised per-turn latency. [whisper.cpp's table](https://github.com/ggml-org/whisper.cpp#memory-usage) is for its implementation/format, not proof of another runtime's memory use.

An 8 GB GPU does not justify keeping a large ASR, 4B LLM and Parler TTS resident concurrently. On this machine, free system RAM is currently the more immediate constraint. Close unrelated workloads/allocate Docker deliberately before any local benchmark. NVIDIA host detection does not verify WSL2 CUDA or the NVIDIA Container Toolkit.

## Compatibility matrix

Legend: **S supported architecture path** according to documented APIs/constraints; **C conditional** on listed setup; **X unsupported/out of scope** for this proposed configuration; **U unverified** on actual hardware. No S means an implemented VoiceLedger test passed: **all application execution remains U because the application is absent**.

| Deployment/client environment | Primary cloud path | Local inference on server | Full models on client | Conditions / network / keys |
| --- | --- | --- | --- | --- |
| Low-end Android browser | C | C: phone can use a capable LAN/remote server | X | Trusted HTTPS, permission, codec/playback test; phone runs capture/UI, not Qwen/ASR. Cloud path needs internet/server key |
| Mid-range Android Chrome/Edge | C | C via server | X for deadline | Same; browser recognition/voices are optional and language-service dependent |
| iPhone Safari | C | C via server | X for deadline | HTTPS, foreground session, user-gesture playback, codec detection and resume test; never assume Android behavior |
| 8 GB RAM laptop, no dGPU | S for lightweight client/server cloud design | C: small ASR + Q4 may pressure OS/Docker; <=3 s not promised | C only as server experiment | No GPU needed for cloud; enough free RAM/disk and internet/key required |
| 16 GB CPU-only laptop | S | C: reserve ~6–9 GiB plus OS overhead | C for host inference | Models initialized beforehand; code-mix semantics and latency U |
| This RTX 4060 development machine | S | C: CPU or optional CUDA path | C as development host | Docker engine must start; WSL GPU integration and combined fit U |
| CPU-only Docker judging environment | S for keyless main-screen design | C only if resources/network and opt-in models available | N/A | No mandatory GPU/model service; missing keys clearly unavailable; no claim of keyless core acceptance |
| Small cloud server, 1–2 GiB RAM | C for one user/cloud AI | X for full ASR+4B bundle | N/A | TLS/auth/storage, measured worker memory and provider internet access |
| Small cloud server, 8+ GiB RAM | C | C for bounded CPU fallback | N/A | Swap is not a latency strategy; one worker/model queue; quality U |
| Slow/unstable internet | C: degraded latency/retry/recovery | C if server reachable and already provisioned | X full offline phone | No cloud operation offline; reconcile writes by operation ID, no duplicate confirmation replay |
| Air-gapped environment, weights not initialized | S main-screen design only | X until licensed weights/runtime provisioned | X | No automatic model download promise |

Browser-specific evidence: [SpeechRecognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition) may use remote services and has limited availability; Chrome/Edge/Android/Safari API support must be checked at runtime and tested. [getUserMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) requires secure context; localhost exception applies to the laptop itself, not `http://192.168.x.x` on a phone. SpeechSynthesis availability does not guarantee a local Tamil voice. ARM64 CPU image compatibility is U; build and audio dependency wheels must be verified before promising multi-architecture delivery.

## Weighted architecture decision

Weights unchanged from the request: code-mixed recognition 20%, latency 20%, deployment 20%, deadline feasibility 15%, extraction reliability 10%, functional keyless operation 10%, maintenance/licensing 5%.

Do not turn absent speech measurements into precise quality scores. Scale 1 = weak fit, 3 = conditional, 5 = strong fit. **U[1–5] means unknown and contributes an interval**, not a measured midpoint. Fixed ordinal ratings are planning judgments grounded in deployment/access facts; they are not empirical rankings. Keyless scoring concerns the functional voice pipeline, because keyless screen startup is mandatory for every candidate.

| Candidate | Recognition 20 | Latency 20 | Deployment 20 | Deadline 15 | Extraction 10 | Keyless 10 | Maintenance 5 | Weighted interval / 5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A: managed pipeline, cloud model each turn | U[1–5] | U[1–5] | 5 | 4 | U[1–5] | 1 | 3 | 2.35–4.35 |
| B1: fully local CPU, small ASR + Q4 + local TTS | U[1–5] | U[1–5] | 2 | 1 | U[1–5] | 5 | 3 | 1.70–3.70 |
| B2: larger GPU/Indic ASR + LLM + neural TTS | U[1–5] | U[1–5] | 1 | 1 | U[1–5] | 5 | 2 | 1.45–3.45 |
| C: browser recognition/TTS + structured server interpretation | U[1–5] | U[1–5] | 2 | 4 | U[1–5] | 2 | 3 | 1.85–3.85 |
| **D: cloud-backed hybrid, deterministic guards, narrow adapters** | U[1–5] | U[1–5] | 5 | 4 | U[1–5] | 1 | 4 | **2.40–4.40** |

Formula: sum(weight × rating), with unknown criteria contributing their minimum/maximum. For D the known weighted subtotal is 1.90; the unknown 50% contributes 0.50–2.50. Intervals overlap substantially: **there is no measured winner on speech quality or latency**. A and D share cloud deployment strengths; D's modest maintenance preference reflects fewer unconditional model calls and a provider-independent domain boundary, not an assumed accuracy gain. Browser assistance is not rated fully keyless because its general interpretation still needs a provider/runtime.

Why recommend D provisionally: it meets CPU/no-key-screen constraints without weight setup, uses one account, preserves a testable financial boundary and can complete a vertical slice with one developer. B adds multiple unproven model/packaging/license tasks, C adds device/service dependencies, and Wispr-based A is blocked unless approved access already exists. Provider abstraction is three interfaces, not a reason to build many integrations.

**Change conditions:** fail held-out critical-entity/correction tests; provider access unavailable; P95 response unacceptable after bounded tuning; required data policy cannot be met; verified browser/local path demonstrably better; multiple application replicas/write contention justify PostgreSQL. Record changed evidence in an ADR. Do not select local inference solely to raise a keyless score.

## Latency budget and reproducible probe

End-of-speech to **first meaningful playable assistant response**; warm services, short 5–12 second utterances, a nearby server and healthy connection assumed. These are **optimistic stage budgets, not observations or provider SLAs**.

| Stage | Target allocation | Main uncertainty |
| --- | --- | --- |
| Trailing silence / end detection | 0.65 s | Noise and pauses versus truncation |
| Upload + API transport | 0.20 s | Payload encoding, uplink, RTT and TLS reuse |
| STT | 0.70 s | Vendor load, clip duration and language |
| Interpretation | 0.60 s | Prompt/output size, queue and cold/schema overhead |
| Deterministic validation / DB read | 0.03 s | Dataset size/lock contention; inference stays outside locks |
| TTS to first playable audio | 0.65 s | REST whole response versus streaming, pronunciation |
| Browser buffer / playback | 0.12 s | Codec/autoplay/device behavior |
| **Optimistic serial total** | **2.95 s** | Real path may exceed every allocation |

Planning envelope E: ~3–7+ seconds warm cloud response; cold/throttled/weak-network turns can be much slower. P95 <=6 seconds and median <=3 seconds are initial evaluation goals, not achieved or official rules. A safe deterministic amount/confirmation turn may avoid interpretation; it still needs genuine STT and validation. Consider HTTP TTS streaming or streaming STT only after tracing identifies the bottleneck.

Bandwidth arithmetic in the Phase 0 probe: mono 16 kHz 16-bit PCM is 32,000 bytes/second; 10 seconds is 320,000 bytes. At ideal 1 Mbit/s uplink the payload alone takes 2.56 seconds. A hypothetical 24 kbit/s compressed clip takes 0.24 seconds; codec/headers/RTT are extra. Therefore a 200 ms upload target cannot apply to uncompressed ten-second clips on a slow uplink. Keep browser compression where the provider accepts it.

The [probe](../scripts/phase0_probe.py) and [recorded output](benchmarks/phase0-probe.json) test exact paise arithmetic, fixed-date resolution, SQLite foreign keys, unique replay identity, compare-and-swap, rollback and database reopen on a temporary file. They do **not** prove the future application is transactional, concurrent-safe, persisted in Docker or fast. No model or browser inference was performed.

Measure next: consented fixed recordings and genuine live microphone tasks, cold and >=20 warm trials, actual returned model IDs, per-stage monotonic timings, median/P95, memory peak and errors. Never exclude failed/timeout turns from task-success reporting. A 4-turn entry plus confirmation and optional date/cost question is estimated 45–100+ seconds including speech/thinking; measure against equivalent manual entry instead of presenting that as a result.

## Recommendation, risks and gates

Primary: one CPU app/SQLite volume + Sarvam speech/structured interpretation/TTS. Local keyless fallback is optional after financial/voice acceptance, with one selected ASR and one Q4 model only. Browser TTS is a small conditional recovery path, not a guarantee of Tamil speech on every device.

| Risk | Mitigation / decision gate |
| --- | --- |
| Exact submission cutoff inconsistent | Verify registered dashboard immediately; plan to finish conservatively on 29 November where possible |
| No tested Sarvam account/credits | First Phase 1 gate: one real Tamil clip, schema request and spoken response before UI polish |
| Code-mixed names/numbers/negation wrong | Held-out recordings; evidence-bound patch, explicit summary, targeted questions; no fabricated success |
| Cloud latency above budget | Trace stages, shorten output/context, deterministic bypass, evaluate v4 TTS through same adapter, then streaming if necessary |
| Docker engine stopped | Start/check Docker Desktop in Phase 1 and run a real no-key CPU startup test |
| Low available RAM despite GPU | Prefer cloud path; reserve local experiment headroom and avoid co-resident large models |
| Mobile permissions/HTTPS/playback | Early trusted-HTTPS Android/Safari trial; manual recovery and truthful support labels |
| Deadline compression | Complete vertical slice before PDF/notifications/local profiles; reserve submission buffer |
| License/data-policy uncertainty | No competitor copying or gated/custom weight bundling; pin licenses/artifacts and review retention before adoption |
