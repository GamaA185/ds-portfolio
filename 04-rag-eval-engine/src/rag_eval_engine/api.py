"""API FastAPI: /health, /query e /eval/summary."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from rag_eval_engine import config
from rag_eval_engine.retrieval import RagEngine
from rag_eval_engine.synthesis import answer_query, get_synthesizer


class QueryRequest(BaseModel):
    query: str = Field(min_length=1)
    strategy: Literal["bm25", "dense", "hybrid_rrf", "hybrid_rrf_rerank"] = "hybrid_rrf_rerank"
    top_k: int = Field(default=5, ge=1, le=20)


def create_app(db_path: Path | None = None, report_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="rag_eval_engine", version="0.1.0")
    state: dict[str, RagEngine] = {}

    def engine() -> RagEngine:
        if "engine" not in state:
            path = Path(db_path or config.db_path())
            if not path.exists():
                raise HTTPException(503, "Índice ausente. Execute `uv run rag-ingest` primeiro.")
            state["engine"] = RagEngine.from_db(path)
        return state["engine"]

    @app.get("/health")
    def health() -> dict:
        path = Path(db_path or config.db_path())
        return {"status": "ok", "index_available": path.exists()}

    @app.post("/query")
    def query(req: QueryRequest) -> dict:
        eng = engine()
        t0 = time.perf_counter()
        hits = eng.search(req.query, req.strategy, req.top_k)
        retrieval_ms = (time.perf_counter() - t0) * 1000
        ans, ver = answer_query(req.query, hits, get_synthesizer())
        return {
            "query": req.query,
            "strategy": req.strategy,
            "embedder": eng.embedder_name,
            "answer": ans.text,
            "abstained": ans.abstained,
            "relevance": round(ans.relevance, 4),
            "citations": ans.citations,
            "faithfulness": {k: v for k, v in ver.items() if k != "claims"},
            "hits": [h.to_dict() for h in hits],
            "retrieval_latency_ms": round(retrieval_ms, 3),
        }

    @app.get("/eval/summary")
    def eval_summary() -> dict:
        path = Path(report_path or config.report_path())
        if not path.exists():
            raise HTTPException(404, "eval_report.json ausente. Execute `uv run rag-eval`.")
        return json.loads(path.read_text(encoding="utf-8"))

    return app


app = create_app()
