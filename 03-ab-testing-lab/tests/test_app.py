from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def test_app_runs_without_exception():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    assert len(at.tabs) == 4


def test_app_srm_alert_and_inputs():
    at = AppTest.from_file(APP, default_timeout=120).run()
    # força um desbalanceamento severo: A=10000, B=12000
    at.number_input[2].set_value(12_000).run()
    assert not at.exception
    assert any("SRM" in e.value for e in at.error)
