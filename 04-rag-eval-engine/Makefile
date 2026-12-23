.PHONY: setup ingest eval test lint format api app all

setup:
	uv sync --python 3.11

ingest:
	uv run rag-ingest

eval:
	uv run rag-eval

test:
	uv run pytest -v

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

api:
	uv run uvicorn rag_eval_engine.api:app --reload

app:
	uv run streamlit run app/streamlit_app.py

all: setup lint test
