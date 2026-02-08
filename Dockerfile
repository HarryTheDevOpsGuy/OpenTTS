# OpenTTS – Alpine-based Docker image
# Build: docker build -t opentts .
# Run:   docker run -p 8000:8000 opentts

FROM python:3.12-alpine

LABEL org.opencontainers.image.title="OpenTTS" \
      org.opencontainers.image.description="FastAPI backend for Microsoft Edge TTS"

# Build deps for uvicorn[standard] (uvloop/httptools) and binary wheels
RUN apk add --no-cache \
    build-base \
    libffi-dev \
    && rm -rf /var/cache/apk/*

WORKDIR /app

# Copy project and install (order for layer caching: deps change less often)
COPY pyproject.toml main.py ./
COPY app/ ./app/
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

# Remove build deps to shrink image
RUN apk del build-base libffi-dev 2>/dev/null || true

# Non-root user for security
RUN adduser -D -u 1000 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

ENV PORT=8000 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Run uvicorn (no reload in production); PORT is configurable via env
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

# Liveness probe for orchestration (Kubernetes, Docker, load balancers)
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request, os; p = os.environ.get('PORT', '8000'); urllib.request.urlopen(f'http://127.0.0.1:{p}/api/v1/health')" || exit 1
