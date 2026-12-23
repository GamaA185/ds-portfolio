"""Training CLI: runs walk-forward backtest, conformal intervals, and next-month IPCA nowcast."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import joblib
import pandas as pd

from macro_nowcast.config import (
    ARTIFACTS_DIR,
    BACKTEST_HORIZON,
    BACKTEST_PARQUET_PATH,
    CHAMPION_MODEL_PATH,
    CONFORMAL_BURNIN,
    FEATURE_COLS,
    FEATURES_PARQUET_PATH,
    LATEST_FORECAST_JSON_PATH,
    METRICS_JSON_PATH,
    MIN_TRAIN_SIZE,
)
from macro_nowcast.modeling import (
    MODEL_DISPLAY_NAMES,
    fit_champion_and_forecast,
    run_walk_forward_backtest,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def run_training_pipeline(
    features_parquet_path: Path = FEATURES_PARQUET_PATH,
    artifacts_dir: Path = ARTIFACTS_DIR,
    horizon: int = BACKTEST_HORIZON,
    burnin: int = CONFORMAL_BURNIN,
    min_train_size: int = MIN_TRAIN_SIZE,
) -> dict[str, object]:
    """Execute walk-forward evaluation, refit champion on full history, and persist artifacts."""
    if not features_parquet_path.exists():
        raise FileNotFoundError(
            f"Feature mart not found at {features_parquet_path}. Run `uv run macro-data` first."
        )

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(features_parquet_path)

    result = run_walk_forward_backtest(
        df=df,
        feature_cols=FEATURE_COLS,
        horizon=horizon,
        burnin=burnin,
        min_train_size=min_train_size,
    )

    fitted_model, forecast_payload = fit_champion_and_forecast(
        df=df,
        champion_model=result.champion_model,
        abs_residuals=result.residuals_by_model[result.champion_model],
        feature_cols=FEATURE_COLS,
    )

    eval_start = pd.to_datetime(result.backtest_df["ref_date"].min()).strftime("%Y-%m-%d")
    eval_end = pd.to_datetime(result.backtest_df["ref_date"].max()).strftime("%Y-%m-%d")
    hist_df = df.loc[~df["is_forecast_target"]]
    hist_start = pd.to_datetime(hist_df["ref_date"].min()).strftime("%Y-%m-%d")
    hist_end = pd.to_datetime(hist_df["ref_date"].max()).strftime("%Y-%m-%d")

    metrics_payload: dict[str, object] = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "history_date_range": {"start": hist_start, "end": hist_end, "n_months": int(len(hist_df))},
        "eval_window": {
            "start": eval_start,
            "end": eval_end,
            "n_months": int(len(result.backtest_df)),
        },
        "champion_model": result.champion_model,
        "champion_display_name": MODEL_DISPLAY_NAMES.get(
            result.champion_model, result.champion_model
        ),
        "models": result.metrics,
    }

    metrics_path = artifacts_dir / METRICS_JSON_PATH.name
    backtest_path = artifacts_dir / BACKTEST_PARQUET_PATH.name
    forecast_path = artifacts_dir / LATEST_FORECAST_JSON_PATH.name
    model_path = artifacts_dir / CHAMPION_MODEL_PATH.name

    metrics_path.write_text(json.dumps(metrics_payload, indent=2, ensure_ascii=False), "utf-8")
    forecast_path.write_text(json.dumps(forecast_payload, indent=2, ensure_ascii=False), "utf-8")
    result.backtest_df.to_parquet(backtest_path, index=False)
    if fitted_model is not None:
        joblib.dump(fitted_model, model_path)

    logger.info(
        "Walk-forward evaluation complete (%s to %s, n=%d). Champion: %s (MAE=%.4f p.p.)",
        eval_start,
        eval_end,
        len(result.backtest_df),
        result.champion_model,
        result.metrics[result.champion_model]["mae"],
    )
    logger.info(
        "Next-month IPCA nowcast (%s): %.2f%% | 80%% CI [%.2f%%, %.2f%%] "
        "| 90%% CI [%.2f%%, %.2f%%]",
        forecast_payload["forecast_target_date"],
        forecast_payload["point_forecast_pct"],
        forecast_payload["conformal_80"]["lower_pct"],
        forecast_payload["conformal_80"]["upper_pct"],
        forecast_payload["conformal_90"]["lower_pct"],
        forecast_payload["conformal_90"]["upper_pct"],
    )
    return {"metrics": metrics_payload, "forecast": forecast_payload}


def main() -> None:
    """CLI entry point for `macro-train`."""
    run_training_pipeline()


if __name__ == "__main__":
    main()
