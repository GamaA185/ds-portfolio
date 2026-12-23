.PHONY: setup data train test lint format app clean

setup:
	uv sync --python 3.11

data:
	uv run python -m project_pkg.pipeline

train:
	uv run python -m project_pkg.pipeline

test:
	uv run pytest -v

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

app:
	@echo "Adicione aqui o comando da interface (ex.: uv run streamlit run app/streamlit_app.py)"

clean:
	rm -rf .pytest_cache .ruff_cache dist build
