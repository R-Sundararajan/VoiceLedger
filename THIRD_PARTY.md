# Third-party acknowledgements

VoiceLedger downloads model files into private persistent storage; weights are not stored in Git. The exact public revisions, files and SHA-256 checksums are in [the model manifest](backend/app/providers/model_files.json). Downloads are anonymous and do not use Hugging Face authentication tokens.

| Component | Source and applicable terms |
| --- | --- |
| Whisper / converted large-v3-turbo | [OpenAI Whisper](https://github.com/openai/whisper), [converted model](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo), MIT |
| Faster-Whisper / CTranslate2 | [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper), [CTranslate2](https://github.com/OpenNMT/CTranslate2), MIT |
| Qwen3 4B Instruct 2507 / Q4 artifact | [Qwen model](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), [Unsloth quantization](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF), Apache-2.0 |
| Svara TTS / Q4 artifact | [Kenpath Svara](https://huggingface.co/kenpath/svara-tts-v1), [quantized artifact](https://huggingface.co/mradermacher/svara-tts-v1-GGUF), publisher labels Apache-2.0 |
| Svara ancestry | [Canopy Labs research model](https://huggingface.co/canopylabs/3b-hi-ft-research_release), Orpheus and Meta Llama 3.2. **Built with Llama.** Review [Llama 3.2 Community License](https://www.llama.com/llama3_2/license/) and [acceptable use policy](https://www.llama.com/llama3_2/use-policy/) alongside derivative terms. A derivative's Apache label does not replace upstream obligations. |
| Svara voice framing / codec mapping | Adapted to llama.cpp using the [publisher's inference example](https://huggingface.co/spaces/kenpath/svara-tts/blob/main/app.py); speaker labels, special token layout and SNAC code hierarchy follow that model contract |
| SNAC audio codec | [SNAC](https://github.com/hubertsiuzdak/snac), [24 kHz weights](https://huggingface.co/hubertsiuzdak/snac_24khz), MIT |
| Silero VAD | [Silero VAD](https://github.com/snakers4/silero-vad), MIT; used by Faster-Whisper for speech filtering |
| llama.cpp / llama-cpp-python | [llama.cpp](https://github.com/ggml-org/llama.cpp), [Python binding](https://github.com/abetlen/llama-cpp-python), MIT |
| PyTorch / NumPy | [PyTorch](https://github.com/pytorch/pytorch), BSD-style; [NumPy](https://github.com/numpy/numpy), BSD-3-Clause |
| React / Vite / TypeScript / Lucide | [React](https://github.com/facebook/react), [Vite](https://github.com/vitejs/vite), [TypeScript](https://github.com/microsoft/TypeScript), [Lucide](https://github.com/lucide-icons/lucide); MIT / MIT / Apache-2.0 / ISC |
| FastAPI / Pydantic / SQLAlchemy / Alembic | Respective upstream projects under MIT licenses; SQLite is public domain |
| PostgreSQL driver | [Psycopg 3](https://www.psycopg.org/psycopg3/), LGPL-3.0. Used by the hosted application. |
| Optional Sarvam service | [Sarvam documentation](https://docs.sarvam.ai/), proprietary service terms and usage billing apply only when explicitly selected |
| Tamil number spellout | [Unicode CLDR Tamil rules](https://github.com/unicode-org/cldr/blob/main/common/rbnf/ta.xml), Unicode License v3; cardinal forms adapted for speech preprocessing |

The inherited [Llama 3.2 agreement](third_party/llama3.2/LICENSE) and [notice](third_party/llama3.2/NOTICE) are included. Dependency distributions retain their own notices. Review exact upstream terms before redistributing model files or a derived distribution. Do not impersonate a person or use a recorded voice without permission. VoiceLedger uses model-provided speaker identities rather than cloning a user's voice.
