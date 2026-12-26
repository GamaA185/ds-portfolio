"""Headless CI-hermetic Streamlit AppTest verifying all 4 tabs render with zero warnings."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from macro_nowcast.config import SQL_DIR
from macro_nowcast.data import build_duckdb_mart

APP_PATH = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def _populate_synthetic_macro_root(root_dir: Path) -> None:
    processed_dir = root_dir / "data" / "processed"
    artifacts_dir = root_dir / "artifacts"
    processed_dir.mkdir(parents=True, exist_ok=True)
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    n_months = 48
    dates = pd.date_range("2021-01-01", periods=n_months, freq="MS")
    rng = np.random.default_rng(7)
    t = np.arange(n_months)
    ipca = 0.45 + 0.15 * np.sin(2 * np.pi * t / 12.0) + rng.normal(0, 0.05, n_months)
    selic = 0.85 + rng.normal(0, 0.02, n_months)
    fx = 5.0 + np.cumsum(rng.normal(0, 0.03, n_months))
    igpm = 0.50 + rng.normal(0, 0.10, n_months)
    ibc = 140.0 + 0.2 * t + rng.normal(0, 0.4, n_months)

    rows = []
    for code, name, vals in [
        ("433", "ipca", ipca),
        ("4390", "selic", selic),
        ("3698", "fx_usd", fx),
        ("189", "igpm", igpm),
        ("24363", "ibc_br", ibc),
    ]:
        for dt, val in zip(dates, vals, strict=True):
            rows.append(
                {
                    "series_code": code,
                    "series_name": name,
                    "ref_date": dt.date(),
                    "value": float(val),
                }
            )
    raw_df = pd.DataFrame(rows)
    build_duckdb_mart(
        raw_df=raw_df,
        duckdb_path=processed_dir / "macro.duckdb",
        parquet_path=processed_dir / "macro_features.parquet",
        sql_dir=SQL_DIR,
    )

    bt_dates = dates[-12:]
    bt_ipca = ipca[-12:]
    bt_data: dict[str, object] = {
        "ref_date": bt_dates,
        "target_ipca": bt_ipca,
    }
    model_keys = ["persistence_lag1", "seasonal_lag12", "ridge", "lightgbm"]
    for idx, m in enumerate(model_keys):
        pred = bt_ipca - 0.02 * (idx + 1)
        err = bt_ipca - pred
        bt_data[f"pred_{m}"] = pred
        bt_data[f"err_{m}"] = err
        bt_data[f"lower80_{m}"] = pred - 0.30
        bt_data[f"upper80_{m}"] = pred + 0.30
        bt_data[f"lower90_{m}"] = pred - 0.45
        bt_data[f"upper90_{m}"] = pred + 0.45
    pd.DataFrame(bt_data).to_parquet(artifacts_dir / "backtest.parquet", index=False)

    metrics = {
        "generated_at_utc": "2025-01-01T00:00:00+00:00",
        "history_date_range": {"start": "2022-01-01", "end": "2024-12-01", "n_months": 36},
        "eval_window": {"start": "2024-01-01", "end": "2024-12-01", "n_months": 12},
        "champion_model": "ridge",
        "champion_display_name": "RidgeCV (StandardScaler + L2)",
        "models": {
            m: {
                "mae": 0.20 + 0.02 * i,
                "rmse": 0.25 + 0.02 * i,
                "directional_accuracy": 0.75,
                "coverage_80": 0.83,
                "coverage_90": 0.92,
                "avg_width_80": 0.60,
                "avg_width_90": 0.90,
            }
            for i, m in enumerate(model_keys)
        },
    }
    (artifacts_dir / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")

    forecast = {
        "forecast_target_date": "2025-01-01",
        "last_observed_date": "2024-12-01",
        "last_observed_ipca_pct": float(bt_ipca[-1]),
        "champion_model": "ridge",
        "champion_display_name": "RidgeCV (StandardScaler + L2)",
        "point_forecast_pct": 0.48,
        "delta_vs_last_month_pp": 0.03,
        "conformal_80": {"lower_pct": 0.18, "upper_pct": 0.78, "half_width_pp": 0.30},
        "conformal_90": {"lower_pct": 0.03, "upper_pct": 0.93, "half_width_pp": 0.45},
        "calibration_residuals_count": 12,
        "top_drivers": [
            {"feature": "ipca_lag_1", "importance": 0.15},
            {"feature": "selic_lag_1", "importance": -0.08},
        ],
    }
    (artifacts_dir / "latest_forecast.json").write_text(json.dumps(forecast), encoding="utf-8")


def test_streamlit_app_renders_without_exceptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _populate_synthetic_macro_root(tmp_path)
    monkeypatch.setenv("MACRO_NOWCAST_ROOT", str(tmp_path))

    at = AppTest.from_file(str(APP_PATH), default_timeout=30)
    at.run()
    assert not at.exception
    assert not at.warning
    assert len(at.title) >= 1
    assert "Nowcasting do IPCA" in at.title[0].value
    assert len(at.tabs) == 4
