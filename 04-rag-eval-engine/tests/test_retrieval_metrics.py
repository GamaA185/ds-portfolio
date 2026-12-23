from __future__ import annotations

import math

import pytest

from rag_eval_engine.corpus import Chunk, chunk_text
from rag_eval_engine.eval_suite import ndcg_at_k, recall_at_k, reciprocal_rank
from rag_eval_engine.retrieval import BM25Retriever, rrf_fuse
from rag_eval_engine.text import tokenize


def mk(cid: str, text: str) -> Chunk:
    return Chunk(chunk_id=cid, arxiv_id=cid.split("#")[0], title="", text=text)


def test_bm25_exact_score():
    chunks = [
        mk("a#c0", "apple banana apple"),
        mk("b#c0", "banana cherry"),
        mk("c#c0", "cherry cherry date"),
    ]
    bm = BM25Retriever(chunks)  # k1=1.5, b=0.75
    # search_text = ". " + text -> tokens sem pontuação; dl = 3, 2, 3 ; avgdl = 8/3
    n, df, avgdl = 3, 1, 8 / 3
    idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
    tf, dl = 2, 3
    expected = idf * tf * 2.5 / (tf + 1.5 * (1 - 0.75 + 0.75 * dl / avgdl))
    s = bm.scores("apple")
    assert s[0] == pytest.approx(expected)
    assert s[1] == 0 and s[2] == 0
    assert [h.chunk.chunk_id for h in bm.search("cherry", 5)] == ["c#c0", "b#c0"]


def test_bm25_ignores_unknown_terms():
    bm = BM25Retriever([mk("a#c0", "alpha beta")])
    assert bm.search("zzzz", 3) == []


def test_rrf_fusion_exact():
    fused = rrf_fuse([["a", "b", "c"], ["b", "c", "d"]], k=60)
    assert [i for i, _ in fused] == ["b", "c", "a", "d"]
    scores = dict(fused)
    assert scores["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert scores["a"] == pytest.approx(1 / 61)
    assert scores["d"] == pytest.approx(1 / 63)


def test_rank_metrics_exact():
    ranked = ["x", "a", "b", "y"]
    assert recall_at_k(ranked, {"a"}, 1) == 0.0
    assert recall_at_k(ranked, {"a"}, 5) == 1.0
    assert reciprocal_rank(ranked, {"a"}) == 0.5
    assert reciprocal_rank(ranked, {"zzz"}) == 0.0
    dcg = 1 / math.log2(3) + 1 / math.log2(4)
    idcg = 1 + 1 / math.log2(3)
    assert ndcg_at_k(ranked, {"a", "b"}, 5) == pytest.approx(dcg / idcg)
    assert ndcg_at_k(["a"], {"a"}, 5) == 1.0


def test_chunker_offsets_and_overlap():
    text = (
        "First sentence is here. Second sentence follows it. Third one is longer than before. "
        "Fourth closes the paragraph. Fifth adds more words."
    )
    chunks = chunk_text(text, max_chars=60, overlap_chars=40)
    assert len(chunks) >= 3
    for c in chunks:
        assert text[c["char_start"] : c["char_end"]] == c["text"]
        assert c["token_count"] == len(c["text"].split())
    assert chunks[1]["char_start"] < chunks[0]["char_end"]  # sobreposição
    assert chunks[-1]["char_end"] == len(text)


def test_tokenize_stems_and_stopwords():
    assert tokenize("The models of Transformers") == ["model", "transformer"]
