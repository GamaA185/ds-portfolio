"""Simulador interativo de retenção orientada a lucro esperado (Streamlit)."""

from __future__ import annotations

import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from profit_churn.config import PathsConfig, RetentionEconomics
from profit_churn.data import query_segment_summary
from profit_churn.profit import (
    build_profit_curve,
    evaluate_policies,
    expected_retention_profit,
    find_optimal_uniform_threshold,
)

st.set_page_config(
    page_title="Profit-Driven Churn Simulator",
    page_icon="📈",
    layout="wide",
)


@st.cache_data
def load_artifacts(
    root_str: str,
) -> tuple[dict, pd.DataFrame, pd.DataFrame | None, pd.DataFrame, pd.DataFrame]:
    paths = PathsConfig(root_dir=root_str)
    metrics = json.loads((paths.artifacts_dir / "metrics.json").read_text(encoding="utf-8"))
    preds = pd.read_parquet(paths.artifacts_dir / "test_predictions.parquet")
    val_path = paths.artifacts_dir / "val_predictions.parquet"
    val_preds = pd.read_parquet(val_path) if val_path.exists() else None
    shap_global = pd.read_parquet(paths.artifacts_dir / "shap_global.parquet")
    calib_bins = pd.read_parquet(paths.artifacts_dir / "calibration_bins.parquet")
    return metrics, preds, val_preds, shap_global, calib_bins


def main() -> None:
    paths = PathsConfig()
    st.title("📈 Profit-Driven Churn — Simulador de Retenção")
    st.caption(
        "Otimização de campanhas de retenção por Lucro Esperado "
        "(DuckDB SQL + LightGBM Calibrado + SHAP)."
    )

    metrics_path = paths.artifacts_dir / "metrics.json"
    if not metrics_path.exists():
        st.warning(
            "Artefatos ainda não encontrados. Execute `uv run churn-data` e `uv run churn-train` "
            "antes de iniciar o simulador."
        )
        return

    metrics, preds, val_preds, shap_global, calib_bins = load_artifacts(str(paths.root_dir))

    with st.sidebar:
        st.header("⚙️ Parâmetros Econômicos")
        model_choice = st.radio(
            "Modelo avaliado",
            options=["LightGBM Calibrado", "Regressão Logística (Baseline)"],
            index=0,
        )
        horizon_months = st.slider("Horizonte de valor (meses)", 3, 24, 12, 1)
        gross_margin = st.slider("Margem bruta (%)", 20, 95, 70, 5) / 100.0
        save_rate = st.slider("Taxa de retenção da oferta γ (%)", 5, 80, 35, 5) / 100.0
        loyal_take_rate = st.slider("Aceite por clientes fiéis α (%)", 0, 100, 50, 5) / 100.0
        offer_discount_pct = st.slider("Desconto da oferta (%)", 5, 50, 20, 5) / 100.0
        offer_months = st.slider("Duração do desconto (meses)", 1, 6, 3, 1)
        contact_cost = st.number_input("Custo de contato ($)", min_value=0.0, value=5.0, step=1.0)
        max_contact_rate = (
            st.slider("Capacidade máxima de contato (% da base)", 5, 100, 100, 5) / 100.0
        )

    econ = RetentionEconomics(
        horizon_months=horizon_months,
        gross_margin=gross_margin,
        save_rate=save_rate,
        loyal_take_rate=loyal_take_rate,
        offer_discount_pct=offer_discount_pct,
        offer_months=offer_months,
        contact_cost=contact_cost,
    )

    model_key = "lgbm_calibrated" if model_choice == "LightGBM Calibrado" else "logreg_baseline"
    prob_col = "prob_lgbm" if model_key == "lgbm_calibrated" else "prob_logreg"
    probs = preds[prob_col].to_numpy()
    y_true = preds["y_true"].to_numpy()
    charges = preds["monthly_charges"].to_numpy()

    if val_preds is not None:
        val_probs = val_preds[prob_col].to_numpy()
        val_y = val_preds["y_true"].to_numpy()
        val_charges = val_preds["monthly_charges"].to_numpy()
        opt_th, _ = find_optimal_uniform_threshold(val_y, val_probs, val_charges, econ)
    else:
        opt_th = float(metrics[model_key]["policies"]["optimal_uniform_threshold"]["threshold"])

    policy_eval = evaluate_policies(
        y_true=y_true,
        churn_prob=probs,
        monthly_charges=charges,
        econ=econ,
        uniform_threshold=opt_th,
        max_contact_rate=max_contact_rate,
    )

    ev_pol = policy_eval["expected_profit_policy"]
    naive_pol = policy_eval["naive_050"]
    uni_pol = policy_eval["optimal_uniform_threshold"]
    gain_vs_naive = float(policy_eval["incremental_profit_vs_naive"])

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "💰 Simulador de Lucro & ROI",
            "🎯 Fila de Ação & SHAP",
            "📊 Modelos & Calibração",
            "🦆 Explorador SQL (DuckDB)",
        ]
    )

    with tab1:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Lucro Esperado (Política E[Π]>0)", f"$ {ev_pol['realized_profit']:,.2f}")
        c2.metric("Ganho vs. Threshold 0.50", f"$ {gain_vs_naive:+,.2f}")
        c3.metric(
            "Clientes Acionados",
            f"{ev_pol['customers_targeted']} ({ev_pol['target_rate_pct']:.1f}%)",
        )
        c4.metric("ROI da Campanha", f"{ev_pol['roi_pct']:.1f}%")

        col_left, col_right = st.columns(2)
        with col_left:
            comp_df = pd.DataFrame(
                [
                    {
                        "Política": "Naive (p ≥ 0.50)",
                        "Lucro Realizado ($)": naive_pol["realized_profit"],
                        "Custo ($)": naive_pol["campaign_cost"],
                    },
                    {
                        "Política": f"Threshold Uniforme (p ≥ {uni_pol['threshold']:.2f})",
                        "Lucro Realizado ($)": uni_pol["realized_profit"],
                        "Custo ($)": uni_pol["campaign_cost"],
                    },
                    {
                        "Política": "Lucro Esperado (E[Π] > 0)",
                        "Lucro Realizado ($)": ev_pol["realized_profit"],
                        "Custo ($)": ev_pol["campaign_cost"],
                    },
                ]
            )
            fig_bar = px.bar(
                comp_df,
                x="Política",
                y="Lucro Realizado ($)",
                color="Política",
                text_auto=",.0f",
                title="Comparação de Lucro por Política de Decisão (Teste Held-Out)",
            )
            fig_bar.update_layout(showlegend=False)
            st.plotly_chart(fig_bar, use_container_width=True)

        with col_right:
            curve_df = build_profit_curve(y_true, probs, charges, econ)
            fig_curve = go.Figure()
            fig_curve.add_trace(
                go.Scatter(
                    x=curve_df["contact_rate_pct"],
                    y=curve_df["profit_ranked_by_ev"],
                    mode="lines",
                    name="Ranking por E[Lucro]",
                    line={"width": 3},
                )
            )
            fig_curve.add_trace(
                go.Scatter(
                    x=curve_df["contact_rate_pct"],
                    y=curve_df["profit_ranked_by_prob"],
                    mode="lines",
                    name="Ranking por P(Churn)",
                    line={"dash": "dash", "width": 2},
                )
            )
            fig_curve.update_layout(
                title="Curva de Lucro Acumulado por Capacidade de Contato",
                xaxis_title="% da Base Acionada",
                yaxis_title="Lucro Acumulado ($)",
            )
            st.plotly_chart(fig_curve, use_container_width=True)

    with tab2:
        action_df = preds.copy()
        action_df["churn_prob"] = probs
        action_df["expected_profit"] = expected_retention_profit(probs, charges, econ)
        action_df = action_df.sort_values("expected_profit", ascending=False).reset_index(drop=True)

        f1, f2 = st.columns(2)
        contracts = sorted(action_df["contract"].unique().tolist())
        selected_contracts = f1.multiselect("Filtrar por Contrato", contracts, default=contracts)
        buckets = ["0-6m", "7-12m", "13-24m", "25-48m", "49m+"]
        available_buckets = [b for b in buckets if b in action_df["tenure_bucket"].unique()]
        selected_buckets = f2.multiselect(
            "Filtrar por Faixa de Permanência", available_buckets, default=available_buckets
        )

        filtered = action_df[
            action_df["contract"].isin(selected_contracts)
            & action_df["tenure_bucket"].isin(selected_buckets)
        ]

        display_cols = [
            "customer_id",
            "contract",
            "tenure",
            "monthly_charges",
            "churn_prob",
            "expected_profit",
        ]
        st.dataframe(
            filtered[display_cols].head(100),
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "⬇️ Exportar Fila Priorizada (CSV)",
            data=filtered[display_cols].to_csv(index=False).encode("utf-8"),
            file_name="retention_action_queue.csv",
            mime="text/csv",
        )

        st.subheader("Explicabilidade Individual (SHAP — Top 5 Drivers)")
        if not filtered.empty:
            selected_customer = st.selectbox(
                "Selecione um cliente da fila filtrada",
                options=filtered["customer_id"].head(50).tolist(),
            )
            row = filtered[filtered["customer_id"] == selected_customer].iloc[0]
            drivers = pd.DataFrame(json.loads(row["top_drivers_json"]))
            drivers["impacto"] = drivers["shap_value"].apply(
                lambda v: "Aumenta Risco" if v > 0 else "Protege contra Churn"
            )
            fig_shap = px.bar(
                drivers.sort_values("shap_value"),
                x="shap_value",
                y="feature",
                color="impacto",
                orientation="h",
                title=f"Cliente {selected_customer} — P(Churn)={row['churn_prob']:.1%} | "
                f"E[Lucro]=$ {row['expected_profit']:,.2f}",
            )
            st.plotly_chart(fig_shap, use_container_width=True)

    with tab3:
        st.subheader("Métricas Técnicas (Teste Held-Out)")
        cls_df = pd.DataFrame(
            [
                {
                    "Modelo": "Logistic Regression (Baseline)",
                    **metrics["logreg_baseline"]["classification"],
                },
                {
                    "Modelo": "LightGBM Calibrado",
                    **metrics["lgbm_calibrated"]["classification"],
                },
            ]
        )
        st.dataframe(cls_df, use_container_width=True, hide_index=True)

        m_left, m_right = st.columns(2)
        with m_left:
            fig_cal = px.line(
                calib_bins,
                x="mean_predicted_prob",
                y="fraction_of_positives",
                color="model",
                markers=True,
                title="Curva de Calibração (Reliability Diagram)",
            )
            fig_cal.add_trace(
                go.Scatter(
                    x=[0, 1],
                    y=[0, 1],
                    mode="lines",
                    name="Perfeitamente Calibrado",
                    line={"dash": "dot", "color": "gray"},
                )
            )
            st.plotly_chart(fig_cal, use_container_width=True)

        with m_right:
            top_global = shap_global.head(12).sort_values("mean_abs_shap")
            fig_global = px.bar(
                top_global,
                x="mean_abs_shap",
                y="feature",
                orientation="h",
                title="Importância Global (Mean |SHAP| — LightGBM)",
            )
            st.plotly_chart(fig_global, use_container_width=True)

    with tab4:
        st.subheader("Análise de Segmentos diretamente no DuckDB")
        sql_text = (paths.sql_dir / "03_segment_summary.sql").read_text(encoding="utf-8")
        with st.expander("Ver query SQL executada no DuckDB"):
            st.code(sql_text, language="sql")

        if paths.duckdb_path.exists():
            seg_df = query_segment_summary(paths.duckdb_path, paths.sql_dir)
            st.dataframe(seg_df, use_container_width=True, hide_index=True)
            fig_seg = px.bar(
                seg_df,
                x="tenure_bucket",
                y="churn_rate_pct",
                color="contract",
                barmode="group",
                title="Taxa de Churn (%) por Contrato e Faixa de Permanência",
            )
            st.plotly_chart(fig_seg, use_container_width=True)
        else:
            st.info("Banco DuckDB não encontrado. Execute `uv run churn-data`.")


if __name__ == "__main__":
    main()
