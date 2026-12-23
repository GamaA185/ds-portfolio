"""Tests verifying DuckDB SQL feature mart has strictly backward-looking lags (zero leakage)."""

from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from macro_nowcast.config import FEATURE_COLS, SQL_DIR
from macro_nowcast.data import build_duckdb_mart


def _make_synthetic_bcb_raw(n_months: int = 72) -> pd.DataFrame:
    dates = pd.date_range("2018-01-01", periods=n_months, freq="MS")
    rng = np.random.default_rng(42)
    series_map = {
        ("433", "ipca"): 0.4
        + 0.25 * np.sin(np.arange(n_months) * 2 * np.pi / 12)
        + rng.normal(0, 0.1, n_months),
        ("4390", "selic"): 0.7 + rng.normal(0, 0.05, n_months),
        ("3698", "fx_usd"): 5.0 + np.cumsum(rng.normal(0, 0.05, n_months)),
        ("189", "igpm"): 0.5 + rng.normal(0, 0.2, n_months),
        ("24363", "ibc_br"): 140.0 + np.linspace(0, 8, n_months) + rng.normal(0, 0.5, n_months),
    }
    rows = []
    for (code, name), vals in series_map.items():
        for dt, val in zip(dates, vals, strict=True):
            rows.append(
                {
                    "series_code": code,
                    "series_name": name,
                    "ref_date": dt.date(),
                    "value": float(val),
                }
            )
    return pd.DataFrame(rows)


def test_sql_features_are_strictly_backward_looking(tmp_path: Path) -> None:
    """Mutating target and covariates at month t and > t must NOT alter any feature at month t."""
    raw_base = _make_synthetic_bcb_raw(72)
    db_base = tmp_path / "base.duckdb"
    pq_base = tmp_path / "base.parquet"
    build_duckdb_mart(raw_base, duckdb_path=db_base, parquet_path=pq_base, sql_dir=SQL_DIR)
    mart_base = pd.read_parquet(pq_base)

    probe_date = pd.Timestamp("2022-06-01")
    raw_perturbed = raw_base.copy()
    mask_t_and_future = pd.to_datetime(raw_perturbed["ref_date"]) >= probe_date
    raw_perturbed.loc[mask_t_and_future, "value"] += 25.0

    db_pert = tmp_path / "pert.duckdb"
    pq_pert = tmp_path / "pert.parquet"
    build_duckdb_mart(raw_perturbed, duckdb_path=db_pert, parquet_path=pq_pert, sql_dir=SQL_DIR)
    mart_pert = pd.read_parquet(pq_pert)

    row_base = mart_base.loc[pd.to_datetime(mart_base["ref_date"]) == probe_date].iloc[0]
    row_pert = mart_pert.loc[pd.to_datetime(mart_pert["ref_date"]) == probe_date].iloc[0]

    # Target at t changed dramatically
    assert not np.isclose(row_base["target_ipca"], row_pert["target_ipca"])

    # Every single engineered feature at t must remain strictly identical
    for col in FEATURE_COLS:
        assert np.isclose(float(row_base[col]), float(row_pert[col]), rtol=1e-12, atol=1e-12), (
            f"Leakage detected in feature {col}: base={row_base[col]}, perturbed={row_pert[col]}"
        )


def test_secondary_series_tail_lag_forward_fill_only(tmp_path: Path) -> None:
    """If IBC-Br lags IPCA by 2 months at tail, SQL forward-fills without dropping rows."""
    raw = _make_synthetic_bcb_raw(48)
    max_date = pd.to_datetime(raw["ref_date"]).max()
    cutoff = max_date - pd.DateOffset(months=2)
    raw = raw.loc[
        ~((raw["series_code"] == "24363") & (pd.to_datetime(raw["ref_date"]) > cutoff))
    ].copy()

    db_path = tmp_path / "lag.duckdb"
    pq_path = tmp_path / "lag.parquet"
    build_duckdb_mart(raw, duckdb_path=db_path, parquet_path=pq_path, sql_dir=SQL_DIR)

    con = duckdb.connect(str(db_path), read_only=True)
    try:
        clean_df = con.execute("SELECT * FROM clean_macro_monthly ORDER BY ref_date").df()
    finally:
        con.close()

    assert len(clean_df) == 48
    assert clean_df["ibc_br"].isna().sum() == 0
    assert bool(clean_df["ibc_br_ffilled"].iloc[-1]) is True

    mart_df = pd.read_parquet(pq_path)
    forecast_rows = mart_df.loc[mart_df["is_forecast_target"]]
    assert len(forecast_rows) == 1
    assert pd.isna(forecast_rows["target_ipca"].iloc[0])
    assert pd.notna(forecast_rows["ibc_br_lag_1"].iloc[0])
