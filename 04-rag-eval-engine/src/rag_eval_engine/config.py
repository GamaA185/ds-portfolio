"""Caminhos do projeto (sobrescrevíveis por variáveis de ambiente)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT / "sql"


def _path(env: str, default: Path) -> Path:
    return Path(os.environ.get(env, default))


def raw_path() -> Path:
    return _path("RAG_RAW_PATH", ROOT / "data" / "raw" / "arxiv_papers.jsonl")


def db_path() -> Path:
    return _path("RAG_DB_PATH", ROOT / "data" / "processed" / "rag_index.duckdb")


def golden_path() -> Path:
    return _path("RAG_GOLDEN_PATH", ROOT / "data" / "processed" / "golden_eval.json")


def report_path() -> Path:
    return _path("RAG_REPORT_PATH", ROOT / "artifacts" / "eval_report.json")


def per_query_path() -> Path:
    return _path("RAG_PER_QUERY_PATH", ROOT / "artifacts" / "per_query_eval.parquet")


def dense_index_path() -> Path:
    return _path("RAG_DENSE_INDEX_PATH", ROOT / "artifacts" / "dense_index.npz")
