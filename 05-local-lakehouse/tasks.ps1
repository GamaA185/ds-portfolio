param(
    [Parameter(Position = 0)]
    [ValidateSet("setup", "ingest", "run", "benchmark", "test", "lint", "format", "app", "all")]
    [string]$Task = "test"
)

$ErrorActionPreference = "Stop"

switch ($Task) {
    "setup" {
        uv sync --python 3.11
    }
    "ingest" {
        uv run lakehouse-ingest
    }
    "run" {
        uv run lakehouse-run
    }
    "benchmark" {
        uv run python -m local_lakehouse.benchmark
    }
    "test" {
        uv run pytest -v
    }
    "lint" {
        uv run ruff check .
        uv run ruff format --check .
    }
    "format" {
        uv run ruff check --fix .
        uv run ruff format .
    }
    "app" {
        uv run streamlit run app/streamlit_app.py
    }
    "all" {
        uv sync --python 3.11
        uv run lakehouse-ingest
        uv run lakehouse-run
        uv run ruff check .
        uv run ruff format --check .
        uv run pytest -v
    }
}
