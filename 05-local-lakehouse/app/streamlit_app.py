"""Interactive Streamlit Console for the Local Open-Source Lakehouse."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from local_lakehouse.config import (
    get_artifacts_dir,
    get_db_path,
    get_lakehouse_dir,
)

st.set_page_config(
    page_title="Lakehouse Local | NYC TLC (DuckDB + Polars)",
    page_icon="🏛️",
    layout="wide",
)

ALLOWED_SQL_PREFIX = re.compile(r"^\s*(SELECT|WITH|DESCRIBE|SHOW)\b", re.IGNORECASE)
FORBIDDEN_SQL_TOKENS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|COPY|ATTACH|DETACH|EXPORT|IMPORT|CALL|PRAGMA)\b",
    re.IGNORECASE,
)


@st.cache_data(show_spinner=False)
def load_json(path_str: str) -> dict[str, Any] | None:
    path = Path(path_str)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def load_parquet(path_str: str) -> pd.DataFrame | None:
    path = Path(path_str)
    if not path.exists():
        return None
    return pd.read_parquet(path)


def run_readonly_sql(db_path: Path, query: str) -> pd.DataFrame:
    if not ALLOWED_SQL_PREFIX.match(query) or FORBIDDEN_SQL_TOKENS.search(query):
        raise ValueError(
            "Apenas consultas somente leitura (SELECT / WITH / DESCRIBE / SHOW) são permitidas."
        )
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        return con.execute(query).df()
    finally:
        con.close()


def main() -> None:
    st.title("🏛️ Lakehouse Open-Source Local — NYC TLC Yellow Taxi")
    st.caption(
        "Arquitetura Medallion (Bronze / Silver / Gold) • DuckDB + Polars • "
        "Contratos de Qualidade YAML • Linhagem DAG"
    )

    lakehouse_dir = get_lakehouse_dir()
    artifacts_dir = get_artifacts_dir()
    db_path = get_db_path()

    gold_dir = lakehouse_dir / "gold"
    daily_df = load_parquet(str(gold_dir / "mart_daily_kpis.parquet"))
    hourly_df = load_parquet(str(gold_dir / "mart_hourly_demand.parquet"))
    corridors_df = load_parquet(str(gold_dir / "mart_zone_corridors.parquet"))
    lineage = load_json(str(artifacts_dir / "lineage.json"))
    quality = load_json(str(artifacts_dir / "quality_report.json"))
    metrics = load_json(str(artifacts_dir / "lakehouse_metrics.json"))

    if daily_df is None or hourly_df is None or corridors_df is None:
        st.warning(
            "As tabelas Gold ainda não foram materializadas. Execute "
            "`uv run lakehouse-ingest` seguido de `uv run lakehouse-run` para popular o Lakehouse."
        )
        return

    with st.sidebar:
        st.header("Resumo do Lakehouse")
        if metrics:
            ds = metrics["dataset"]
            st.metric("Linhas Bronze", f"{ds['bronze_rows']:,}")
            st.metric("Silver Válidas", f"{ds['silver_valid_rows']:,}")
            st.metric(
                "Quarentena",
                f"{ds['silver_quarantine_rows']:,}",
                delta=f"{ds['quarantine_rate'] * 100:.2f}% do Bronze",
                delta_color="off",
            )
            st.metric("Receita Total (Gold)", f"US$ {ds['total_revenue_usd']:,.2f}")
        if quality:
            status_label = "✅ PASS" if quality["status"] == "PASS" else "❌ FAIL"
            st.markdown(f"**Contrato de Qualidade:** {status_label}")
            st.caption(f"{quality['passed_checks']}/{quality['total_checks']} regras aprovadas")
        st.divider()
        st.caption(f"Artefatos em `{artifacts_dir.name}/` • Gold em `data/lakehouse/gold/`")

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📈 KPIs Diários & Demanda Horária (Gold)",
            "🚕 Corredores Origem-Destino & Zonas NYC",
            "🛡️ Qualidade de Dados, Quarentena & Linhagem DAG",
            "⚡ Benchmark DuckDB vs. Polars & Explorador SQL",
        ]
    )

    # ------------------------------------------------------------------
    # TAB 1: KPIs Diários & Demanda Horária (Gold)
    # ------------------------------------------------------------------
    with tab1:
        st.subheader("KPIs Diários, Baseline Móvel de 7 Dias e Anomalias")
        total_trips = int(daily_df["trip_count"].sum())
        total_rev = float(daily_df["total_revenue"].sum())
        avg_fare = float(daily_df["avg_fare"].mean())
        avg_tip = float(daily_df["avg_tip_pct"].mean()) * 100.0
        anomalies_count = int(daily_df["is_anomaly"].sum())

        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Corridas Válidas", f"{total_trips:,}")
        c2.metric("Receita Total", f"US$ {total_rev:,.0f}")
        c3.metric("Tarifa Média", f"US$ {avg_fare:.2f}")
        c4.metric("Gorjeta Média", f"{avg_tip:.1f}%")
        c5.metric("Dias Anômalos (|z| ≥ 2)", f"{anomalies_count}")

        fig_daily = go.Figure()
        fig_daily.add_trace(
            go.Scatter(
                x=daily_df["pickup_date"],
                y=daily_df["total_revenue"],
                mode="lines+markers",
                name="Receita Diária (US$)",
            )
        )
        fig_daily.add_trace(
            go.Scatter(
                x=daily_df["pickup_date"],
                y=daily_df["rolling_7d_revenue_avg"],
                mode="lines",
                line={"dash": "dash"},
                name="Baseline Móvel 7d (US$)",
            )
        )
        anomalies_df = daily_df[daily_df["is_anomaly"]]
        if not anomalies_df.empty:
            fig_daily.add_trace(
                go.Scatter(
                    x=anomalies_df["pickup_date"],
                    y=anomalies_df["total_revenue"],
                    mode="markers",
                    marker={"size": 12, "symbol": "diamond", "color": "crimson"},
                    name="Anomalia (|z| ≥ 2.0)",
                )
            )
        fig_daily.update_layout(
            title="Receita Diária vs. Baseline Móvel de 7 Dias",
            xaxis_title="Data de Embarque",
            yaxis_title="Receita (US$)",
            height=420,
        )
        st.plotly_chart(fig_daily, use_container_width=True)

        st.subheader("Demanda Horária por Borough (Dias Úteis vs. Fim de Semana)")
        boroughs = sorted(hourly_df["pickup_borough"].dropna().unique().tolist())
        selected_boroughs = st.multiselect(
            "Filtrar Borough de Embarque",
            options=boroughs,
            default=boroughs[:3] if len(boroughs) > 3 else boroughs,
        )
        filtered_hourly = hourly_df[hourly_df["pickup_borough"].isin(selected_boroughs)].copy()
        filtered_hourly["tipo_dia"] = filtered_hourly["is_weekend"].map(
            {True: "Fim de Semana", False: "Dia Útil"}
        )

        if not filtered_hourly.empty:
            fig_hourly = px.line(
                filtered_hourly,
                x="pickup_hour",
                y="trip_count",
                color="pickup_borough",
                line_dash="tipo_dia",
                markers=True,
                title="Volume de Corridas por Hora do Dia",
                labels={
                    "pickup_hour": "Hora do Dia (0–23h)",
                    "trip_count": "Corridas",
                    "pickup_borough": "Borough",
                    "tipo_dia": "Tipo de Dia",
                },
            )
            fig_hourly.update_layout(height=420)
            st.plotly_chart(fig_hourly, use_container_width=True)

    # ------------------------------------------------------------------
    # TAB 2: Corredores Origem-Destino & Zonas NYC
    # ------------------------------------------------------------------
    with tab2:
        st.subheader("Principais Corredores Origem → Destino (Gold)")
        col_f1, col_f2, col_f3 = st.columns(3)
        pu_options = ["Todos"] + sorted(corridors_df["pickup_borough"].dropna().unique().tolist())
        chosen_pu = col_f1.selectbox("Borough de Origem", options=pu_options)
        only_airport = col_f2.checkbox("Somente corredores de aeroporto", value=False)
        top_n = col_f3.slider("Top N corredores", min_value=5, max_value=50, value=15, step=5)

        corr_view = corridors_df.copy()
        if chosen_pu != "Todos":
            corr_view = corr_view[corr_view["pickup_borough"] == chosen_pu]
        if only_airport:
            corr_view = corr_view[corr_view["is_airport_corridor"]]
        corr_top = corr_view.head(top_n).copy()
        corr_top["corridor"] = corr_top["pickup_zone"] + " → " + corr_top["dropoff_zone"]

        if not corr_top.empty:
            fig_corr = px.bar(
                corr_top.iloc[::-1],
                x="trip_count",
                y="corridor",
                color="avg_fare",
                orientation="h",
                title=f"Top {len(corr_top)} Corredores por Volume de Corridas",
                labels={
                    "trip_count": "Corridas",
                    "corridor": "Corredor Origem → Destino",
                    "avg_fare": "Tarifa Média (US$)",
                },
            )
            fig_corr.update_layout(height=500)
            st.plotly_chart(fig_corr, use_container_width=True)

            st.dataframe(
                corr_top[
                    [
                        "pickup_borough",
                        "pickup_zone",
                        "dropoff_borough",
                        "dropoff_zone",
                        "trip_count",
                        "total_revenue",
                        "avg_fare",
                        "avg_speed_mph",
                        "avg_duration_min",
                        "is_airport_corridor",
                    ]
                ],
                use_container_width=True,
                hide_index=True,
            )

    # ------------------------------------------------------------------
    # TAB 3: Qualidade de Dados, Quarentena & Linhagem DAG
    # ------------------------------------------------------------------
    with tab3:
        st.subheader("Conservação Exata de Linhas (Bronze = Silver Válidos + Quarentena)")
        if quality and quality.get("row_conservation"):
            rc = quality["row_conservation"]
            q1, q2, q3, q4 = st.columns(4)
            q1.metric("Bronze (stg_yellow_trips)", f"{rc['bronze_rows']:,}")
            q2.metric("Silver Válidos", f"{rc['valid_rows']:,}")
            q3.metric("Silver Quarentena", f"{rc['quarantine_rows']:,}")
            q4.metric(
                "Diferença (Conservação)",
                f"{rc['difference']}",
                delta="EXATA" if rc["conserved"] else "DIVERGENTE",
                delta_color="normal" if rc["conserved"] else "inverse",
            )

            qb = pd.DataFrame(quality.get("quarantine_breakdown", []))
            if not qb.empty:
                fig_q = px.bar(
                    qb,
                    x="rejection_reason",
                    y="row_count",
                    text="row_count",
                    title="Motivos de Rejeição na Quarentena (int_quarantine_trips)",
                    labels={
                        "rejection_reason": "Motivo de Rejeição",
                        "row_count": "Linhas Rejeitadas",
                    },
                )
                fig_q.update_layout(height=360)
                st.plotly_chart(fig_q, use_container_width=True)

            st.subheader("Resultado do Contrato de Qualidade (`contracts/quality_rules.yaml`)")
            checks_df = pd.DataFrame(quality.get("checks", []))
            if not checks_df.empty:
                st.dataframe(checks_df, use_container_width=True, hide_index=True)

        if lineage:
            st.subheader("Linhagem & Tempos de Execução do DAG Medallion")
            nodes_df = pd.DataFrame(lineage.get("nodes", []))
            if not nodes_df.empty:
                st.dataframe(
                    nodes_df[["layer", "name", "row_count", "duration_ms", "sql_path"]],
                    use_container_width=True,
                    hide_index=True,
                )
                fig_lin = px.bar(
                    nodes_df,
                    x="name",
                    y="duration_ms",
                    color="layer",
                    title=(
                        "Tempo de Materialização por Modelo "
                        f"(Total: {lineage['total_duration_ms']:.1f} ms)"
                    ),
                    labels={"name": "Modelo SQL", "duration_ms": "Duração (ms)", "layer": "Camada"},
                )
                fig_lin.update_layout(height=340)
                st.plotly_chart(fig_lin, use_container_width=True)

    # ------------------------------------------------------------------
    # TAB 4: Benchmark DuckDB vs. Polars & Explorador SQL
    # ------------------------------------------------------------------
    with tab4:
        st.subheader("Benchmark Analítico: DuckDB SQL vs. Polars LazyFrame")
        if metrics and "benchmark" in metrics:
            bm = metrics["benchmark"]
            dk = bm["engines"]["duckdb"]
            pl_m = bm["engines"]["polars"]

            b1, b2, b3, b4 = st.columns(4)
            b1.metric("Linhas Processadas", f"{bm['rows_processed']:,}")
            b2.metric(
                "DuckDB (média 3 runs)",
                f"{dk['avg_ms']:.2f} ms",
                delta=f"{dk['throughput_rows_per_sec']:,.0f} rows/s",
                delta_color="off",
            )
            b3.metric(
                "Polars (média 3 runs)",
                f"{pl_m['avg_ms']:.2f} ms",
                delta=f"{pl_m['throughput_rows_per_sec']:,.0f} rows/s",
                delta_color="off",
            )
            b4.metric("Mais Rápido", f"{bm['faster_engine']} ({bm['speedup_ratio']}x)")

            bench_df = pd.DataFrame(
                [
                    {
                        "Engine": "DuckDB SQL",
                        "Latência Média (ms)": dk["avg_ms"],
                        "Throughput (rows/s)": dk["throughput_rows_per_sec"],
                    },
                    {
                        "Engine": "Polars LazyFrame",
                        "Latência Média (ms)": pl_m["avg_ms"],
                        "Throughput (rows/s)": pl_m["throughput_rows_per_sec"],
                    },
                ]
            )
            col_b1, col_b2 = st.columns(2)
            col_b1.plotly_chart(
                px.bar(
                    bench_df,
                    x="Engine",
                    y="Latência Média (ms)",
                    color="Engine",
                    text="Latência Média (ms)",
                    title="Latência Média (menor é melhor)",
                ),
                use_container_width=True,
            )
            col_b2.plotly_chart(
                px.bar(
                    bench_df,
                    x="Engine",
                    y="Throughput (rows/s)",
                    color="Engine",
                    text="Throughput (rows/s)",
                    title="Throughput em Linhas/Segundo (maior é melhor)",
                ),
                use_container_width=True,
            )

        st.subheader("Explorador SQL Somente Leitura (DuckDB)")
        presets = {
            "Top 10 Corredores (Gold)": (
                "SELECT pickup_zone, dropoff_zone, trip_count, avg_fare, avg_speed_mph\n"
                "FROM mart_zone_corridors\n"
                "ORDER BY trip_count DESC\n"
                "LIMIT 10"
            ),
            "Motivos de Quarentena (Silver)": (
                "SELECT rejection_reason, COUNT(*) AS rows\n"
                "FROM int_quarantine_trips\n"
                "GROUP BY rejection_reason\n"
                "ORDER BY rows DESC"
            ),
            "Histórico de Ingestão Idempotente (_pipeline_runs)": (
                "SELECT dataset, row_count, status,\n"
                "       LEFT(file_sha256, 12) AS sha256_prefix, ingested_at\n"
                "FROM _pipeline_runs\n"
                "ORDER BY ingested_at DESC"
            ),
        }
        preset_name = st.selectbox("Consultas de exemplo", options=list(presets.keys()))
        sql_query = st.text_area(
            "Consulta SQL (somente leitura)", value=presets[preset_name], height=130
        )

        if st.button("Executar SQL", type="primary"):
            if not db_path.exists():
                st.error(f"Banco DuckDB não encontrado em `{db_path}`.")
            else:
                try:
                    res_df = run_readonly_sql(db_path, sql_query)
                    st.dataframe(res_df, use_container_width=True, hide_index=True)
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Erro na consulta SQL: {exc}")


if __name__ == "__main__":
    main()
