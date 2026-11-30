# Local Docker deployment and storage

`docker compose up` starts an application container and a private local-inference container. The app can serve its main screen and storage health while model initialization is running or unavailable. No `.env` file is required.

For the separate model-free deployment with Render and PostgreSQL, see [Hosted setup](RENDER.md).

First build needs public package/image downloads. First model initialization anonymously downloads the fixed revisions in the model manifest, validates large-file SHA-256 checksums and caches verification markers. The cache survives container restarts. An initialization failure is explicit; correct network/storage access and restart the inference service to retry. Do not mount untrusted model caches.

`ledger-data` stores SQLite; `model-cache` stores weights and runtime caches. Do not remove data volumes during updates. Keep the database on persistent local storage, with one application process. Use SQLite's online backup API rather than copying a live database without its WAL state. Test restore procedures before using real business data.

The default model files use approximately 6.3 GB. Allow at least 20 GB of free CPU deployment storage, including images and temporary build/download files; the optional CUDA toolchain needs substantially more (40 GB or more of build headroom is advisable). Interrupted downloads are retried on worker restart and verified before activation. Container cache locations for Hugging Face, PyTorch and other runtime files are under `/models/cache` on the same persistent model volume.

For hosted access, place the app behind a trusted HTTPS reverse proxy and configure:

```dotenv
APP_MODE=hosted
PUBLIC_ORIGIN=https://ledger.your-domain.example
OWNER_ACCESS_TOKEN=
```

Set the token privately to a strong random value. The blank placeholder intentionally cannot sign in. Forward WebSockets and the original Host/Origin headers; keep the app/inference network private. The default app port is loopback-bound, suitable for a reverse proxy on the same host. A containerized proxy can reach `app:8000` on the Compose network. Never expose the inference port to the internet.

An HTTPS proxy and DNS/certificate setup are deployment prerequisites for phone access. A self-signed browser warning is not a substitute for a trusted certificate. Phone browsers need microphone permission and a user gesture to unlock playback. The application stops listening when backgrounded; reconnect and review the current card after interruption.

`LOCAL_PROXY_NETWORK` trusts the private bridge address range only for local-mode requests whose Host is localhost/loopback. Compose supplies it for Docker Desktop/Linux NAT; native local runs leave it empty. It is not a substitute for hosted authentication. Use hosted mode for network clients.

`KEEP_MODELS_LOADED=auto` uses available/cgroup memory to choose resident or sequential loading. Sequential mode preserves model quality while reducing concurrent memory, with additional loading latency. `true` forces residency and needs adequate RAM/VRAM; `false` releases models between stages. The worker serializes inference so simultaneous sessions cannot oversubscribe it. GPU acceleration is opt-in through `compose.gpu.yml`; its CUDA build is larger and requires host driver/container support.

Plan for one actively speaking worker per inference instance. Additional browser sessions can queue, increasing latency, rather than providing parallel model throughput. The minimum CPU capacity is 4 cores and 8 GB available to inference on a 16 GB host; 8 or more cores and 24–32 GB RAM provide more headroom. For CUDA, 8 GB VRAM is a practical sequential-loading starting point; retaining all models needs at least 12 GB free VRAM plus system memory. These are capacity requirements, not latency guarantees. Long utterances, model warm-up, other workloads and CPU memory bandwidth affect response time. A dedicated GPU is recommended when conversational responsiveness matters.

Local models need no internet once all required files are cached. Browser/server connectivity is still required. Optional managed providers need their own network/key and are selected explicitly. Credentials stay server-side and are not embedded in frontend assets or image build arguments.

Wispr Flow desktop dictation can enter text in the recovery field when installed. It is not required, and its desktop subscription does not configure an embedded API integration. The official Wispr Voice Interface API requires separate approved access; no Wispr network adapter is bundled. The STT/interpretation/TTS boundary can accommodate an authorized provider without changing ledger logic.
