from __future__ import annotations

from fastapi.testclient import TestClient

from rag_eval_engine.api import create_app


def test_health_query_and_summary(db_file, report_file):
    client = TestClient(create_app(db_file, report_file))

    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"

    r = client.post(
        "/query",
        json={
            "query": "diffusion denoising sampler image synthesis",
            "strategy": "bm25",
            "top_k": 3,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["hits"][0]["arxiv_id"] == "2501.00002"
    assert not body["abstained"]
    assert body["citations"] and body["faithfulness"]["faithfulness_score"] == 1.0

    r = client.post("/query", json={"query": "What is the capital of Mongolia?"})
    assert r.status_code == 200 and r.json()["abstained"] is True

    r = client.post("/query", json={"query": "x", "strategy": "nope"})
    assert r.status_code == 422

    r = client.get("/eval/summary")
    assert r.status_code == 200
    assert r.json()["embedder_backend"] == "lsa-test"


def test_summary_missing_returns_404(db_file, tmp_path):
    client = TestClient(create_app(db_file, tmp_path / "missing.json"))
    assert client.get("/eval/summary").status_code == 404
