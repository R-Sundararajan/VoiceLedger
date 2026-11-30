# VoiceLedger

A voice-first job-to-payment assistant for independent Indian service professionals: electricians, plumbers, carpenters, mechanics and repair technicians.

Describe completed work, clarify payment, correct details naturally and confirm one coherent record. Jobs, material expenses, invoices, receipts and customer dues stay connected so a later payment settles the original invoice.

VoiceLedger replaces scattered notebooks, memory and payment messages with a conversational job card. Unknown values stay unknown. A reported UPI receipt records what the worker says; it does not transfer money or independently verify a bank payment.

## What you can do

- Start a microphone session, describe completed work in Tamil/English, and answer concise spoken questions.
- Correct a customer, service, bill, material cost, receipt, method or collection date before saving.
- Review and explicitly confirm the latest card. Only then are financial records committed.
- Ask who owes money and record a later payment against an existing invoice.
- View saved jobs, outstanding dues and collection dates. Full settlement resolves the in-app reminder.
- Use structured entry for jobs and invoice-specific receipts when AI or a microphone is unavailable. Review and confirm before saving.

Amounts use exact integer paise. The card separates billed revenue, receipts, incurred material cost, paid material cost, outstanding balance, job margin and net cash. Net cash remains unknown when material payment status is unknown. Ambiguous amounts, dates or invoice selections require clarification.

### Dictate with Wispr Flow

With Wispr Flow set up on your device, choose **Use Wispr Flow** on the Record screen or after selecting **Record payment** for an invoice. Use your configured Flow shortcut in the focused field (Windows default **Ctrl + Win**). For example, say “I repaired a fan for Meena. The bill was five hundred rupees. She paid two hundred in cash.” Release the shortcut, check the inserted words, then select **Send message**. Review the resulting card before confirming. Flow handles the recording and VoiceLedger receives the submitted text. You can also dictate into the individual fields under **Type instead**. [Wispr Flow dictation guide](https://docs.wisprflow.ai/articles/6409258247-starting-your-first-dictation)

## Run with Docker

Install Docker Engine/Desktop with Compose, then run:

```sh
git clone https://github.com/R-Sundararajan/VoiceLedger.git
cd VoiceLedger
docker compose up
```

Open [localhost:8000](http://localhost:8000). No `.env`, API key, external AI account, GPU or manually downloaded model is required.

The main screen loads while public model weights download and verify in the background. Open the connection indicator for initialization status. The initial weights total approximately **6.3 GB**, in addition to container images/build storage. First image construction and initialization need internet and can take several minutes. Wait for local AI readiness before starting voice input; first inference also warms the runtimes.

Two persistent volumes keep business records (`ledger-data`) and model/cache files (`model-cache`). Container recreation preserves them. Avoid deleting volumes when updating. A new model revision is downloaded and checksum-verified automatically.

## Requirements

| Layer | Requirements |
| --- | --- |
| End-user device | Modern browser, microphone, speaker and network connection to the server. No client-side AI models. Android Chrome, iPhone Safari, desktop Chrome/Edge are target browsers; verify microphone/playback on your actual device. |
| CPU server | Capacity baseline: 4 CPU cores, 16 GB host RAM with at least 8 GB available to inference, and 20 GB free storage including images/caches. One inference turn runs at a time. CPU responses can be slow. |
| Recommended server | 8+ CPU cores and 24–32 GB RAM; GPU acceleration improves model response speed. Available memory, utterance length and model residency materially affect performance. |
| Optional GPU | Compatible NVIDIA CUDA/container support, with sufficient VRAM for the selected models/context. Sequential loading can use less VRAM; keeping all models resident needs more. No particular GPU model is required. |

Automatic residency retains models on servers with sufficient memory and releases them between stages on constrained servers. Set `KEEP_MODELS_LOADED=true` only with adequate headroom. Responsiveness is hardware-dependent; this application does not promise real-time CPU inference or a fixed latency.

For optional CUDA acceleration:

```sh
docker compose -f compose.yml -f compose.gpu.yml up --build
```

This builds a larger CUDA-enabled inference image. Driver/container compatibility must be checked on the deployment host.

## Hosted demo

The app-only image serves the same interface on Render with PostgreSQL for the ledger. Visitors can immediately create, review, confirm and settle records through structured forms. Saved records are shared across the public demo. Use fictional information. Voice services display **API key not set** until the operator enables Sarvam. [Render and Neon setup](docs/RENDER.md)

## Configuration and network access

Every supported variable is documented with safe defaults in [`.env.example`](.env.example). Copy it to `.env` only when changing configuration. Keep it private.

The default selects local STT, interpretation and TTS. To explicitly select a managed enhancement, set the relevant `STT_PROVIDER`, `NLU_PROVIDER` or `TTS_PROVIDER` to `sarvam` and configure `SARVAM_API_KEY` privately. Missing optional keys affect only explicitly selected cloud capabilities. There is no automatic provider switching. If using cloud for every stage, `AUTO_INITIALIZE_MODELS=false` skips local initialization. Sarvam model/voice identifiers and subscription terms must match your account.

The default published port binds to loopback for local use. Public demonstration access requires a trusted HTTPS reverse proxy, `APP_MODE=hosted` and a matching HTTPS origin. Use a dedicated demo database with fictional records. Keep the inference service private. [Deployment guide](docs/DEPLOYMENT.md)

Microphone access requires localhost or trusted HTTPS; a phone opening a laptop's plain HTTP LAN address is insufficient. Initial permission and browser audio-playback rules apply. Backgrounding the app pauses the microphone. Cloud providers require internet; a locally cached pipeline still requires a connection between browser and server.

## Architecture and models

React/TypeScript/Vite renders the mobile interface; FastAPI serves it and the API. A private inference worker provides:

- Faster-Whisper large-v3-turbo multilingual recognition with Silero speech filtering.
- Qwen3 4B Instruct 2507 for contextual, strictly validated JSON interpretation, plus conservative deterministic short-answer handling.
- Svara TTS with SNAC decoding for actual local speech, streamed as 24 kHz PCM to browser playback.

SQLAlchemy and Alembic provide transactional storage in local SQLite or hosted PostgreSQL. A deterministic reducer owns drafts, amounts and invoice resolution. Version-bound confirmation, scoped authorization, atomic commits and idempotency protect financial writes. Models never execute SQL or authoritatively calculate balances. See [architecture](docs/ARCHITECTURE.md), [API](docs/API.md) and [data contracts](docs/CONTRACTS.md).

## Operating limits

Speech recognition and interpretation can make mistakes, especially with noise, code mixing and proper names. Review the visible/spoken summary before confirmation. Use manual utterance completion or text recovery when needed. Half-duplex sessions pause listening while the assistant speaks; prominent stop/cancel controls remain available.

Saved financial records are not silently overwritten by a later correction. Post-save amendments/refunds, bank verification, UPI fund transfers, external notifications, PDF invoices, inventory and tax accounting are outside the current interface. In-app reminders track collection dates and settlement; they do not send messages. Unconfirmed cards belong to the current browser session.

Raw microphone recordings are not retained. Financial facts persist in the database; normal logs exclude transcripts. Use consenting speakers and fictional customer details for demonstrations.

## Development

Use Python 3.11 and Node 24. Install `backend/requirements-dev.txt`, then run `python -m pytest tests -q`. In `frontend/`, run `npm ci`, `npm test` and `npm run build`. Run the API with `python -m uvicorn backend.app.main:app`; the native inference entry point is `backend.app.inference:app` and additionally requires `backend/requirements-inference.txt` plus a compatible PyTorch installation. Docker is the reproducible default.

Set `VOICELEDGER_TEST_DATABASE_URL` to a dedicated disposable PostgreSQL database to run the storage-backed tests on both engines. The suite creates and removes schemas for its cases. Use separate credentials from any deployed ledger.

Third-party models and runtimes retain their licenses and attribution requirements. **Built with Llama.** See [acknowledgements](THIRD_PARTY.md), the [pinned model manifest](backend/app/providers/model_files.json) and [contribution guidance](CONTRIBUTING.md).

## What to say

Select your **voice input language**, tap the microphone and wait for **Listening**. Describe the customer, work, bill and money received. Pause to finish or tap the microphone again. **More voice commands** shows examples in the selected language.

- Start a job with “I repaired Meena’s fan. The bill was 500 rupees. She paid 200 in cash.”
- Correct the current job with “The bill is 600.”
- On a specific invoice, choose **Record payment** and say “I received 300 in cash.”
- Say “Repeat that” to review a draft, “Confirm and save” after checking the summary, or “Cancel it” to discard the draft.

Voice input choices include English, Hindi, Tamil, Telugu, Bengali, Marathi, Gujarati, Kannada, Malayalam, Punjabi and Urdu. Questions and spoken summaries are in Tamil for Tamil input and English for the other choices. Recognition of accents, names and amounts varies. Check the transcript and use **Edit details** when necessary. The ledger can still take voice input while speech playback is unavailable if recognition and interpretation are ready.
