"""Walk-forward temporal backtesting and split/online conformal prediction intervals."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from macro_nowcast.config import (
    BACKTEST_HORIZON,
    CONFORMAL_BURNIN,
    FEATURE_COLS,
    MIN_TRAIN_SIZE,
    TARGET_COL,
)

MODEL_DISPLAY_NAMES: dict[str, str] = {
    "persistence_lag1": "Baseline: Persistência (IPCA t-1)",
    "seasonal_lag12": "Baseline: Sazonal (IPCA t-12)",
    "ridge": "RidgeCV (StandardScaler + L2)",
    "lightgbm": "LightGBM Regressor",
}


def build_ridge_pipeline() -> Pipeline:
    """Create a leak-free RidgeCV pipeline with median imputation and standardization."""
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", RidgeCV(alphas=np.logspace(-3, 3, 25))),
        ]
    )


def build_lgbm_pipeline(random_state: int = 42) -> Pipeline:
    """Create a regularized LightGBM pipeline suited for small monthly macro series."""
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            (
                "model",
                LGBMRegressor(
                    n_estimators=120,
                    learning_rate=0.03,
                    num_leaves=15,
                    max_depth=4,
                    min_child_samples=10,
                    subsample=0.8,
                    subsample_freq=1,
                    colsample_bytree=0.8,
                    reg_alpha=0.1,
                    reg_lambda=1.0,
                    random_state=random_state,
                    verbosity=-1,
                ),
            ),
        ]
    )


def conformal_quantile(abs_residuals: np.ndarray, alpha: float) -> float:
    """Finite-sample conformal quantile: ceil((n + 1) * (1 - alpha)) / n."""
    clean = np.asarray(abs_residuals, dtype=float)
    clean = clean[~np.isnan(clean)]
    n = len(clean)
    if n == 0:
        return 0.0
    level = min(1.0, math.ceil((n + 1) * (1.0 - alpha)) / n)
    return float(np.quantile(clean, level, method="higher"))


def compute_directional_accuracy(
    y_true: np.ndarray, y_pred: np.ndarray, y_prev: np.ndarray
) -> float:
    """Percentage of months where predicted MoM direction matches actual MoM direction."""
    actual_dir = np.sign(np.asarray(y_true) - np.asarray(y_prev))
    pred_dir = np.sign(np.asarray(y_pred) - np.asarray(y_prev))
    return float(np.mean(actual_dir == pred_dir))


@dataclass
class BacktestResult:
    backtest_df: pd.DataFrame
    metrics: dict[str, dict[str, float]]
    champion_model: str
    residuals_by_model: dict[str, list[float]]


def run_walk_forward_backtest(
    df: pd.DataFrame,
    feature_cols: list[str] = FEATURE_COLS,
    target_col: str = TARGET_COL,
    horizon: int = BACKTEST_HORIZON,
    burnin: int = CONFORMAL_BURNIN,
    min_train_size: int = MIN_TRAIN_SIZE,
) -> BacktestResult:
    """Run strictly causal expanding-window walk-forward evaluation over the last `horizon` months.

    Uses an optional `burnin` window of out-of-sample walk-forward predictions immediately prior
    to the evaluation window so conformal intervals at every evaluated month rely strictly on
    past out-of-sample residuals (zero look-ahead bias).
    """
    hist = df.loc[~df["is_forecast_target"]].copy()
    hist["ref_date"] = pd.to_datetime(hist["ref_date"])
    hist = hist.sort_values("ref_date").reset_index(drop=True)

    n_total = len(hist)
    if n_total < min_train_size + horizon:
        raise ValueError(
            f"Not enough historical rows ({n_total}) for min_train_size={min_train_size} "
            f"and horizon={horizon}."
        )

    effective_burnin = min(burnin, max(0, n_total - min_train_size - horizon))
    start_idx = n_total - horizon - effective_burnin
    eval_start_idx = n_total - horizon

    model_names = ["persistence_lag1", "seasonal_lag12", "ridge", "lightgbm"]
    past_abs_residuals: dict[str, list[float]] = {m: [] for m in model_names}
    records: list[dict[str, object]] = []

    for idx in range(start_idx, n_total):
        train_df = hist.iloc[:idx]
        test_row = hist.iloc[idx : idx + 1]

        train_max_date = train_df["ref_date"].max()
        target_date = test_row["ref_date"].iloc[0]
        if not (train_max_date < target_date):
            raise AssertionError(
                f"Temporal leakage detected: train_max_date={train_max_date} >= {target_date}"
            )

        x_train = train_df[feature_cols]
        y_train = train_df[target_col].to_numpy(dtype=float)
        x_test = test_row[feature_cols]
        y_true = float(test_row[target_col].iloc[0])
        ipca_prev = float(test_row["ipca_lag_1"].iloc[0])

        ridge_pipe = build_ridge_pipeline()
        ridge_pipe.fit(x_train, y_train)
        pred_ridge = float(ridge_pipe.predict(x_test)[0])

        lgbm_pipe = build_lgbm_pipeline()
        lgbm_pipe.fit(x_train, y_train)
        pred_lgbm = float(lgbm_pipe.predict(x_test)[0])

        preds = {
            "persistence_lag1": float(test_row["ipca_lag_1"].iloc[0]),
            "seasonal_lag12": float(test_row["ipca_lag_12"].iloc[0]),
            "ridge": pred_ridge,
            "lightgbm": pred_lgbm,
        }

        is_eval = idx >= eval_start_idx
        row_record: dict[str, object] = {
            "ref_date": target_date,
            "train_end_date": train_max_date,
            "train_size": int(len(train_df)),
            "target_ipca": y_true,
            "ipca_lag_1": ipca_prev,
            "is_eval_window": bool(is_eval),
        }

        for m in model_names:
            pred_val = preds[m]
            err = y_true - pred_val
            abs_err = abs(err)

            q80 = conformal_quantile(np.array(past_abs_residuals[m]), alpha=0.20)
            q90 = conformal_quantile(np.array(past_abs_residuals[m]), alpha=0.10)

            row_record[f"pred_{m}"] = pred_val
            row_record[f"err_{m}"] = err
            row_record[f"abs_err_{m}"] = abs_err
            row_record[f"lower80_{m}"] = pred_val - q80
            row_record[f"upper80_{m}"] = pred_val + q80
            row_record[f"lower90_{m}"] = pred_val - q90
            row_record[f"upper90_{m}"] = pred_val + q90

            # Append strictly AFTER computing intervals for current month
            past_abs_residuals[m].append(abs_err)

        records.append(row_record)

    full_wf_df = pd.DataFrame(records)
    eval_df = full_wf_df.loc[full_wf_df["is_eval_window"]].reset_index(drop=True)

    metrics: dict[str, dict[str, float]] = {}
    y_true_arr = eval_df["target_ipca"].to_numpy(dtype=float)
    y_prev_arr = eval_df["ipca_lag_1"].to_numpy(dtype=float)

    for m in model_names:
        y_pred_arr = eval_df[f"pred_{m}"].to_numpy(dtype=float)
        lo80 = eval_df[f"lower80_{m}"].to_numpy(dtype=float)
        hi80 = eval_df[f"upper80_{m}"].to_numpy(dtype=float)
        lo90 = eval_df[f"lower90_{m}"].to_numpy(dtype=float)
        hi90 = eval_df[f"upper90_{m}"].to_numpy(dtype=float)

        cov80 = float(np.mean((y_true_arr >= lo80) & (y_true_arr <= hi80)))
        cov90 = float(np.mean((y_true_arr >= lo90) & (y_true_arr <= hi90)))

        metrics[m] = {
            "mae": round(float(mean_absolute_error(y_true_arr, y_pred_arr)), 4),
            "rmse": round(float(root_mean_squared_error(y_true_arr, y_pred_arr)), 4),
            "directional_accuracy": round(
                compute_directional_accuracy(y_true_arr, y_pred_arr, y_prev_arr), 4
            ),
            "coverage_80": round(cov80, 4),
            "coverage_90": round(cov90, 4),
            "avg_width_80": round(float(np.mean(hi80 - lo80)), 4),
            "avg_width_90": round(float(np.mean(hi90 - lo90)), 4),
        }

    champion_model = min(metrics, key=lambda name: metrics[name]["mae"])

    return BacktestResult(
        backtest_df=eval_df,
        metrics=metrics,
        champion_model=champion_model,
        residuals_by_model=past_abs_residuals,
    )


def fit_champion_and_forecast(
    df: pd.DataFrame,
    champion_model: str,
    abs_residuals: list[float],
    feature_cols: list[str] = FEATURE_COLS,
    target_col: str = TARGET_COL,
) -> tuple[object | None, dict[str, object]]:
    """Train the selected champion model on all historical data and nowcast next month."""
    hist = df.loc[~df["is_forecast_target"]].sort_values("ref_date").reset_index(drop=True)
    future = df.loc[df["is_forecast_target"]].sort_values("ref_date").reset_index(drop=True)

    if future.empty:
        raise ValueError("No forecast target row (is_forecast_target=True) found in feature mart.")

    target_row = future.iloc[-1:]
    target_date = pd.to_datetime(target_row["ref_date"].iloc[0]).strftime("%Y-%m-%d")
    last_observed_date = pd.to_datetime(hist["ref_date"].iloc[-1]).strftime("%Y-%m-%d")
    last_observed_ipca = float(hist[target_col].iloc[-1])

    x_hist = hist[feature_cols]
    y_hist = hist[target_col].to_numpy(dtype=float)
    x_future = target_row[feature_cols]

    fitted_model: object | None = None
    top_drivers: list[dict[str, object]] = []

    if champion_model == "ridge":
        fitted_model = build_ridge_pipeline()
        fitted_model.fit(x_hist, y_hist)
        point_pred = float(fitted_model.predict(x_future)[0])
        coefs = fitted_model.named_steps["model"].coef_
        top_drivers = sorted(
            [
                {"feature": feat, "importance": round(float(val), 4)}
                for feat, val in zip(feature_cols, coefs, strict=True)
            ],
            key=lambda d: abs(float(d["importance"])),
            reverse=True,
        )[:10]
    elif champion_model == "lightgbm":
        fitted_model = build_lgbm_pipeline()
        fitted_model.fit(x_hist, y_hist)
        point_pred = float(fitted_model.predict(x_future)[0])
        imps = fitted_model.named_steps["model"].feature_importances_
        top_drivers = sorted(
            [
                {"feature": feat, "importance": int(val)}
                for feat, val in zip(feature_cols, imps, strict=True)
            ],
            key=lambda d: float(d["importance"]),
            reverse=True,
        )[:10]
    elif champion_model == "persistence_lag1":
        point_pred = float(target_row["ipca_lag_1"].iloc[0])
    elif champion_model == "seasonal_lag12":
        point_pred = float(target_row["ipca_lag_12"].iloc[0])
    else:
        raise ValueError(f"Unknown champion model: {champion_model}")

    q80 = conformal_quantile(np.array(abs_residuals), alpha=0.20)
    q90 = conformal_quantile(np.array(abs_residuals), alpha=0.10)

    forecast_payload: dict[str, object] = {
        "forecast_target_date": target_date,
        "last_observed_date": last_observed_date,
        "last_observed_ipca_pct": round(last_observed_ipca, 4),
        "champion_model": champion_model,
        "champion_display_name": MODEL_DISPLAY_NAMES.get(champion_model, champion_model),
        "point_forecast_pct": round(point_pred, 4),
        "delta_vs_last_month_pp": round(point_pred - last_observed_ipca, 4),
        "conformal_80": {
            "lower_pct": round(point_pred - q80, 4),
            "upper_pct": round(point_pred + q80, 4),
            "half_width_pp": round(q80, 4),
        },
        "conformal_90": {
            "lower_pct": round(point_pred - q90, 4),
            "upper_pct": round(point_pred + q90, 4),
            "half_width_pp": round(q90, 4),
        },
        "calibration_residuals_count": len(abs_residuals),
        "top_drivers": top_drivers,
    }
    return fitted_model, forecast_payload
