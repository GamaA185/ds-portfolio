FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY sql ./sql
COPY app ./app

RUN uv sync --python 3.11 --frozen --no-dev

# Constrói corpus + índice + eval em build-time (requer rede); depois serve a API.
RUN uv run rag-ingest && uv run rag-eval

EXPOSE 8000
CMD ["uv", "run", "uvicorn", "rag_eval_engine.api:app", "--host", "0.0.0.0", "--port", "8000"]
