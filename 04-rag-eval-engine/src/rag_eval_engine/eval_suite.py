"""Suite de avaliação automatizada: golden benchmark, métricas IR/RAG e relatório."""

from __future__ import annotations

import argparse
import json
import math
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from rag_eval_engine import config
from rag_eval_engine.corpus import Chunk, load_chunks
from rag_eval_engine.retrieval import RagEngine
from rag_eval_engine.synthesis import ExtractiveSynthesizer, answer_query
from rag_eval_engine.text import content_terms, stem_map

PIPELINES = {
    "bm25_only": "bm25",
    "dense_only": "dense",
    "hybrid_rrf": "hybrid_rrf",
    "hybrid_rrf_rerank": "hybrid_rrf_rerank",
}
RETRIEVAL_DEPTH = 10  # chunks recuperados por consulta; viram ranking de documentos deduplicado
ANSWER_CONTEXT = 5  # chunks passados ao sintetizador

OUT_OF_DOMAIN = [
    "What is the best recipe for chocolate brownies?",
    "Quem ganhou a Copa do Mundo de futebol em 2014?",
    "How do I renew my passport in Brazil?",
    "What is the capital of Mongolia?",
    "Qual a previsão do tempo para amanhã em São Paulo?",
    "Which exercises help relieve lower back pain?",
    "How to teach a puppy to sit?",
    "What are the common symptoms of the flu?",
    "Quanto custa um apartamento de dois quartos em Lisboa?",
    "Who composed The Four Seasons violin concertos?",
    "How do I change a flat bicycle tire?",
    "Who won the cricket world cup final?",
]


# --------------------------------------------------------------------------- métricas
def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return float(any(item in relevant for item in ranked[:k]))


def reciprocal_rank(ranked: list[str], relevant: set[str], k: int = 10) -> float:
    for i, item in enumerate(ranked[:k], start=1):
        if item in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: set[str], k: int = 5) -> float:
    dcg = sum(1.0 / math.log2(i + 1) for i, x in enumerate(ranked[:k], start=1) if x in relevant)
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(relevant), k) + 1))
    return dcg / ideal if ideal else 0.0


def dedupe_docs(hits) -> list[str]:
    return list(dict.fromkeys(h.chunk.arxiv_id for h in hits))


# --------------------------------------------------------------------------- golden set
def build_golden(chunks: list[Chunk], n_answerable: int = 36) -> dict:
    """Constrói consultas determinísticas a partir de termos do corpus real.

    Para cada paper selecionado (espaçamento uniforme) escolhe um chunk e extrai termos de
    conteúdo que NÃO aparecem no título. Dois estilos alternados:
    - `rare`: 5 termos de maior TF-IDF (consulta específica);
    - `ambiguous`: 3 termos de frequência média (2..10% dos docs) — mais difícil, pois os termos
      também aparecem em outros papers.
    Nenhum chunk_id é escrito na consulta.
    """
    docs: dict[str, list[Chunk]] = {}
    for c in chunks:
        docs.setdefault(c.arxiv_id, []).append(c)
    ids = sorted(docs)
    n_docs = len(ids)
    df: dict[str, int] = {}
    for did in ids:
        for t in set().union(*(content_terms(c.text) for c in docs[did])):
            df[t] = df.get(t, 0) + 1
    n_sel = min(n_answerable, n_docs)
    selected = [ids[int(i * n_docs / n_sel)] for i in range(n_sel)]
    max_mid = max(4, int(0.10 * n_docs))
    queries = []
    for i, did in enumerate(selected):
        doc_chunks = docs[did]
        chunk = doc_chunks[i % len(doc_chunks)]
        title_terms = content_terms(chunk.title)
        smap = {
            t: s
            for t, s in stem_map(chunk.text).items()
            if t not in title_terms and len(t) >= 5 and not t.isdigit()
        }
        tf = {t: chunk.text.lower().count(s) for t, s in smap.items()}
        style = ["rare", "ambiguous", "ambiguous_short"][i % 3]
        if style != "rare":
            mid = sorted(
                (t for t in smap if 3 <= df.get(t, 1) <= max_mid),
                key=lambda t: (-df[t], -tf[t], t),
            )
            n_terms = 3 if style == "ambiguous" else 2
            if len(mid) >= n_terms:
                terms = [smap[t] for t in mid[:n_terms]]
                query = f"Find work related to {' and '.join(terms)}."
            else:
                style = "rare"
        if style == "rare":
            ranked = sorted(smap, key=lambda t: (-(tf[t] * math.log(n_docs / df.get(t, 1))), t))
            terms = [smap[t] for t in ranked[:4]]
            query = f"Which paper discusses {', '.join(terms[:-1])} and {terms[-1]}?"
        queries.append(
            {
                "qid": f"A{i + 1:02d}",
                "query": query,
                "answerable": True,
                "style": style,
                "relevant_arxiv_ids": [did],
                "gold_chunk_id": chunk.chunk_id,
            }
        )
    for j, q in enumerate(OUT_OF_DOMAIN):
        queries.append(
            {
                "qid": f"U{j + 1:02d}",
                "query": q,
                "answerable": False,
                "style": "out_of_domain",
                "relevant_arxiv_ids": [],
                "gold_chunk_id": None,
            }
        )
    return {
        "description": "Golden QA derivado do corpus arXiv; relevância por documento.",
        "n_answerable": n_sel,
        "n_unanswerable": len(OUT_OF_DOMAIN),
        "queries": queries,
    }


# --------------------------------------------------------------------------- execução
def evaluate_query(engine: RagEngine, item: dict, strategy: str, synth) -> dict:
    t0 = time.perf_counter()
    hits = engine.search(item["query"], strategy, RETRIEVAL_DEPTH)
    t1 = time.perf_counter()
    ans, ver = answer_query(item["query"], hits[:ANSWER_CONTEXT], synth)
    t2 = time.perf_counter()
    ranked = dedupe_docs(hits)
    rel = set(item["relevant_arxiv_ids"])
    cited_docs = {c.split("#")[0] for c in ans.citations}
    answerable = item["answerable"]
    return {
        "qid": item["qid"],
        "query": item["query"],
        "style": item["style"],
        "answerable": answerable,
        "strategy": strategy,
        "top_docs": ranked[:5],
        "recall_at_1": recall_at_k(ranked, rel, 1) if answerable else None,
        "recall_at_5": recall_at_k(ranked, rel, 5) if answerable else None,
        "mrr_at_10": reciprocal_rank(ranked, rel, 10) if answerable else None,
        "ndcg_at_5": ndcg_at_k(ranked, rel, 5) if answerable else None,
        "retrieval_latency_ms": (t1 - t0) * 1000,
        "e2e_latency_ms": (t2 - t0) * 1000,
        "relevance": ans.relevance,
        "abstained": ans.abstained,
        "abstention_correct": ans.abstained == (not answerable),
        "faithfulness": ver["faithfulness_score"] if not ans.abstained else None,
        "citation_precision": ver["citation_precision"] if not ans.abstained else None,
        "citation_coverage": ver["citation_coverage"] if not ans.abstained else None,
        "cites_gold_doc": (bool(cited_docs & rel) if answerable and not ans.abstained else None),
        "answer": ans.text,
    }


def _mean(series: pd.Series) -> float:
    s = series.dropna().astype(float)
    return round(float(s.mean()), 4) if len(s) else 0.0


def summarize(df: pd.DataFrame) -> dict:
    ans = df[df["answerable"]]
    answered = df[~df["abstained"]]
    return {
        "recall_at_1": _mean(ans["recall_at_1"]),
        "recall_at_5": _mean(ans["recall_at_5"]),
        "mrr_at_10": _mean(ans["mrr_at_10"]),
        "ndcg_at_5": _mean(ans["ndcg_at_5"]),
        "avg_latency_ms": _mean(df["retrieval_latency_ms"]),
        "avg_e2e_latency_ms": _mean(df["e2e_latency_ms"]),
        "faithfulness": _mean(answered["faithfulness"]),
        "citation_precision": _mean(answered["citation_precision"]),
        "citation_coverage": _mean(answered["citation_coverage"]),
        "cites_gold_doc_rate": _mean(ans["cites_gold_doc"]),
        "abstention_accuracy": round(float(df["abstention_correct"].mean()), 4),
        "false_abstention_rate": round(float(ans["abstained"].mean()), 4),
        "false_answer_rate": round(float((~df[~df["answerable"]]["abstained"]).mean()), 4),
    }


def run_eval(
    engine: RagEngine,
    golden: dict,
    warmup: bool = True,
) -> tuple[dict, pd.DataFrame]:
    synth = ExtractiveSynthesizer()
    rows = []
    if warmup:  # evita viés de primeira chamada na latência
        for strat in PIPELINES.values():
            evaluate_query(engine, golden["queries"][0], strat, synth)
    for name, strat in PIPELINES.items():
        for item in golden["queries"]:
            row = evaluate_query(engine, item, strat, synth)
            row["pipeline"] = name
            rows.append(row)
    df = pd.DataFrame(rows)
    df["top_docs"] = df["top_docs"].apply(json.dumps)
    metrics = {name: summarize(df[df["pipeline"] == name]) for name in PIPELINES}
    return metrics, df


def main() -> None:
    parser = argparse.ArgumentParser(description="Executa a suite de eval do rag_eval_engine.")
    parser.add_argument("--rebuild-golden", action="store_true", help="Regenera golden_eval.json")
    args = parser.parse_args()

    chunks = load_chunks(config.db_path())
    engine = RagEngine(chunks)
    gpath = config.golden_path()
    if args.rebuild_golden or not gpath.exists():
        golden = build_golden(chunks)
        gpath.parent.mkdir(parents=True, exist_ok=True)
        gpath.write_text(json.dumps(golden, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        golden = json.loads(Path(gpath).read_text(encoding="utf-8"))

    metrics, df = run_eval(engine, golden)
    n_docs = len({c.arxiv_id for c in chunks})
    report = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "embedder_backend": engine.embedder_name,
        "synthesizer": "extractive (determinístico, sem API key)",
        "corpus": {
            "source": "arXiv API (cs.LG, cs.CL, stat.ML)",
            "n_documents": n_docs,
            "n_chunks": len(chunks),
        },
        "golden": {
            "n_queries": len(golden["queries"]),
            "n_answerable": golden["n_answerable"],
            "n_unanswerable": golden["n_unanswerable"],
        },
        "config": {
            "bm25": {"k1": 1.5, "b": 0.75},
            "rrf_k": 60,
            "rerank_pool": 20,
            "retrieval_depth": RETRIEVAL_DEPTH,
            "abstain_threshold": ExtractiveSynthesizer().threshold,
        },
        "metrics": metrics,
    }
    rpath = config.report_path()
    rpath.parent.mkdir(parents=True, exist_ok=True)
    rpath.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    ppath = config.per_query_path()
    df.to_parquet(ppath, index=False)
    engine.dense.save(config.dense_index_path())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Relatório: {rpath}\nPer-query: {ppath}")


if __name__ == "__main__":
    main()
