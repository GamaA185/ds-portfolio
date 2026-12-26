FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
COPY src ./src

RUN uv sync --python 3.11 --frozen --no-dev

CMD ["uv", "run", "python", "-m", "project_pkg.pipeline"]
