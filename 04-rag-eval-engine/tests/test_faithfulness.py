from __future__ import annotations

import pytest

from rag_eval_engine.corpus import load_chunks
from rag_eval_engine.retrieval import RagEngine
from rag_eval_engine.synthesis import (
    ABSTAIN_MESSAGE,
    ExtractiveSynthesizer,
    answer_query,
    verify_faithfulness,
)

CHUNK = {
    "2501.00000#c0": "Transformers rely on self-attention to model long sequences. "
    "We introduce sparse attention patterns that reduce quadratic memory cost."
}


@pytest.fixture(scope="module")
def engine(db_file):
    return RagEngine(load_chunks(db_file))


def test_grounded_answer_scores_high():
    ans = "- Transformers rely on self-attention to model long sequences [2501.00000#c0]."
    r = verify_faithfulness(ans, CHUNK)
    assert r["faithfulness_score"] == 1.0
    assert r["citation_precision"] == 1.0
    assert r["citation_coverage"] == 1.0
    assert r["unsupported_sentences"] == []


def test_injected_hallucination_is_flagged():
    ans = (
        "- Transformers rely on self-attention to model long sequences [2501.00000#c0].\n"
        "- The method achieves 99.9% accuracy on ImageNet using quantum annealing "
        "[2501.00000#c0]."
    )
    r = verify_faithfulness(ans, CHUNK)
    assert r["faithfulness_score"] == 0.5
    assert r["citation_precision"] == 0.5
    assert len(r["unsupported_sentences"]) == 1
    assert "quantum annealing" in r["unsupported_sentences"][0]


def test_uncited_claim_lowers_coverage():
    ans = "- Transformers rely on self-attention to model long sequences."
    r = verify_faithfulness(ans, CHUNK)
    assert r["citation_coverage"] == 0.0
    assert r["faithfulness_score"] == 0.0


def test_end_to_end_answer_is_faithful(engine):
    hits = engine.search(
        "How does sparse attention reduce memory for long sequences?", "hybrid_rrf"
    )
    ans, ver = answer_query("sparse attention memory long sequences", hits, ExtractiveSynthesizer())
    assert not ans.abstained
    assert "[2501.00000#c" in ans.text
    assert ver["faithfulness_score"] == 1.0


@pytest.mark.parametrize("strategy", ["bm25", "dense", "hybrid_rrf", "hybrid_rrf_rerank"])
def test_out_of_domain_triggers_abstention(engine, strategy):
    q = "What is the best recipe for chocolate brownies?"
    ans, ver = answer_query(q, engine.search(q, strategy), ExtractiveSynthesizer())
    assert ans.abstained
    assert ans.text == ABSTAIN_MESSAGE
    assert ans.citations == []
    assert ver["n_claims"] == 0


def test_all_strategies_find_relevant_doc(engine):
    for strat in ("bm25", "dense", "hybrid_rrf", "hybrid_rrf_rerank"):
        hits = engine.search("offline reinforcement learning conservative value", strat, 3)
        assert hits[0].chunk.arxiv_id == "2501.00003", strat
