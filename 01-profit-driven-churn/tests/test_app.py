"""Teste automatizado da interface Streamlit usando AppTest (sem abrir porta)."""

from __future__ import annotations

import pytest
from streamlit.testing.v1 import AppTest

from profit_churn.config import PathsConfig


def test_streamlit_app_renders_without_exception() -> None:
    paths = PathsConfig()
    app_file = paths.root_dir / "app" / "streamlit_app.py"
    if not (paths.artifacts_dir / "metrics.json").exists():
        pytest.skip("Artefatos ainda não gerados (execute uv run churn-train).")

    at = AppTest.from_file(str(app_file))
    at.run(timeout=30)
    assert not at.exception
    assert len(at.title) == 1
