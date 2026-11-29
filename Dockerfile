ARG INFERENCE_BASE=python:3.11-slim-bookworm
FROM node:24-bookworm-slim AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim-bookworm AS app
WORKDIR /app
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && useradd --uid 1000 --create-home ledger \
    && mkdir /data && chown ledger:ledger /data
COPY backend/ /app/backend/
COPY THIRD_PARTY.md /app/THIRD_PARTY.md
COPY third_party/ /app/third_party/
COPY --from=frontend /web/dist/ /app/backend/static/
USER ledger
ENV DATABASE_PATH=/data/voiceledger.sqlite3
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--ws-max-size", "65536"]

FROM ${INFERENCE_BASE} AS inference
USER root
ARG CMAKE_ARGS=-DGGML_NATIVE=OFF
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
ARG LLAMA_BINARY=1
ENV CMAKE_ARGS=${CMAKE_ARGS}
ENV CMAKE_BUILD_PARALLEL_LEVEL=2
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake libopenblas-dev \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements-inference.txt /tmp/
RUN python -m pip install --no-cache-dir torch==2.6.0 --index-url ${TORCH_INDEX_URL} \
    && if [ "$LLAMA_BINARY" = 1 ]; then python -m pip install --no-cache-dir --prefer-binary --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu -r /tmp/requirements-inference.txt; else python -m pip install --no-cache-dir --no-binary llama-cpp-python -r /tmp/requirements-inference.txt; fi
COPY backend/requirements.txt /tmp/
RUN python -m pip install --no-cache-dir -r /tmp/requirements.txt \
    && (id -u ledger >/dev/null 2>&1 || useradd --uid 1000 --create-home ledger) \
    && mkdir -p /models && chown ledger:ledger /models
COPY backend/ /app/backend/
COPY THIRD_PARTY.md /app/THIRD_PARTY.md
COPY third_party/ /app/third_party/
USER ledger
ENV MODEL_CACHE=/models
ENV HF_HOME=/models/cache/huggingface TORCH_HOME=/models/cache/torch XDG_CACHE_HOME=/models/cache
EXPOSE 8001
CMD ["python", "-m", "uvicorn", "backend.app.inference:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]
