"""Teste automatizado da interface Streamlit usando AppTest (hermético em CI)."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

APP_FILE = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def _populate_synthetic_churn_root(root_dir: Path) -> None:
    artifacts_dir = root_dir / "artifacts"
    processed_dir = root_dir / "data" / "processed"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    metrics = {
        "dataset": {
            "total_rows": 20,
            "train_rows": 12,
            "val_rows": 4,
            "test_rows": 4,
            "test_churn_rate_pct": 50.0,
        },
        "logreg_baseline": {
            "classification": {
                "roc_auc": 0.84,
                "pr_auc": 0.65,
                "brier_score": 0.14,
                "log_loss": 0.42,
            },
            "policies": {
                "optimal_uniform_threshold": {"threshold": 0.25},
            },
        },
        "lgbm_calibrated": {
            "classification": {
                "roc_auc": 0.85,
                "pr_auc": 0.67,
                "brier_score": 0.13,
                "log_loss": 0.40,
            },
            "policies": {
                "optimal_uniform_threshold": {"threshold": 0.20},
            },
        },
    }
    (artifacts_dir / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")

    drivers_json = json.dumps(
        [
            {"feature": "contract_Month-to-month", "shap_value": 0.45},
            {"feature": "tenure", "shap_value": -0.22},
            {"feature": "monthly_charges", "shap_value": 0.18},
        ]
    )
    test_preds = pd.DataFrame(
        {
            "customer_id": ["C001", "C002", "C003", "C004", "C005", "C006"],
            "contract": [
                "Month-to-month",
                "Month-to-month",
                "One year",
                "One year",
                "Two year",
                "Two year",
            ],
            "tenure": [2, 8, 18, 30, 52, 60],
            "tenure_bucket": ["0-6m", "7-12m", "13-24m", "25-48m", "49m+", "49m+"],
            "monthly_charges": [95.0, 80.0, 65.0, 55.0, 45.0, 40.0],
            "internet_service": ["Fiber optic", "Fiber optic", "DSL", "DSL", "No", "No"],
            "y_true": [1, 1, 0, 1, 0, 0],
            "prob_logreg": [0.78, 0.62, 0.25, 0.48, 0.12, 0.08],
            "prob_lgbm": [0.82, 0.59, 0.22, 0.51, 0.10, 0.06],
            "top_drivers_json": [drivers_json] * 6,
        }
    )
    test_preds.to_parquet(artifacts_dir / "test_predictions.parquet", index=False)

    val_preds = pd.DataFrame(
        {
            "monthly_charges": [90.0, 75.0, 60.0, 50.0, 42.0, 38.0],
            "y_true": [1, 1, 0, 0, 0, 0],
            "prob_logreg": [0.74, 0.58, 0.30, 0.22, 0.15, 0.09],
            "prob_lgbm": [0.79, 0.55, 0.28, 0.20, 0.11, 0.07],
        }
    )
    val_preds.to_parquet(artifacts_dir / "val_predictions.parquet", index=False)

    shap_global = pd.DataFrame(
        {
            "feature": ["contract_Month-to-month", "tenure", "monthly_charges"],
            "mean_abs_shap": [0.42, 0.31, 0.19],
        }
    )
    shap_global.to_parquet(artifacts_dir / "shap_global.parquet", index=False)

    calib_bins = pd.DataFrame(
        {
            "mean_predicted_prob": [0.1, 0.5, 0.8, 0.1, 0.5, 0.8],
            "fraction_of_positives": [0.08, 0.48, 0.79, 0.12, 0.52, 0.82],
            "model": [
                "LightGBM Calibrado",
                "LightGBM Calibrado",
                "LightGBM Calibrado",
                "Logistic Regression",
                "Logistic Regression",
                "Logistic Regression",
            ],
        }
    )
    calib_bins.to_parquet(artifacts_dir / "calibration_bins.parquet", index=False)

    db_path = processed_dir / "churn.duckdb"
    con = duckdb.connect(str(db_path))
    try:
        con.execute(
            """
            CREATE TABLE customer_features AS
            SELECT * FROM (
                VALUES
                    ('Month-to-month', '0-6m', 1, 95.0, 1140.0),
                    ('Month-to-month', '7-12m', 1, 80.0, 960.0),
                    ('One year', '13-24m', 0, 65.0, 780.0),
                    ('Two year', '49m+', 0, 45.0, 540.0)
            ) AS t(contract, tenure_bucket, churn, monthly_charges, annualized_revenue)
            """
        )
    finally:
        con.close()


def test_streamlit_app_renders_without_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _populate_synthetic_churn_root(tmp_path)
    monkeypatch.setenv("PROFIT_CHURN_ROOT", str(tmp_path))

    at = AppTest.from_file(str(APP_FILE))
    at.run(timeout=30)
    assert not at.exception
    assert not at.warning
    assert len(at.title) == 1
    assert len(at.tabs) == 4
