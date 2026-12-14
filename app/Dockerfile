# Streamlit app: reads the full artifacts folder (mounted or copied) and calls the API.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /bin/uv
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/* && useradd --uid 10001 --create-home app
WORKDIR /app
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
RUN uv venv /app/.venv && uv pip install --python /app/.venv "streamlit>=1.68" "httpx>=0.28" "plotly>=7.2" "pandas>=3.1" "pyarrow>=26"
COPY --chown=app app/streamlit_app.py ./
COPY --chown=app artifacts ./artifacts
ENV PATH=/app/.venv/bin:$PATH SHOPML_ARTIFACTS=/app/artifacts PORT=8501
USER app
EXPOSE 8501
CMD ["sh", "-c", "streamlit run streamlit_app.py --server.port ${PORT} --server.address 0.0.0.0 --server.headless true --browser.gatherUsageStats false"]
