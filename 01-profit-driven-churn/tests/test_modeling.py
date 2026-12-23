"""Smoke tests do pipeline de modelagem, calibração e SHAP."""

from __future__ import annotations

import numpy as np
import pandas as pd

from profit_churn.modeling import (
    ALL_FEATURES,
    build_calibrated_lgbm,
    build_lgbm_pipeline,
    build_logistic_pipeline,
    compute_classification_metrics,
    compute_shap_summary,
    split_dataset,
)


def _make_synthetic_dataset(n: int = 240) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    tenure = rng.integers(0, 72, size=n)
    monthly = rng.uniform(25.0, 115.0, size=n)
    contract = rng.choice(["Month-to-month", "One year", "Two year"], size=n, p=[0.55, 0.25, 0.20])
    internet = rng.choice(["Fiber optic", "DSL", "No"], size=n, p=[0.45, 0.35, 0.20])
    tech_support = np.where(internet == "No", "No internet service", rng.choice(["Yes", "No"], n))
    logits = -1.2 + 1.4 * (contract == "Month-to-month") - 0.03 * tenure + 0.015 * monthly
    probs = 1.0 / (1.0 + np.exp(-logits))
    churn = (rng.uniform(0, 1, size=n) < probs).astype(int)

    return pd.DataFrame(
        {
            "customer_id": [f"C-{i:04d}" for i in range(n)],
            "gender": rng.choice(["Male", "Female"], size=n),
            "senior_citizen": rng.integers(0, 2, size=n),
            "partner": rng.choice(["Yes", "No"], size=n),
            "dependents": rng.choice(["Yes", "No"], size=n),
            "tenure": tenure,
            "phone_service": rng.choice(["Yes", "No"], size=n, p=[0.9, 0.1]),
            "multiple_lines": rng.choice(["Yes", "No"], size=n),
            "internet_service": internet,
            "online_security": rng.choice(["Yes", "No"], size=n),
            "online_backup": rng.choice(["Yes", "No"], size=n),
            "device_protection": rng.choice(["Yes", "No"], size=n),
            "tech_support": tech_support,
            "streaming_tv": rng.choice(["Yes", "No"], size=n),
            "streaming_movies": rng.choice(["Yes", "No"], size=n),
            "contract": contract,
            "paperless_billing": rng.choice(["Yes", "No"], size=n),
            "payment_method": rng.choice(
                ["Electronic check", "Mailed check", "Credit card (automatic)"], size=n
            ),
            "monthly_charges": monthly,
            "total_charges": monthly * np.maximum(tenure, 1),
            "num_addon_services": rng.integers(0, 6, size=n),
            "has_fiber_no_support": ((internet == "Fiber optic") & (tech_support == "No")).astype(
                int
            ),
            "is_month_to_month": (contract == "Month-to-month").astype(int),
            "is_electronic_check": rng.integers(0, 2, size=n),
            "tenure_bucket": rng.choice(["0-6m", "7-12m", "13-24m", "25-48m", "49m+"], size=n),
            "avg_historical_monthly": monthly,
            "monthly_charge_delta": rng.normal(0.0, 2.0, size=n),
            "churn": churn,
        }
    )


def test_end_to_end_modeling_and_shap() -> None:
    df = _make_synthetic_dataset()
    train_df, val_df, test_df = split_dataset(df)
    assert len(train_df) + len(val_df) + len(test_df) == len(df)

    logreg = build_logistic_pipeline().fit(train_df[ALL_FEATURES], train_df["churn"])
    probs_lr = logreg.predict_proba(test_df[ALL_FEATURES])[:, 1]
    assert np.all((probs_lr >= 0.0) & (probs_lr <= 1.0))

    lgbm_cal = build_calibrated_lgbm(cv=3).fit(train_df[ALL_FEATURES], train_df["churn"])
    probs_lgb = lgbm_cal.predict_proba(test_df[ALL_FEATURES])[:, 1]
    assert np.all((probs_lgb >= 0.0) & (probs_lgb <= 1.0))

    metrics = compute_classification_metrics(test_df["churn"], probs_lgb)
    assert 0.0 <= metrics["roc_auc"] <= 1.0
    assert 0.0 <= metrics["brier_score"] <= 1.0

    lgbm_exp = build_lgbm_pipeline().fit(train_df[ALL_FEATURES], train_df["churn"])
    shap_df, drivers_json = compute_shap_summary(lgbm_exp, test_df[ALL_FEATURES], top_k_drivers=5)
    assert not shap_df.empty
    assert len(drivers_json) == len(test_df)
