"""Síntese ancorada com citações, portão de abstenção e verificador de fidelidade."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

import httpx

from rag_eval_engine.corpus import Chunk
from rag_eval_engine.retrieval import Hit
from rag_eval_engine.text import content_terms, coverage, sentence_spans

ABSTAIN_MESSAGE = "Informação insuficiente no corpus indexado para responder com segurança."
ABSTAIN_THRESHOLD = 0.5  # cobertura mínima dos termos da consulta no melhor chunk
CLAIM_SUPPORT_THRESHOLD = 0.8  # fração dos termos da afirmação cobertos pelos chunks citados
CITATION_SUPPORT_THRESHOLD = 0.6  # idem, para cada citação isolada
CITATION_RE = re.compile(r"\[([^\[\]\s#]+#c\d+)\]")


def relevance_score(query: str, hits: list[Hit]) -> float:
    """Sinal de relevância independente de pipeline: melhor cobertura lexical da consulta."""
    q = content_terms(query)
    return max((coverage(q, f"{h.chunk.title} {h.chunk.text}") for h in hits), default=0.0)


@dataclass
class Answer:
    text: str
    citations: list[str] = field(default_factory=list)
    abstained: bool = False
    relevance: float = 0.0


class ExtractiveSynthesizer:
    """Sintetizador extrativo determinístico: seleciona sentenças dos chunks recuperados."""

    name = "extractive"

    def __init__(self, threshold: float = ABSTAIN_THRESHOLD, max_sentences: int = 3) -> None:
        self.threshold, self.max_sentences = threshold, max_sentences

    def synthesize(self, query: str, hits: list[Hit]) -> Answer:
        rel = relevance_score(query, hits)
        if not hits or rel < self.threshold:
            return Answer(ABSTAIN_MESSAGE, [], True, rel)
        q = content_terms(query)
        cands: list[tuple[float, int, int, str, str]] = []
        for h in hits[:3]:
            text = h.chunk.text
            for pos, (s, e) in enumerate(sentence_spans(text)):
                sent = text[s:e].strip()
                score = coverage(q, sent)
                if score > 0:
                    cands.append((score - 0.05 * (h.rank - 1), h.rank, pos, sent, h.chunk.chunk_id))
        cands.sort(key=lambda c: (-c[0], c[1], c[2]))
        picked, seen = [], set()
        for c in cands:
            if c[3] in seen:
                continue
            seen.add(c[3])
            picked.append(c)
            if len(picked) == self.max_sentences:
                break
        if not picked:
            return Answer(ABSTAIN_MESSAGE, [], True, rel)
        picked.sort(key=lambda c: (c[1], c[2]))
        lines = [f"- {c[3].rstrip('.')} [{c[4]}]." for c in picked]
        cites = list(dict.fromkeys(c[4] for c in picked))
        return Answer("\n".join(lines), cites, False, rel)


class LLMSynthesizer:
    """Sintetizador via API compatível com OpenAI (opcional; exige OPENAI_API_KEY)."""

    name = "openai-compatible"

    def __init__(self, fallback: ExtractiveSynthesizer | None = None) -> None:
        self.fallback = fallback or ExtractiveSynthesizer()
        self.base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        self.model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    def synthesize(self, query: str, hits: list[Hit]) -> Answer:
        base = self.fallback.synthesize(query, hits)
        if base.abstained:
            return base
        context = "\n".join(f"[{h.chunk.chunk_id}] {h.chunk.text}" for h in hits)
        prompt = (
            "Responda SOMENTE com base no contexto. Cada frase deve terminar com a citação "
            f"exata [chunk_id]. Se não houver base, diga: {ABSTAIN_MESSAGE}\n\n"
            f"Contexto:\n{context}\n\nPergunta: {query}"
        )
        try:
            r = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                json={
                    "model": self.model,
                    "temperature": 0,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"].strip()
        except Exception:  # noqa: BLE001 - nunca quebrar: volta ao extrativo
            return base
        return Answer(text, list(dict.fromkeys(CITATION_RE.findall(text))), False, base.relevance)


def get_synthesizer() -> ExtractiveSynthesizer | LLMSynthesizer:
    if os.environ.get("OPENAI_API_KEY"):
        return LLMSynthesizer()
    return ExtractiveSynthesizer()


def split_claims(answer: str) -> list[str]:
    claims: list[str] = []
    for line in answer.splitlines():
        line = line.strip().lstrip("-*• ").strip()
        if not line:
            continue
        for s, e in sentence_spans(line):
            part = line[s:e].strip()
            # sentença composta só de citações pertence à anterior
            if claims and not CITATION_RE.sub("", part).strip(" .;"):
                claims[-1] += " " + part
            elif part:
                claims.append(part)
    return claims


def verify_faithfulness(answer: str, cited_chunks: Mapping[str, str] | list[Chunk]) -> dict:
    """Verifica cada afirmação da resposta contra os chunks que ela cita.

    Retorna faithfulness_score (afirmações suportadas / total), citation_precision (citações cujo
    chunk suporta a afirmação / total de citações), citation_coverage (afirmações com >=1 citação
    / total) e a lista de sentenças não suportadas.
    """
    if not isinstance(cited_chunks, Mapping):
        cited_chunks = {c.chunk_id: c.text for c in cited_chunks}
    if answer.strip() == ABSTAIN_MESSAGE:
        return {
            "faithfulness_score": 1.0,
            "citation_precision": 1.0,
            "citation_coverage": 1.0,
            "n_claims": 0,
            "unsupported_sentences": [],
            "claims": [],
        }
    results, unsupported = [], []
    good_cites = total_cites = cited_claims = 0
    for claim in split_claims(answer):
        cites = list(dict.fromkeys(CITATION_RE.findall(claim)))
        body = CITATION_RE.sub("", claim).strip(" .;")
        terms = content_terms(body)
        if not terms:
            continue
        union = " ".join(cited_chunks.get(c, "") for c in cites)
        support = coverage(terms, union) if cites else 0.0
        supported = support >= CLAIM_SUPPORT_THRESHOLD
        per_cite = {c: coverage(terms, cited_chunks.get(c, "")) for c in cites}
        good_cites += sum(v >= CITATION_SUPPORT_THRESHOLD for v in per_cite.values())
        total_cites += len(cites)
        cited_claims += bool(cites)
        if not supported:
            unsupported.append(body)
        results.append(
            {
                "claim": body,
                "citations": cites,
                "support": round(support, 4),
                "supported": supported,
            }
        )
    n = len(results)
    if n == 0:
        return {
            "faithfulness_score": 0.0,
            "citation_precision": 0.0,
            "citation_coverage": 0.0,
            "n_claims": 0,
            "unsupported_sentences": [],
            "claims": [],
        }
    return {
        "faithfulness_score": sum(r["supported"] for r in results) / n,
        "citation_precision": good_cites / total_cites if total_cites else 0.0,
        "citation_coverage": cited_claims / n,
        "n_claims": n,
        "unsupported_sentences": unsupported,
        "claims": results,
    }


def answer_query(
    query: str, hits: list[Hit], synthesizer: ExtractiveSynthesizer | LLMSynthesizer | None = None
) -> tuple[Answer, dict]:
    """Sintetiza e verifica a resposta contra os chunks recuperados."""
    synth = synthesizer or get_synthesizer()
    ans = synth.synthesize(query, hits)
    by_id = {h.chunk.chunk_id: h.chunk.text for h in hits}
    return ans, verify_faithfulness(ans.text, by_id)
