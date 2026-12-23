param(
    [Parameter(Position = 0)]
    [ValidateSet("setup", "sim", "test", "lint", "format", "app", "all")]
    [string]$Task = "test"
)

$ErrorActionPreference = "Stop"

switch ($Task) {
    "setup" { uv sync --python 3.11 }
    "sim" { uv run ab-sim }
    "test" { uv run pytest -v }
    "lint" {
        uv run ruff check .
        uv run ruff format --check .
    }
    "format" {
        uv run ruff check --fix .
        uv run ruff format .
    }
    "app" { uv run streamlit run app/streamlit_app.py }
    "all" {
        uv sync --python 3.11
        uv run ab-sim
        uv run ruff check .
        uv run ruff format --check .
        uv run pytest -v
    }
}
