"""Utilitários de texto: tokenização, stemming leve, sentenças e cobertura de termos."""

from __future__ import annotations

import re

_STOP_EN = """a about above after again against all also am an and any are as at be because been before
being below between both but by can could did do does doing down during each few for from further had has
have having he her here hers him his how i if in into is it its itself just me more most my no nor not of
off on once only or other our out over own same she should so some such than that the their them then there
these they this those through to too under until up us very was we were what when where which while who
whom why will with would you your we propose paper present show shows shown using use used based via
approach method methods results result novel new study studies work works explain find discuss discusses
related best""".split()

_STOP_PT = """o a os as um uma uns umas de do da dos das em no na nos nas por para com sem sobre entre e ou mas
que qual quais quem como quando onde por porque é são foi ser tem tinha ao aos à às se seu sua seus suas
meu minha mais menos muito muita já não sim ganhou previsão""".split()

STOPWORDS = frozenset(_STOP_EN + _STOP_PT)

_TOKEN = re.compile(r"[a-z0-9]+")
_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[(\$\\])")


def stem(token: str) -> str:
    """Stemmer leve (plurais). Determinístico e barato."""
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def tokenize(text: str, drop_stopwords: bool = True) -> list[str]:
    toks = _TOKEN.findall(text.lower())
    if drop_stopwords:
        toks = [t for t in toks if t not in STOPWORDS]
    return [stem(t) for t in toks]


def stem_map(text: str) -> dict[str, str]:
    """stem -> primeira forma de superfície, apenas termos de conteúdo."""
    out: dict[str, str] = {}
    for raw in _TOKEN.findall(text.lower()):
        if raw in STOPWORDS:
            continue
        out.setdefault(stem(raw), raw)
    return out


def content_terms(text: str) -> set[str]:
    return set(tokenize(text))


def coverage(query_terms: set[str], text: str) -> float:
    """Fração dos termos da consulta presentes em `text`."""
    if not query_terms:
        return 0.0
    return len(query_terms & content_terms(text)) / len(query_terms)


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """Offsets (início, fim) de cada sentença em `text`."""
    text_end = len(text.rstrip())
    spans: list[tuple[int, int]] = []
    start = 0
    for m in _BOUNDARY.finditer(text):
        spans.append((start, m.start()))
        start = m.end()
    if start < text_end:
        spans.append((start, text_end))
    return spans


def split_sentences(text: str) -> list[str]:
    return [text[s:e] for s, e in sentence_spans(text)]
