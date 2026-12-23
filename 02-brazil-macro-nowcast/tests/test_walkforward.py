"""Tests verifying expanding-window walk-forward backtest and conformal intervals."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from macro_nowcast.config import FEATURE_COLS, SQL_DIR
from macro_nowcast.data import build_duckdb_mart
from macro_nowcast.modeling import fit_champion_and_forecast, run_walk_forward_backtest


def _build_synthetic_feature_mart(tmp_path: Path, n_months: int = 120) -> pd.DataFrame:
    dates = pd.date_range("2015-01-01", periods=n_months, freq="MS")
    rng = np.random.default_rng(123)
    t = np.arange(n_months)
    ipca = 0.45 + 0.20 * np.sin(2 * np.pi * t / 12.0) + rng.normal(0, 0.12, n_months)
    selic = 0.8 + 0.1 * np.cos(2 * np.pi * t / 36.0) + rng.normal(0, 0.03, n_months)
    fx = 4.5 + np.cumsum(rng.normal(0, 0.04, n_months))
    igpm = 0.5 + 0.4 * ipca + rng.normal(0, 0.15, n_months)
    ibc = 135.0 + 0.1 * t + rng.normal(0, 0.6, n_months)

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
    pq_path = tmp_path / "mart.parquet"
    build_duckdb_mart(
        raw_df, duckdb_path=tmp_path / "mart.duckdb", parquet_path=pq_path, sql_dir=SQL_DIR
    )
    return pd.read_parquet(pq_path)


def test_walk_forward_no_leakage_and_valid_conformal_intervals(tmp_path: Path) -> None:
    mart = _build_synthetic_feature_mart(tmp_path, n_months=120)
    res = run_walk_forward_backtest(
        df=mart,
        feature_cols=FEATURE_COLS,
        horizon=24,
        burnin=12,
        min_train_size=48,
    )

    bt = res.backtest_df
    assert len(bt) == 24

    # Strictly causal expanding window: train_end_date < ref_date and train_size increases by 1
    assert (pd.to_datetime(bt["train_end_date"]) < pd.to_datetime(bt["ref_date"])).all()
    assert (bt["train_size"].diff().dropna() == 1).all()

    expected_models = {"persistence_lag1", "seasonal_lag12", "ridge", "lightgbm"}
    assert set(res.metrics.keys()) == expected_models
    assert res.champion_model in expected_models

    for m, stats in res.metrics.items():
        assert stats["mae"] >= 0.0
        assert stats["rmse"] >= stats["mae"]
        assert 0.0 <= stats["directional_accuracy"] <= 1.0
        assert 0.0 <= stats["coverage_80"] <= 1.0
        assert 0.0 <= stats["coverage_90"] <= 1.0
        assert (bt[f"lower90_{m}"] <= bt[f"lower80_{m}"] + 1e-12).all()
        assert (bt[f"lower80_{m}"] <= bt[f"pred_{m}"] + 1e-12).all()
        assert (bt[f"pred_{m}"] <= bt[f"upper80_{m}"] + 1e-12).all()
        assert (bt[f"upper80_{m}"] <= bt[f"upper90_{m}"] + 1e-12).all()

    _, forecast = fit_champion_and_forecast(
        df=mart,
        champion_model=res.champion_model,
        abs_residuals=res.residuals_by_model[res.champion_model],
        feature_cols=FEATURE_COLS,
    )
    c80 = forecast["conformal_80"]
    c90 = forecast["conformal_90"]
    pt = float(forecast["point_forecast_pct"])
    assert c90["lower_pct"] <= c80["lower_pct"] <= pt <= c80["upper_pct"] <= c90["upper_pct"]
