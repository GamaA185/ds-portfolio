.PHONY: setup ingest run benchmark test lint format app clean

setup:
	uv sync --python 3.11

ingest:
	uv run lakehouse-ingest

run:
	uv run lakehouse-run

benchmark:
	uv run python -m local_lakehouse.benchmark

test:
	uv run pytest -v

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

app:
	uv run streamlit run app/streamlit_app.py

clean:
	rm -rf .pytest_cache .ruff_cache dist build
