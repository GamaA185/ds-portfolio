"""Interactive Streamlit dashboard for Brazil Macro Monitor & IPCA Nowcasting."""

from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from macro_nowcast.config import (
    BACKTEST_PARQUET_PATH,
    LATEST_FORECAST_JSON_PATH,
    METRICS_JSON_PATH,
    get_artifacts_dir,
    get_duckdb_path,
)
from macro_nowcast.modeling import MODEL_DISPLAY_NAMES

st.set_page_config(
    page_title="Monitor Macro Brasil — Nowcasting IPCA",
    page_icon="📈",
    layout="wide",
)

PRESET_QUERIES: dict[str, str] = {
    "Resumo Macro Anual": ("SELECT * FROM macro_summary_yearly ORDER BY year DESC LIMIT 15;"),
    "Últimos 12 Meses (Séries Limpas)": (
        "SELECT ref_date, ipca, selic, fx_usd, igpm, ibc_br, ibc_br_ffilled\n"
        "FROM clean_macro_monthly\n"
        "ORDER BY ref_date DESC\n"
        "LIMIT 12;"
    ),
    "Feature Mart (Próximo Mês + 6 Últimos)": (
        "SELECT ref_date, target_ipca, is_forecast_target, ipca_lag_1, ipca_lag_12,\n"
        "       ipca_acc_12m_lag_1, selic_lag_1, fx_mom_lag_1, igpm_lag_1\n"
        "FROM macro_feature_mart\n"
        "ORDER BY ref_date DESC\n"
        "LIMIT 7;"
    ),
    "Top 10 Maiores Altas Mensais do IPCA": (
        "SELECT ref_date, ipca, selic, fx_usd, igpm\n"
        "FROM clean_macro_monthly\n"
        "ORDER BY ipca DESC\n"
        "LIMIT 10;"
    ),
}

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|COPY|PRAGMA|EXPORT|IMPORT)\b",
    re.IGNORECASE,
)


@st.cache_data(ttl=300)
def load_artifacts(
    metrics_path: Path | None = None,
    forecast_path: Path | None = None,
    backtest_path: Path | None = None,
) -> tuple[dict, dict, pd.DataFrame] | None:
    artifacts_dir = get_artifacts_dir()
    eff_metrics = metrics_path or (artifacts_dir / METRICS_JSON_PATH.name)
    eff_forecast = forecast_path or (artifacts_dir / LATEST_FORECAST_JSON_PATH.name)
    eff_backtest = backtest_path or (artifacts_dir / BACKTEST_PARQUET_PATH.name)
    if not (eff_metrics.exists() and eff_forecast.exists() and eff_backtest.exists()):
        return None
    metrics = json.loads(eff_metrics.read_text(encoding="utf-8"))
    forecast = json.loads(eff_forecast.read_text(encoding="utf-8"))
    backtest_df = pd.read_parquet(eff_backtest)
    backtest_df["ref_date"] = pd.to_datetime(backtest_df["ref_date"])
    return metrics, forecast, backtest_df


def run_readonly_sql(query: str, db_path: Path | None = None) -> pd.DataFrame:
    if FORBIDDEN_SQL_PATTERN.search(query):
        raise ValueError("Apenas consultas de leitura (SELECT / WITH) são permitidas.")
    effective_db = db_path or get_duckdb_path()
    con = duckdb.connect(str(effective_db), read_only=True)
    try:
        return con.execute(query).df()
    finally:
        con.close()


def render_panorama_tab(metrics: dict, forecast: dict, clean_df: pd.DataFrame) -> None:
    champion = forecast["champion_model"]
    champ_metrics = metrics["models"][champion]
    ci80 = forecast["conformal_80"]
    ci90 = forecast["conformal_90"]

    c1, c2, c3, c4 = st.columns(4)
    delta_str = (
        f"{forecast['delta_vs_last_month_pp']:+.2f} p.p. vs {forecast['last_observed_date'][:7]}"
    )
    c1.metric(
        label=f"Nowcast IPCA ({forecast['forecast_target_date'][:7]})",
        value=f"{forecast['point_forecast_pct']:.2f}%",
        delta=delta_str,
    )
    c2.metric(
        label="Intervalo Conformal 80%",
        value=f"[{ci80['lower_pct']:.2f}%, {ci80['upper_pct']:.2f}%]",
        delta=f"±{ci80['half_width_pp']:.2f} p.p.",
        delta_color="off",
    )
    c3.metric(
        label="Intervalo Conformal 90%",
        value=f"[{ci90['lower_pct']:.2f}%, {ci90['upper_pct']:.2f}%]",
        delta=f"±{ci90['half_width_pp']:.2f} p.p.",
        delta_color="off",
    )
    c4.metric(
        label="Campeão Walk-Forward",
        value=f"MAE {champ_metrics['mae']:.3f} p.p.",
        delta=forecast["champion_display_name"],
        delta_color="off",
    )

    recent = clean_df.tail(36).copy()
    forecast_dt = pd.to_datetime(forecast["forecast_target_date"])
    last_dt = recent["ref_date"].iloc[-1]
    last_val = float(recent["ipca"].iloc[-1])

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=recent["ref_date"],
            y=recent["ipca"],
            mode="lines+markers",
            name="IPCA Realizado (%)",
            line={"color": "#1f77b4", "width": 2.5},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[last_dt, forecast_dt],
            y=[last_val, forecast["point_forecast_pct"]],
            mode="lines+markers",
            name=f"Nowcast ({forecast['champion_display_name']})",
            line={"color": "#d62728", "width": 2.5, "dash": "dash"},
            marker={"size": 9},
        )
    )
    # 90% conformal error bar
    fig.add_trace(
        go.Scatter(
            x=[forecast_dt],
            y=[forecast["point_forecast_pct"]],
            mode="markers",
            name="Intervalo Conformal 90%",
            marker={"color": "rgba(214, 39, 40, 0.35)", "size": 1},
            error_y={
                "type": "constant",
                "value": ci90["half_width_pp"],
                "color": "rgba(214, 39, 40, 0.35)",
                "thickness": 8,
                "width": 10,
            },
        )
    )
    # 80% conformal error bar
    fig.add_trace(
        go.Scatter(
            x=[forecast_dt],
            y=[forecast["point_forecast_pct"]],
            mode="markers",
            name="Intervalo Conformal 80%",
            marker={"color": "#d62728", "size": 8},
            error_y={
                "type": "constant",
                "value": ci80["half_width_pp"],
                "color": "#d62728",
                "thickness": 4,
                "width": 6,
            },
        )
    )
    fig.update_layout(
        title="IPCA Mensal (%) — Histórico Recente (36m) e Nowcast com Incerteza Conformal",
        xaxis_title="Mês de Referência",
        yaxis_title="Variação Mensal (%)",
        hovermode="x unified",
        height=430,
    )
    st.plotly_chart(fig, use_container_width=True)

    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("Indicadores Macro Auxiliares (Últimos 36m)")
        indicator = st.selectbox(
            "Selecione o indicador (BCB SGS)",
            options=["selic", "fx_usd", "igpm", "ibc_br"],
            format_func=lambda x: {
                "selic": "Selic Acumulada no Mês (%) — SGS 4390",
                "fx_usd": "Câmbio USD/BRL (Média Mensal) — SGS 3698",
                "igpm": "IGP-M Mensal (%) — SGS 189",
                "ibc_br": "IBC-Br Atividade Econômica — SGS 24363",
            }[x],
        )
        ind_fig = go.Figure(
            go.Scatter(
                x=recent["ref_date"],
                y=recent[indicator],
                mode="lines+markers",
                line={"color": "#2ca02c", "width": 2},
                name=indicator,
            )
        )
        ind_fig.update_layout(height=320, margin={"t": 20, "b": 30})
        st.plotly_chart(ind_fig, use_container_width=True)

    with col_right:
        st.subheader("Principais Drivers do Modelo Campeão")
        drivers = forecast.get("top_drivers", [])
        if drivers:
            drv_df = pd.DataFrame(drivers)
            drv_fig = go.Figure(
                go.Bar(
                    x=drv_df["importance"],
                    y=drv_df["feature"],
                    orientation="h",
                    marker_color=[
                        "#d62728" if float(v) > 0 else "#1f77b4" for v in drv_df["importance"]
                    ],
                )
            )
            drv_fig.update_layout(
                yaxis={"autorange": "reversed"},
                xaxis_title="Coeficiente Padronizado / Importância",
                height=320,
                margin={"t": 20, "b": 30},
            )
            st.plotly_chart(drv_fig, use_container_width=True)
        else:
            st.info(
                "O modelo campeão selecionado é um baseline univariado sem pesos multivariados."
            )


def render_backtest_tab(metrics: dict, backtest_df: pd.DataFrame) -> None:
    eval_win = metrics["eval_window"]
    st.caption(
        f"Avaliação estritamente fora da amostra (expanding-window walk-forward): "
        f"**{eval_win['start']}** até **{eval_win['end']}** ({eval_win['n_months']} meses)."
    )

    rows = []
    for key, vals in metrics["models"].items():
        rows.append(
            {
                "Modelo": MODEL_DISPLAY_NAMES.get(key, key),
                "MAE (p.p.)": vals["mae"],
                "RMSE (p.p.)": vals["rmse"],
                "Acurácia Direcional (%)": round(vals["directional_accuracy"] * 100, 1),
                "Cobertura 80% (%)": round(vals["coverage_80"] * 100, 1),
                "Cobertura 90% (%)": round(vals["coverage_90"] * 100, 1),
                "Largura 80% (p.p.)": vals["avg_width_80"],
                "Campeão": "Sim" if key == metrics["champion_model"] else "",
            }
        )
    st.dataframe(
        pd.DataFrame(rows).sort_values("MAE (p.p.)"), use_container_width=True, hide_index=True
    )

    selected_models = st.multiselect(
        "Modelos para comparar no gráfico",
        options=list(metrics["models"].keys()),
        default=[metrics["champion_model"], "persistence_lag1", "lightgbm"]
        if metrics["champion_model"] != "lightgbm"
        else ["lightgbm", "ridge", "persistence_lag1"],
        format_func=lambda k: MODEL_DISPLAY_NAMES.get(k, k),
    )

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=backtest_df["ref_date"],
            y=backtest_df["target_ipca"],
            mode="lines+markers",
            name="IPCA Realizado",
            line={"color": "#111111", "width": 3},
        )
    )
    palette = {
        "ridge": "#1f77b4",
        "lightgbm": "#ff7f0e",
        "persistence_lag1": "#7f7f7f",
        "seasonal_lag12": "#9467bd",
    }
    for m in selected_models:
        fig.add_trace(
            go.Scatter(
                x=backtest_df["ref_date"],
                y=backtest_df[f"pred_{m}"],
                mode="lines",
                name=MODEL_DISPLAY_NAMES.get(m, m),
                line={"color": palette.get(m, "#2ca02c"), "width": 2},
            )
        )
    fig.update_layout(
        title="Realizado vs. Previsto — Walk-Forward (Últimos 36 Meses)",
        xaxis_title="Mês",
        yaxis_title="IPCA Mensal (%)",
        hovermode="x unified",
        height=430,
    )
    st.plotly_chart(fig, use_container_width=True)


def render_conformal_tab(metrics: dict, backtest_df: pd.DataFrame) -> None:
    model_key = st.selectbox(
        "Modelo para diagnóstico conformal",
        options=list(metrics["models"].keys()),
        index=list(metrics["models"].keys()).index(metrics["champion_model"]),
        format_func=lambda k: MODEL_DISPLAY_NAMES.get(k, k),
    )
    m_stats = metrics["models"][model_key]
    c1, c2, c3 = st.columns(3)
    c1.metric(
        "Cobertura Empírica 80%",
        f"{m_stats['coverage_80'] * 100:.1f}%",
        "Alvo: 80.0%",
        delta_color="off",
    )
    c2.metric(
        "Cobertura Empírica 90%",
        f"{m_stats['coverage_90'] * 100:.1f}%",
        "Alvo: 90.0%",
        delta_color="off",
    )
    c3.metric(
        "Largura Média 80% / 90%",
        f"{m_stats['avg_width_80']:.2f} / {m_stats['avg_width_90']:.2f} p.p.",
    )

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=backtest_df["ref_date"],
            y=backtest_df[f"upper90_{model_key}"],
            mode="lines",
            line={"width": 0},
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=backtest_df["ref_date"],
            y=backtest_df[f"lower90_{model_key}"],
            mode="lines",
            fill="tonexty",
            fillcolor="rgba(31, 119, 180, 0.15)",
            line={"width": 0},
            name="Banda Conformal 90%",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=backtest_df["ref_date"],
            y=backtest_df[f"upper80_{model_key}"],
            mode="lines",
            line={"width": 0},
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=backtest_df["ref_date"],
            y=backtest_df[f"lower80_{model_key}"],
            mode="lines",
            fill="tonexty",
            fillcolor="rgba(31, 119, 180, 0.30)",
            line={"width": 0},
            name="Banda Conformal 80%",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=backtest_df["ref_date"],
            y=backtest_df[f"pred_{model_key}"],
            mode="lines",
            name="Previsão Pontual",
            line={"color": "#1f77b4", "width": 2},
        )
    )
    fig.add_trace(
        go.Scatter(
            x=backtest_df["ref_date"],
            y=backtest_df["target_ipca"],
            mode="markers",
            name="IPCA Realizado",
            marker={"color": "#111111", "size": 7},
        )
    )
    display_name = MODEL_DISPLAY_NAMES.get(model_key, model_key)
    fig.update_layout(
        title=f"Bandas Conformais Fora da Amostra — {display_name}",
        xaxis_title="Mês",
        yaxis_title="IPCA Mensal (%)",
        hovermode="x unified",
        height=420,
    )
    st.plotly_chart(fig, use_container_width=True)

    err_fig = go.Figure(
        go.Bar(
            x=backtest_df["ref_date"],
            y=backtest_df[f"err_{model_key}"],
            marker_color=[
                "#d62728" if e > 0 else "#2ca02c" for e in backtest_df[f"err_{model_key}"]
            ],
            name="Resíduo (Real - Previsto)",
        )
    )
    err_fig.update_layout(
        title="Resíduos Mensais (Realizado - Previsto, em p.p.)",
        xaxis_title="Mês",
        yaxis_title="Erro (p.p.)",
        height=300,
    )
    st.plotly_chart(err_fig, use_container_width=True)


def render_sql_explorer_tab(db_path: Path | None = None) -> None:
    st.caption(
        "Consulte diretamente o banco analítico **DuckDB** (`data/processed/macro.duckdb`) "
        "em modo somente leitura. Tabelas disponíveis: `raw_bcb_series`, "
        "`clean_macro_monthly`, `macro_feature_mart`, `macro_summary_yearly`."
    )
    preset = st.selectbox("Consultas prontas", options=list(PRESET_QUERIES.keys()))
    query = st.text_area("SQL (somente SELECT / WITH)", value=PRESET_QUERIES[preset], height=140)
    try:
        res_df = run_readonly_sql(query, db_path=db_path)
        st.dataframe(res_df, use_container_width=True)
        st.caption(f"{len(res_df)} linhas retornadas.")
    except Exception as exc:
        st.error(f"Erro ao executar consulta SQL: {exc}")


def main() -> None:
    st.title("Monitor Macroeconômico Brasileiro & Nowcasting do IPCA")
    st.markdown(
        "Pipeline reprodutível com séries oficiais do **Banco Central do Brasil (BCB SGS)**, "
        "feature mart temporal em **DuckDB SQL**, backtest **walk-forward** de 36 meses e "
        "**intervalos de previsão conformais**."
    )

    artifacts_dir = get_artifacts_dir()
    db_path = get_duckdb_path()
    loaded = load_artifacts(
        metrics_path=artifacts_dir / METRICS_JSON_PATH.name,
        forecast_path=artifacts_dir / LATEST_FORECAST_JSON_PATH.name,
        backtest_path=artifacts_dir / BACKTEST_PARQUET_PATH.name,
    )
    if loaded is None or not db_path.exists():
        st.warning(
            "Artefatos ou banco DuckDB ainda não gerados. Execute `uv run macro-data` e "
            "`uv run macro-train` antes de abrir o painel."
        )
        return

    metrics, forecast, backtest_df = loaded
    clean_df = run_readonly_sql(
        "SELECT * FROM clean_macro_monthly ORDER BY ref_date", db_path=db_path
    )
    clean_df["ref_date"] = pd.to_datetime(clean_df["ref_date"])

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "Panorama Macro & Nowcast",
            "Backtest Walk-Forward Comparativo",
            "Erros & Cobertura Conformal",
            "Explorador SQL (DuckDB)",
        ]
    )

    with tab1:
        render_panorama_tab(metrics, forecast, clean_df)
    with tab2:
        render_backtest_tab(metrics, backtest_df)
    with tab3:
        render_conformal_tab(metrics, backtest_df)
    with tab4:
        render_sql_explorer_tab(db_path=db_path)


if __name__ == "__main__":
    main()
