param(
    [Parameter(Position = 0)]
    [ValidateSet("setup", "data", "train", "test", "lint", "format", "app", "all")]
    [string]$Task = "test"
)

$ErrorActionPreference = "Stop"

switch ($Task) {
    "setup" {
        uv sync --python 3.11
    }
    "data" {
        uv run python -m project_pkg.pipeline
    }
    "train" {
        uv run python -m project_pkg.pipeline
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
        Write-Host "Configure o comando da interface (ex.: uv run streamlit run app/streamlit_app.py)"
    }
    "all" {
        uv sync --python 3.11
        uv run ruff check .
        uv run ruff format --check .
        uv run pytest -v
    }
}
