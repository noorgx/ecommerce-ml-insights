# Scoring API: core dependencies only (no torch, Prophet or BERTopic) plus the trained artifacts.
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev

FROM python:3.12-slim
RUN apt-get update && apt-get upgrade -y --no-install-recommends && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home app
WORKDIR /app
COPY --from=build --chown=app /app /app
COPY --chown=app artifacts/churn/model.joblib artifacts/churn/
COPY --chown=app artifacts/nlp/sentiment_tfidf.joblib artifacts/nlp/
COPY --chown=app artifacts/forecast/forecast.parquet artifacts/forecast/summary.json artifacts/forecast/
# Metrics from all uvicorn workers are merged through this directory (prometheus_client multiprocess mode).
ENV PATH=/app/.venv/bin:$PATH SHOPML_ARTIFACTS=/app/artifacts PORT=8000 PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://localhost:{os.environ[\"PORT\"]}/health')"
CMD ["sh", "-c", "rm -rf ${PROMETHEUS_MULTIPROC_DIR} && mkdir -p ${PROMETHEUS_MULTIPROC_DIR} && exec uvicorn shopml.api.main:app --host 0.0.0.0 --port ${PORT} --workers 2 --no-access-log"]
