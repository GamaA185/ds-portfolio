"""Ingestão: coleta arXiv (API Atom oficial), chunking e índice DuckDB."""

from __future__ import annotations

import json
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import duckdb
import httpx
import pandas as pd

from rag_eval_engine import config
from rag_eval_engine.text import sentence_spans

ARXIV_URL = (
    "https://export.arxiv.org/api/query?search_query=cat:cs.LG+OR+cat:cs.CL+OR+cat:stat.ML"
    "&max_results=120&sortBy=submittedDate&sortOrder=descending"
)
_ATOM = "{http://www.w3.org/2005/Atom}"
_ARXIV = "{http://arxiv.org/schemas/atom}"


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    arxiv_id: str
    title: str
    text: str
    chunk_index: int = 0
    char_start: int = 0
    char_end: int = 0
    token_count: int = 0

    @property
    def search_text(self) -> str:
        return f"{self.title}. {self.text}"


def _clean(s: str | None) -> str:
    return " ".join((s or "").split())


def parse_atom(xml_text: str) -> list[dict]:
    """Parseia o feed Atom do arXiv em registros planos."""
    root = ET.fromstring(xml_text)
    records = []
    for entry in root.findall(f"{_ATOM}entry"):
        raw_id = _clean(entry.findtext(f"{_ATOM}id"))
        arxiv_id = raw_id.rsplit("/abs/", 1)[-1]
        if "v" in arxiv_id.rsplit(".", 1)[-1]:
            arxiv_id = arxiv_id.rsplit("v", 1)[0]
        prim = entry.find(f"{_ARXIV}primary_category")
        records.append(
            {
                "arxiv_id": arxiv_id,
                "title": _clean(entry.findtext(f"{_ATOM}title")),
                "authors": [
                    _clean(a.findtext(f"{_ATOM}name")) for a in entry.findall(f"{_ATOM}author")
                ],
                "published": _clean(entry.findtext(f"{_ATOM}published")),
                "primary_category": prim.get("term", "") if prim is not None else "",
                "summary": _clean(entry.findtext(f"{_ATOM}summary")),
            }
        )
    return [r for r in records if r["arxiv_id"] and r["title"] and r["summary"]]


def fetch_arxiv(url: str = ARXIV_URL, retries: int = 3) -> list[dict]:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            resp = httpx.get(
                url,
                timeout=60,
                follow_redirects=True,
                headers={"User-Agent": "rag-eval-engine/0.1 (portfolio project)"},
            )
            resp.raise_for_status()
            return parse_atom(resp.text)
        except Exception as exc:  # noqa: BLE001 - re-tentativa com backoff
            last = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Falha ao consultar a API do arXiv: {last}")


def save_jsonl(records: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def chunk_text(text: str, max_chars: int = 600, overlap_chars: int = 150) -> list[dict]:
    """Chunking sentence-aware com sobreposição por sentenças inteiras.

    Cada chunk empacota sentenças até `max_chars`; o próximo chunk reinicia reaproveitando as
    últimas sentenças do anterior que couberem em `overlap_chars`.
    """
    spans = sentence_spans(text)
    chunks: list[dict] = []
    i = 0
    while i < len(spans):
        j = i + 1
        while j < len(spans) and spans[j][1] - spans[i][0] <= max_chars:
            j += 1
        start, end = spans[i][0], spans[j - 1][1]
        body = text[start:end]
        chunks.append(
            {
                "chunk_index": len(chunks),
                "text": body,
                "char_start": start,
                "char_end": end,
                "token_count": len(body.split()),
            }
        )
        if j >= len(spans):
            break
        k = j
        while k - 1 > i and spans[j - 1][1] - spans[k - 1][0] <= overlap_chars:
            k -= 1
        i = k
    return chunks


def build_chunks(
    records: list[dict], max_chars: int = 600, overlap_chars: int = 150
) -> list[Chunk]:
    out = []
    for r in records:
        for c in chunk_text(r["summary"], max_chars, overlap_chars):
            out.append(
                Chunk(
                    chunk_id=f"{r['arxiv_id']}#c{c['chunk_index']}",
                    arxiv_id=r["arxiv_id"],
                    title=r["title"],
                    text=c["text"],
                    chunk_index=c["chunk_index"],
                    char_start=c["char_start"],
                    char_end=c["char_end"],
                    token_count=c["token_count"],
                )
            )
    return out


def run_sql_file(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    for stmt in path.read_text(encoding="utf-8").split(";"):
        body = "\n".join(ln for ln in stmt.splitlines() if not ln.strip().startswith("--")).strip()
        if body:
            con.execute(body)


def build_index(records: list[dict], db_path: Path | None = None) -> Path:
    """Cria `documents` e `chunks` no DuckDB a partir dos registros."""
    db_path = Path(db_path or config.db_path())
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    chunks = build_chunks(records)
    docs_df = pd.DataFrame(
        [
            {
                "arxiv_id": r["arxiv_id"],
                "title": r["title"],
                "authors": "; ".join(r["authors"]),
                "published": r["published"],
                "primary_category": r["primary_category"],
                "summary": r["summary"],
                "n_chars": len(r["summary"]),
            }
            for r in records
        ]
    )
    chunks_df = pd.DataFrame(
        [
            {
                "chunk_id": c.chunk_id,
                "arxiv_id": c.arxiv_id,
                "chunk_index": c.chunk_index,
                "text": c.text,
                "char_start": c.char_start,
                "char_end": c.char_end,
                "token_count": c.token_count,
            }
            for c in chunks
        ]
    )
    con = duckdb.connect(str(db_path))
    try:
        run_sql_file(con, config.SQL_DIR / "01_schema.sql")
        con.register("docs_df", docs_df)
        con.register("chunks_df", chunks_df)
        run_sql_file(con, config.SQL_DIR / "02_load.sql")
    finally:
        con.close()
    return db_path


def connect(db_path: Path | None = None) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(db_path or config.db_path()), read_only=True)


def load_chunks(db_path: Path | None = None) -> list[Chunk]:
    con = connect(db_path)
    try:
        rows = con.execute(
            "SELECT c.chunk_id, c.arxiv_id, d.title, c.text, c.chunk_index, c.char_start, "
            "c.char_end, c.token_count FROM chunks c JOIN documents d USING (arxiv_id) "
            "ORDER BY c.arxiv_id, c.chunk_index"
        ).fetchall()
    finally:
        con.close()
    return [Chunk(*row) for row in rows]


def corpus_summary(db_path: Path | None = None) -> pd.DataFrame:
    con = connect(db_path)
    try:
        return con.execute((config.SQL_DIR / "03_corpus_summary.sql").read_text("utf-8")).df()
    finally:
        con.close()


def main() -> None:
    print(f"Consultando arXiv: {ARXIV_URL}")
    records = fetch_arxiv()
    save_jsonl(records, config.raw_path())
    print(f"{len(records)} papers salvos em {config.raw_path()}")
    db = build_index(records)
    chunks = load_chunks(db)
    print(f"Índice DuckDB: {db} ({len(records)} documentos, {len(chunks)} chunks)")
    print(corpus_summary(db).to_string(index=False))


if __name__ == "__main__":
    main()
