"""Recuperação: BM25, denso, fusão RRF, reranker multi-sinal e fachada `RagEngine`."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from rag_eval_engine.corpus import Chunk, load_chunks
from rag_eval_engine.embeddings import (  # noqa: F401 - re-export
    DenseEmbedder,
    FastEmbedEmbedder,
    LSAEmbedder,
    get_embedder,
)
from rag_eval_engine.text import content_terms, coverage, tokenize

STRATEGIES = ("bm25", "dense", "hybrid_rrf", "hybrid_rrf_rerank")
ALIASES = {
    "bm25_only": "bm25",
    "dense_only": "dense",
    "hybrid": "hybrid_rrf",
    "rerank": "hybrid_rrf_rerank",
}


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float
    rank: int

    def to_dict(self) -> dict:
        return {
            "rank": self.rank,
            "chunk_id": self.chunk.chunk_id,
            "arxiv_id": self.chunk.arxiv_id,
            "title": self.chunk.title,
            "text": self.chunk.text,
            "score": round(float(self.score), 6),
        }


def _top(scores: np.ndarray, k: int) -> list[int]:
    """Índices dos k maiores scores > 0, desempate estável por posição."""
    order = np.argsort(-scores, kind="stable")[:k]
    return [int(i) for i in order if scores[i] > 0]


class BM25Retriever:
    """Okapi BM25 (k1=1.5, b=0.75) sobre título + texto do chunk."""

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks, self.k1, self.b = chunks, k1, b
        docs = [tokenize(c.search_text) for c in chunks]
        self.n = len(docs)
        self.doc_len = np.array([len(d) for d in docs], dtype=float)
        self.avgdl = float(self.doc_len.mean()) if self.n else 0.0
        postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for i, toks in enumerate(docs):
            tf: dict[str, int] = defaultdict(int)
            for t in toks:
                tf[t] += 1
            for t, f in tf.items():
                postings[t].append((i, f))
        self.postings = {
            t: (np.array([p[0] for p in v]), np.array([p[1] for p in v], float))
            for t, v in postings.items()
        }

    def idf(self, term: str) -> float:
        df = len(self.postings[term][0]) if term in self.postings else 0
        return math.log(1.0 + (self.n - df + 0.5) / (df + 0.5))

    def scores(self, query: str) -> np.ndarray:
        s = np.zeros(self.n)
        for term in set(tokenize(query)):
            if term not in self.postings:
                continue
            idx, tf = self.postings[term]
            norm = self.k1 * (1 - self.b + self.b * self.doc_len[idx] / self.avgdl)
            s[idx] += self.idf(term) * tf * (self.k1 + 1) / (tf + norm)
        return s

    def search(self, query: str, k: int = 10) -> list[Hit]:
        s = self.scores(query)
        return [Hit(self.chunks[i], float(s[i]), r + 1) for r, i in enumerate(_top(s, k))]


class DenseRetriever:
    """Similaridade de cosseno entre embedding da consulta e dos chunks."""

    def __init__(self, chunks: list[Chunk], embedder: DenseEmbedder | None = None) -> None:
        self.chunks = chunks
        self.embedder = embedder or LSAEmbedder()
        texts = [c.search_text for c in chunks]
        self.embedder.fit(texts)
        self.matrix = self.embedder.embed_documents(texts)
        self.index = {c.chunk_id: i for i, c in enumerate(chunks)}

    def scores(self, query: str) -> np.ndarray:
        return self.matrix @ self.embedder.embed_query(query)

    def search(self, query: str, k: int = 10) -> list[Hit]:
        s = self.scores(query)
        return [Hit(self.chunks[i], float(s[i]), r + 1) for r, i in enumerate(_top(s, k))]

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            path, matrix=self.matrix, chunk_ids=np.array([c.chunk_id for c in self.chunks])
        )


def rrf_fuse(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """Reciprocal Rank Fusion: score(d) = sum_r 1 / (k + rank_r(d)), rank começando em 1."""
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] += 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda kv: -kv[1])  # sort estável: desempate por 1ª aparição


class HybridRRFRetriever:
    def __init__(
        self, bm25: BM25Retriever, dense: DenseRetriever, k: int = 60, depth: int = 50
    ) -> None:
        self.bm25, self.dense, self.k, self.depth = bm25, dense, k, depth
        self.by_id = {c.chunk_id: c for c in bm25.chunks}

    def search(self, query: str, k: int = 10) -> list[Hit]:
        rankings = [
            [h.chunk.chunk_id for h in self.bm25.search(query, self.depth)],
            [h.chunk.chunk_id for h in self.dense.search(query, self.depth)],
        ]
        fused = rrf_fuse(rankings, self.k)[:k]
        return [Hit(self.by_id[cid], sc, r + 1) for r, (cid, sc) in enumerate(fused)]


class CrossSignalReranker:
    """Re-pontua candidatos RRF: cosseno semântico + cobertura + título + diversidade (MMR)."""

    def __init__(
        self,
        dense: DenseRetriever,
        w_sem: float = 0.45,
        w_cov: float = 0.35,
        w_title: float = 0.20,
        mmr_lambda: float = 0.85,
    ) -> None:
        self.dense = dense
        self.w = (w_sem, w_cov, w_title)
        self.mmr_lambda = mmr_lambda

    def rerank(self, query: str, candidates: list[Hit], top_k: int = 5) -> list[Hit]:
        if not candidates:
            return []
        q_terms = content_terms(query)
        qv = self.dense.embedder.embed_query(query)
        vecs = np.stack([self.dense.matrix[self.dense.index[h.chunk.chunk_id]] for h in candidates])
        sem = np.clip(vecs @ qv, 0.0, 1.0)
        base = np.array(
            [
                self.w[0] * sem[i]
                + self.w[1] * coverage(q_terms, h.chunk.text)
                + self.w[2] * coverage(q_terms, h.chunk.title)
                for i, h in enumerate(candidates)
            ]
        )
        sim = vecs @ vecs.T
        selected: list[int] = []
        remaining = list(range(len(candidates)))
        while remaining and len(selected) < top_k:

            def mmr(i: int) -> float:
                pen = max((sim[i, j] for j in selected), default=0.0)
                return self.mmr_lambda * base[i] - (1 - self.mmr_lambda) * pen

            best = max(remaining, key=lambda i: (mmr(i), base[i], -i))
            selected.append(best)
            remaining.remove(best)
        return [Hit(candidates[i].chunk, float(base[i]), r + 1) for r, i in enumerate(selected)]


class RagEngine:
    """Fachada: monta os 4 pipelines sobre o mesmo conjunto de chunks."""

    def __init__(
        self, chunks: list[Chunk], embedder: DenseEmbedder | None = None, rerank_pool: int = 20
    ) -> None:
        self.chunks = chunks
        self.bm25 = BM25Retriever(chunks)
        self.dense = DenseRetriever(chunks, embedder)
        self.hybrid = HybridRRFRetriever(self.bm25, self.dense)
        self.reranker = CrossSignalReranker(self.dense)
        self.rerank_pool = rerank_pool

    @classmethod
    def from_db(cls, db_path: Path | None = None, embedder: DenseEmbedder | None = None):
        return cls(load_chunks(db_path), embedder or get_embedder())

    @property
    def embedder_name(self) -> str:
        return self.dense.embedder.name

    def search(self, query: str, strategy: str = "hybrid_rrf_rerank", top_k: int = 5) -> list[Hit]:
        strategy = ALIASES.get(strategy, strategy)
        if strategy == "bm25":
            return self.bm25.search(query, top_k)
        if strategy == "dense":
            return self.dense.search(query, top_k)
        if strategy == "hybrid_rrf":
            return self.hybrid.search(query, top_k)
        if strategy == "hybrid_rrf_rerank":
            pool = self.hybrid.search(query, max(self.rerank_pool, top_k))
            return self.reranker.rerank(query, pool, top_k)
        raise ValueError(f"Estratégia desconhecida: {strategy!r}. Use uma de {STRATEGIES}.")
