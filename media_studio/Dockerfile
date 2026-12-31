# Consent-ledger API image only. Neural media inference is intentionally disabled.
FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 passwd \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY media_studio /app/media_studio

# The consent vault currently uses torch tensors for its local embedding contract.
# Install CPU-only PyTorch; this image is not a CUDA or media-generation runtime.
RUN python -m pip install --upgrade pip \
    && python -m pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.2,<3" \
    && python -m pip install \
       "fastapi>=0.115.0,<1" \
       "uvicorn>=0.30.0,<1" \
       "pydantic>=2.8,<3" \
       "PyJWT[crypto]>=2.9,<3" \
    && useradd --system --uid 10001 --create-home --shell /bin/false dreamco \
    && mkdir -p /app/data \
    && chown -R 10001:10001 /app/data

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=3).read()"]

CMD ["python", "-m", "uvicorn", "media_studio.server.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
