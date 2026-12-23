from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def test_streamlit_app_runs_headless(monkeypatch, db_file, report_file, tmp_path):
    monkeypatch.setenv("RAG_DB_PATH", str(db_file))
    monkeypatch.setenv("RAG_REPORT_PATH", str(report_file))
    monkeypatch.setenv("RAG_PER_QUERY_PATH", str(tmp_path / "none.parquet"))
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception
    assert len(at.tabs) == 4

    at.text_input[0].set_value("What is the capital of Mongolia?").run()
    assert not at.exception
