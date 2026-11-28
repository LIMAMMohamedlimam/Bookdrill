# BookDrill API: FastAPI + SQLite. Data lives in /data (mount a volume).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    BOOKDRILL_CONFIG=/app/config.yaml \
    BOOKDRILL_DATA_DIR=/data

RUN pip install --no-cache-dir uv==0.11.32

WORKDIR /app
COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY bookdrill ./bookdrill
COPY prompts ./prompts
COPY config.example.yaml ./
RUN uv sync --frozen --no-dev

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/healthz')"
CMD ["/app/.venv/bin/bookdrill", "serve", "--host", "0.0.0.0", "--port", "8000"]
