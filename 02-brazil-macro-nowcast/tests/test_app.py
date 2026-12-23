"""Headless Streamlit AppTest verifying app/streamlit_app.py renders with zero exceptions."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def test_streamlit_app_renders_without_exceptions() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception
    assert len(at.title) >= 1
    assert "Nowcasting do IPCA" in at.title[0].value
