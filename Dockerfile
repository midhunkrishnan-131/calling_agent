# Multi-stage production-oriented Dockerfile for Diya AI 2.0 (FastAPI + static dashboard)
FROM python:3.12-slim AS builder

WORKDIR /build
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY backend/requirements.txt /build/requirements.txt
RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --no-cache-dir --upgrade pip && \
    /opt/venv/bin/pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
    /opt/venv/bin/python -c "import torch; open('/tmp/torch-cpu.txt', 'w').write(f'torch=={torch.__version__}\n')" && \
    /opt/venv/bin/pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -c /tmp/torch-cpu.txt -r /build/requirements.txt && \
    /opt/venv/bin/pip check && \
    /opt/venv/bin/python -c "import torch, sentence_transformers; assert not torch.cuda.is_available(), 'CUDA should not be available'; print('Verified CPU torch:', torch.__version__)"

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    APP_ENV=development \
    STORAGE_BACKEND=sqlite \
    SQLITE_DB_PATH=/app/backend/data/diya_local.db \
    AI_PROVIDER=mock

# Create non-root application user
RUN groupadd --gid 10001 diya && \
    useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash diya

WORKDIR /app/backend

COPY --from=builder /opt/venv /opt/venv
COPY --chown=diya:diya backend /app/backend
COPY --chown=diya:diya frontend /app/frontend

RUN mkdir -p /app/backend/data /app/backend/data/backups && \
    chown -R diya:diya /app/backend/data

USER diya

EXPOSE 8012

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8012/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8012"]
