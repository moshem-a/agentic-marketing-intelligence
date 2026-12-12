# syntax=docker/dockerfile:1.7
# Non-root multi-stage Python 3.13 Cloud Run Dockerfile for marketing-intel-api

FROM python:3.13-slim-bookworm AS builder

WORKDIR /app
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

COPY requirements.txt pyproject.toml ./
RUN python -m venv /app/.venv \
    && /app/.venv/bin/pip install --index-url https://pypi.org/simple -r requirements.txt

COPY backend ./backend
COPY synthetic_data ./synthetic_data
COPY bigquery ./bigquery
COPY evaluation ./evaluation

# Defense-in-depth: strip any sensitive or ground_truth artifact files
RUN find /app/backend /app/synthetic_data /app/bigquery /app/evaluation \
    \( -type f \( \
        -iname '*ground_truth*.json' \
        -o -iname '.env' \
        -o -iname '.env.*' \
        -o -iname '*.pem' \
        -o -iname '*.key' \
        -o -iname '*-key.json' \
        -o -iname '*credentials*.json' \
    \) -o -type d -name '__pycache__' \) \
    -exec rm -rf {} +

FROM python:3.13-slim-bookworm AS runtime

RUN groupadd --gid 10001 --system appgroup \
    && useradd --uid 10001 --gid 10001 --system --home-dir /app --shell /sbin/nologin appuser

WORKDIR /app

COPY --from=builder --chown=10001:10001 /app/.venv /app/.venv
COPY --from=builder --chown=10001:10001 /app/backend /app/backend
COPY --from=builder --chown=10001:10001 /app/synthetic_data /app/synthetic_data
COPY --from=builder --chown=10001:10001 /app/bigquery /app/bigquery
COPY --from=builder --chown=10001:10001 /app/evaluation /app/evaluation

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH="/app" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080 \
    GOOGLE_GENAI_USE_VERTEXAI=true \
    VERTEX_LOCATION=global \
    VERTEX_MODEL_ID=gemini-4-hydrogen

USER 10001:10001
EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn backend.api.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*'"]
