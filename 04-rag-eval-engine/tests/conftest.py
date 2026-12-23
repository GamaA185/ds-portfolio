"""Fixtures herméticas: mini-corpus sintético indexado em DuckDB temporário."""

from __future__ import annotations

import json

import pytest

from rag_eval_engine.corpus import build_index

TOPICS = [
    (
        "Transformers for long sequence modeling",
        "cs.LG",
        "Transformers rely on self-attention to model long sequences. We introduce sparse attention "
        "patterns that reduce quadratic memory cost. Experiments on language modeling show lower "
        "perplexity with fewer parameters. The sparse attention kernel runs two times faster.",
    ),
    (
        "Gradient boosting for tabular data",
        "stat.ML",
        "Gradient boosting builds an ensemble of decision trees sequentially. We study regularization "
        "of tree ensembles on tabular benchmarks. Histogram based splits accelerate training on large "
        "tabular datasets. Our boosting variant outperforms random forests on most tasks.",
    ),
    (
        "Diffusion models for image synthesis",
        "cs.LG",
        "Diffusion models generate images by iteratively denoising gaussian noise. We propose a faster "
        "sampler for diffusion that needs fewer denoising steps. Image synthesis quality is measured "
        "with FID on standard benchmarks. The sampler reduces latency by an order of magnitude.",
    ),
    (
        "Reinforcement learning with offline data",
        "cs.LG",
        "Offline reinforcement learning learns policies from fixed datasets without environment "
        "interaction. We address distribution shift with conservative value estimates. Policies "
        "trained offline match online baselines on locomotion tasks. The conservative critic avoids "
        "overestimation of unseen actions.",
    ),
    (
        "Retrieval augmented generation for question answering",
        "cs.CL",
        "Retrieval augmented generation grounds language models on external documents. We combine "
        "dense retrieval with lexical matching for question answering. Hybrid retrieval improves "
        "recall of supporting passages. Grounded answers reduce hallucination in open domain "
        "question answering.",
    ),
    (
        "Graph neural networks for molecules",
        "cs.LG",
        "Graph neural networks learn representations of molecular graphs. We propose message passing "
        "layers that respect chemical bond types. Molecular property prediction improves on several "
        "benchmarks. Pretraining on unlabeled molecules gives further gains.",
    ),
]


@pytest.fixture(scope="session")
def records():
    return [
        {
            "arxiv_id": f"2501.{i:05d}",
            "title": title,
            "authors": ["A. Author", "B. Author"],
            "published": f"2025-01-{i + 1:02d}T00:00:00Z",
            "primary_category": cat,
            "summary": summary,
        }
        for i, (title, cat, summary) in enumerate(TOPICS)
    ]


@pytest.fixture(scope="session")
def db_file(tmp_path_factory, records):
    return build_index(records, tmp_path_factory.mktemp("idx") / "rag_index.duckdb")


@pytest.fixture(scope="session")
def report_file(tmp_path_factory):
    p = tmp_path_factory.mktemp("rep") / "eval_report.json"
    p.write_text(
        json.dumps(
            {
                "embedder_backend": "lsa-test",
                "corpus": {"n_documents": 6, "n_chunks": 12},
                "golden": {"n_queries": 2},
                "metrics": {
                    "bm25_only": {
                        "recall_at_5": 1.0,
                        "mrr_at_10": 1.0,
                        "ndcg_at_5": 1.0,
                        "faithfulness": 1.0,
                        "avg_latency_ms": 1.0,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    return p
