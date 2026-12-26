"""Orquestração de treino, calibração, avaliação financeira e exportação de artefatos."""

from __future__ import annotations

import json

import joblib
import pandas as pd

from profit_churn.config import PathsConfig, RetentionEconomics
from profit_churn.modeling import (
    ALL_FEATURES,
    build_calibrated_lgbm,
    build_lgbm_pipeline,
    build_logistic_pipeline,
    compute_calibration_bins,
    compute_classification_metrics,
    compute_shap_summary,
    split_dataset,
)
from profit_churn.profit import evaluate_policies, find_optimal_uniform_threshold


def run_training(paths: PathsConfig | None = None, econ: RetentionEconomics | None = None) -> dict:
    cfg_paths = paths or PathsConfig()
    cfg_econ = econ or RetentionEconomics()

    if not cfg_paths.features_parquet_path.exists():
        raise FileNotFoundError(
            f"Feature mart não encontrado em {cfg_paths.features_parquet_path}. "
            "Execute 'uv run churn-data' primeiro."
        )

    df = pd.read_parquet(cfg_paths.features_parquet_path)
    train_df, val_df, test_df = split_dataset(df)

    x_train, y_train = train_df[ALL_FEATURES], train_df["churn"]
    x_val, y_val = val_df[ALL_FEATURES], val_df["churn"]
    x_test, y_test = test_df[ALL_FEATURES], test_df["churn"]

    # 1. Baseline: Regressão Logística
    logreg_model = build_logistic_pipeline()
    logreg_model.fit(x_train, y_train)
    val_prob_logreg = logreg_model.predict_proba(x_val)[:, 1]
    test_prob_logreg = logreg_model.predict_proba(x_test)[:, 1]

    # 2. Challenger: LightGBM Calibrado (Platt / Sigmoid CV=5) + LightGBM para SHAP
    lgbm_calibrated = build_calibrated_lgbm(cv=5)
    lgbm_calibrated.fit(x_train, y_train)
    val_prob_lgbm = lgbm_calibrated.predict_proba(x_val)[:, 1]
    test_prob_lgbm = lgbm_calibrated.predict_proba(x_test)[:, 1]

    lgbm_explainer = build_lgbm_pipeline()
    lgbm_explainer.fit(x_train, y_train)
    shap_global_df, test_top_drivers = compute_shap_summary(lgbm_explainer, x_test)

    # 3. Otimização do threshold uniforme estritamente na validação
    logreg_opt_th, _ = find_optimal_uniform_threshold(
        y_val, val_prob_logreg, val_df["monthly_charges"], cfg_econ
    )
    lgbm_opt_th, _ = find_optimal_uniform_threshold(
        y_val, val_prob_lgbm, val_df["monthly_charges"], cfg_econ
    )

    # 4. Avaliação técnica e financeira no conjunto de teste (held-out)
    metrics = {
        "dataset": {
            "total_rows": int(len(df)),
            "train_rows": int(len(train_df)),
            "val_rows": int(len(val_df)),
            "test_rows": int(len(test_df)),
            "test_churn_rate_pct": round(float(y_test.mean()) * 100.0, 2),
        },
        "economics_defaults": cfg_econ.model_dump(),
        "logreg_baseline": {
            "classification": compute_classification_metrics(y_test, test_prob_logreg),
            "policies": evaluate_policies(
                y_test, test_prob_logreg, test_df["monthly_charges"], cfg_econ, logreg_opt_th
            ),
        },
        "lgbm_calibrated": {
            "classification": compute_classification_metrics(y_test, test_prob_lgbm),
            "policies": evaluate_policies(
                y_test, test_prob_lgbm, test_df["monthly_charges"], cfg_econ, lgbm_opt_th
            ),
        },
    }

    # 5. Persistência de artefatos para o app Streamlit e auditoria
    cfg_paths.artifacts_dir.mkdir(parents=True, exist_ok=True)
    (cfg_paths.artifacts_dir / "metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    test_predictions = pd.DataFrame(
        {
            "customer_id": test_df["customer_id"],
            "contract": test_df["contract"],
            "tenure": test_df["tenure"],
            "tenure_bucket": test_df["tenure_bucket"],
            "monthly_charges": test_df["monthly_charges"],
            "internet_service": test_df["internet_service"],
            "y_true": y_test.astype(int),
            "prob_logreg": test_prob_logreg,
            "prob_lgbm": test_prob_lgbm,
            "top_drivers_json": test_top_drivers,
        }
    )
    test_predictions.to_parquet(cfg_paths.artifacts_dir / "test_predictions.parquet", index=False)

    val_predictions = pd.DataFrame(
        {
            "monthly_charges": val_df["monthly_charges"],
            "y_true": y_val.astype(int),
            "prob_logreg": val_prob_logreg,
            "prob_lgbm": val_prob_lgbm,
        }
    )
    val_predictions.to_parquet(cfg_paths.artifacts_dir / "val_predictions.parquet", index=False)

    shap_global_df.to_parquet(cfg_paths.artifacts_dir / "shap_global.parquet", index=False)

    calibration_bins_df = compute_calibration_bins(y_test, test_prob_logreg, test_prob_lgbm)
    calibration_bins_df.to_parquet(
        cfg_paths.artifacts_dir / "calibration_bins.parquet", index=False
    )

    joblib.dump(logreg_model, cfg_paths.artifacts_dir / "model_logreg.joblib")
    joblib.dump(lgbm_calibrated, cfg_paths.artifacts_dir / "model_lgbm_calibrated.joblib")

    return metrics


def main() -> None:
    metrics = run_training()
    print("=== Resumo de Avaliação (Conjunto de Teste) ===")
    for model_key, label in [
        ("logreg_baseline", "Logistic Regression (Baseline)"),
        ("lgbm_calibrated", "LightGBM Calibrado"),
    ]:
        cls = metrics[model_key]["classification"]
        pol = metrics[model_key]["policies"]
        naive_p = pol["naive_050"]["realized_profit"]
        ev_p = pol["expected_profit_policy"]["realized_profit"]
        gain = pol["incremental_profit_vs_naive"]
        print(
            f"\n[{label}]\n"
            f"  ROC-AUC: {cls['roc_auc']:.4f} | PR-AUC: {cls['pr_auc']:.4f} | "
            f"Brier: {cls['brier_score']:.4f}\n"
            f"  Lucro Política Naive (0.50):   $ {naive_p:,.2f}\n"
            f"  Lucro Política E[Lucro] > 0:   $ {ev_p:,.2f} (Ganho: +$ {gain:,.2f})"
        )


if __name__ == "__main__":
    main()
