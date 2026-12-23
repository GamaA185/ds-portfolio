"""Pipelines de modelagem, calibração de probabilidades e explicabilidade SHAP."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import shap
from lightgbm import LGBMClassifier
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC_FEATURES: list[str] = [
    "senior_citizen",
    "tenure",
    "monthly_charges",
    "total_charges",
    "num_addon_services",
    "has_fiber_no_support",
    "is_month_to_month",
    "is_electronic_check",
    "avg_historical_monthly",
    "monthly_charge_delta",
]

CATEGORICAL_FEATURES: list[str] = [
    "gender",
    "partner",
    "dependents",
    "phone_service",
    "multiple_lines",
    "internet_service",
    "online_security",
    "online_backup",
    "device_protection",
    "tech_support",
    "streaming_tv",
    "streaming_movies",
    "contract",
    "paperless_billing",
    "payment_method",
    "tenure_bucket",
]

ALL_FEATURES: list[str] = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def split_dataset(
    df: pd.DataFrame,
    test_size: float = 0.20,
    val_size: float = 0.20,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split estratificado 60/20/20 sem vazamento de dados."""
    train_val, test_df = train_test_split(
        df,
        test_size=test_size,
        stratify=df["churn"],
        random_state=random_state,
    )
    relative_val_size = val_size / (1.0 - test_size)
    train_df, val_df = train_test_split(
        train_val,
        test_size=relative_val_size,
        stratify=train_val["churn"],
        random_state=random_state,
    )
    return (
        train_df.reset_index(drop=True),
        val_df.reset_index(drop=True),
        test_df.reset_index(drop=True),
    )


def build_logistic_pipeline() -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )
    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", LogisticRegression(max_iter=1000, C=1.0, random_state=42)),
        ]
    )


def build_lgbm_pipeline() -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", "passthrough", NUMERIC_FEATURES),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
        ]
    )
    classifier = LGBMClassifier(
        n_estimators=300,
        learning_rate=0.04,
        num_leaves=31,
        min_child_samples=30,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        verbosity=-1,
    )
    return Pipeline(steps=[("preprocessor", preprocessor), ("classifier", classifier)])


def build_calibrated_lgbm(cv: int = 5) -> CalibratedClassifierCV:
    return CalibratedClassifierCV(estimator=build_lgbm_pipeline(), method="sigmoid", cv=cv)


def compute_classification_metrics(
    y_true: np.ndarray | pd.Series, probs: np.ndarray | pd.Series
) -> dict[str, float]:
    y = np.asarray(y_true, dtype=int)
    p = np.clip(np.asarray(probs, dtype=float), 1e-6, 1.0 - 1e-6)
    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "brier_score": round(float(brier_score_loss(y, p)), 4),
        "log_loss": round(float(log_loss(y, p)), 4),
    }


def compute_calibration_bins(
    y_true: np.ndarray | pd.Series,
    prob_logreg: np.ndarray | pd.Series,
    prob_lgbm: np.ndarray | pd.Series,
    n_bins: int = 10,
) -> pd.DataFrame:
    rows: list[dict[str, float | str]] = []
    for label, probs in [
        ("Logistic Regression (Baseline)", prob_logreg),
        ("LightGBM Calibrado", prob_lgbm),
    ]:
        frac_pos, mean_pred = calibration_curve(y_true, probs, n_bins=n_bins, strategy="quantile")
        for mp, fp in zip(mean_pred, frac_pos, strict=True):
            rows.append(
                {
                    "model": label,
                    "mean_predicted_prob": round(float(mp), 4),
                    "fraction_of_positives": round(float(fp), 4),
                }
            )
    return pd.DataFrame(rows)


def _normalize_shap_array(raw_shap: object) -> np.ndarray:
    """Normaliza saída do TreeExplainer entre versões do SHAP para shape (n, features)."""
    if isinstance(raw_shap, list):
        arr = np.asarray(raw_shap[1], dtype=float)
    else:
        arr = np.asarray(raw_shap, dtype=float)
        if arr.ndim == 3:
            arr = arr[:, :, 1]
    if arr.ndim != 2:
        raise ValueError(f"Shape SHAP inesperado: {arr.shape}")
    return arr


def _clean_feature_name(raw_name: str) -> str:
    return raw_name.replace("num__", "").replace("cat__", "")


def compute_shap_summary(
    lgbm_pipeline: Pipeline,
    x_sample: pd.DataFrame,
    top_k_drivers: int = 5,
) -> tuple[pd.DataFrame, list[str]]:
    """Calcula importância global |SHAP| e top drivers individuais em JSON por cliente."""
    preprocessor = lgbm_pipeline.named_steps["preprocessor"]
    classifier = lgbm_pipeline.named_steps["classifier"]

    x_transformed = preprocessor.transform(x_sample)
    feature_names = [_clean_feature_name(name) for name in preprocessor.get_feature_names_out()]

    explainer = shap.TreeExplainer(classifier)
    shap_values = _normalize_shap_array(explainer.shap_values(x_transformed))

    mean_abs = np.mean(np.abs(shap_values), axis=0)
    global_df = (
        pd.DataFrame({"feature": feature_names, "mean_abs_shap": mean_abs})
        .sort_values("mean_abs_shap", ascending=False)
        .reset_index(drop=True)
    )

    per_customer_json: list[str] = []
    for row_vals in shap_values:
        top_idx = np.argsort(np.abs(row_vals))[::-1][:top_k_drivers]
        drivers = [
            {"feature": feature_names[i], "shap_value": round(float(row_vals[i]), 4)}
            for i in top_idx
        ]
        per_customer_json.append(json.dumps(drivers, ensure_ascii=False))

    return global_df, per_customer_json
