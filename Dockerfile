FROM node:24-bookworm-slim AS ui
WORKDIR /build/web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY evaluation/benchmark-results.json evaluation/quality-results.json evaluation/unseen-results.json evaluation/quality-baseline.json evaluation/unseen-first.json /build/evaluation/
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/cache/huggingface \
    HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m --uid 10001 app && install -d -o app -g app /cache/huggingface
COPY requirements*.txt ./
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' \
    && pip install --no-cache-dir -r requirements-search.txt && pip check
# Refresh the installer and transitive packages pulled from the CPU wheel index.
RUN python -m pip install --no-cache-dir --upgrade pip==26.3.1 setuptools==84.2.1 filelock==4.6.2 \
    && python -m pip check
COPY repograph/ ./repograph/
COPY examples/ ./examples/
COPY evaluation/__init__.py evaluation/quality.py evaluation/unseen.py evaluation/verification.py ./evaluation/
COPY --from=ui /build/web/dist ./web/dist
USER app
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=6s --start-period=30s --retries=5 \
    CMD ["python","-c","from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/healthz', timeout=4)"]
CMD ["python","-m","uvicorn","repograph.api:app","--host","0.0.0.0","--port","8000"]
