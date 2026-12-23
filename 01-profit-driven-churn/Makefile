.PHONY: setup data train test lint format app clean

setup:
	uv sync --python 3.11

data:
	uv run churn-data

train:
	uv run churn-train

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
