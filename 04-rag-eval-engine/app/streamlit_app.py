"""Streamlit UI: busca com citações, benchmark, auditoria por query e explorador SQL."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rag_eval_engine import config  # noqa: E402
from rag_eval_engine.corpus import connect  # noqa: E402
from rag_eval_engine.retrieval import STRATEGIES, RagEngine  # noqa: E402
from rag_eval_engine.synthesis import answer_query, get_synthesizer  # noqa: E402

st.set_page_config(page_title="RAG Eval Engine", layout="wide")
st.title("RAG Eval Engine — busca híbrida com citações verificáveis")


@st.cache_resource
def load_engine(db: str) -> RagEngine:
    return RagEngine.from_db(Path(db))


def load_report() -> dict | None:
    p = config.report_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


db = config.db_path()
if not db.exists():
    st.warning("Índice não encontrado. Execute `uv run rag-ingest` e `uv run rag-eval`.")
    st.stop()

engine = load_engine(str(db))
report = load_report()
tab1, tab2, tab3, tab4 = st.tabs(
    [
        "Busca & Resposta",
        "Benchmark de Eval",
        "Auditoria & Abstenção",
        "Explorador do Corpus",
    ]
)

with tab1:
    st.caption(f"Embedder denso: `{engine.embedder_name}`")
    query = st.text_input("Pergunta", "Which paper discusses retrieval augmented generation?")
    top_k = st.slider("top_k", 1, 10, 5)
    if query.strip():
        synth = get_synthesizer()
        cols = st.columns(len(STRATEGIES))
        for col, strat in zip(cols, STRATEGIES, strict=True):
            hits = engine.search(query, strat, top_k)
            ans, ver = answer_query(query, hits, synth)
            with col:
                st.subheader(strat)
                if ans.abstained:
                    st.error(ans.text)
                else:
                    st.markdown(ans.text)
                st.caption(
                    f"relevância={ans.relevance:.2f} · fidelidade="
                    f"{ver['faithfulness_score']:.2f} · precisão de citação="
                    f"{ver['citation_precision']:.2f}"
                )
                with st.expander("Chunks recuperados"):
                    for h in hits:
                        st.markdown(f"**{h.chunk.chunk_id}** ({h.score:.3f}) — {h.chunk.title}")
                        st.write(h.chunk.text)

with tab2:
    if report is None:
        st.info("Execute `uv run rag-eval` para gerar o relatório.")
    else:
        st.caption(
            f"Embedder: `{report['embedder_backend']}` · {report['corpus']['n_documents']} papers "
            f"· {report['golden']['n_queries']} queries"
        )
        mdf = pd.DataFrame(report["metrics"]).T.reset_index(names="pipeline")
        st.dataframe(mdf)
        for metrics in (
            ["recall_at_5", "mrr_at_10", "ndcg_at_5", "faithfulness"],
            ["avg_latency_ms"],
        ):
            long = mdf.melt("pipeline", metrics, "metric", "value")
            fig = px.bar(long, x="metric", y="value", color="pipeline", barmode="group")
            st.plotly_chart(fig)

with tab3:
    pq = config.per_query_path()
    if pq.exists():
        df = pd.read_parquet(pq)
        pipe = st.selectbox("Pipeline", sorted(df["pipeline"].unique()))
        sub = df[df["pipeline"] == pipe]
        st.dataframe(
            sub[
                [
                    "qid",
                    "query",
                    "answerable",
                    "abstained",
                    "abstention_correct",
                    "recall_at_5",
                    "mrr_at_10",
                    "faithfulness",
                    "relevance",
                ]
            ]
        )
        failures = sub[(~sub["abstention_correct"]) | (sub["recall_at_5"] == 0)]
        st.write(f"Falhas (abstenção errada ou Recall@5 = 0): {len(failures)}")
        st.dataframe(failures[["qid", "query", "answerable", "abstained", "top_docs"]])
    else:
        st.info("per_query_eval.parquet ausente. Execute `uv run rag-eval`.")
    st.subheader("Teste de abstenção ao vivo")
    probe = st.text_input("Consulta fora do domínio", "What is the capital of Mongolia?")
    if probe.strip():
        hits = engine.search(probe, "hybrid_rrf_rerank", 5)
        ans, _ = answer_query(probe, hits, get_synthesizer())
        (st.error if ans.abstained else st.success)(
            f"{'ABSTEVE' if ans.abstained else 'RESPONDEU'} (relevância={ans.relevance:.2f}): "
            f"{ans.text}"
        )

with tab4:
    default_sql = (config.SQL_DIR / "03_corpus_summary.sql").read_text(encoding="utf-8")
    sql = st.text_area("SQL (somente leitura, tabelas: documents, chunks)", default_sql, height=220)
    if re.match(r"^\s*(select|with|describe|show)\b", sql, re.I) and ";" not in sql.strip(" ;\n"):
        try:
            con = connect(db)
            st.dataframe(con.execute(sql).df())
            con.close()
        except Exception as exc:  # noqa: BLE001
            st.error(f"Erro SQL: {exc}")
    else:
        st.warning("Apenas uma consulta SELECT/WITH/DESCRIBE é permitida.")
