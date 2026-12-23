"""Embedders densos plugáveis: LSA (TF-IDF + SVD, sem rede) e FastEmbed (neural, opcional)."""

from __future__ import annotations

import os
from typing import Protocol, runtime_checkable

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


@runtime_checkable
class DenseEmbedder(Protocol):
    name: str

    def fit(self, texts: list[str]) -> DenseEmbedder: ...

    def embed_documents(self, texts: list[str]) -> np.ndarray: ...

    def embed_query(self, text: str) -> np.ndarray: ...


class LSAEmbedder:
    """Semântica latente (TF-IDF sublinear + TruncatedSVD), vetores L2-normalizados."""

    def __init__(self, n_components: int = 128, seed: int = 0) -> None:
        self.n_components = n_components
        self.seed = seed
        self.name = f"lsa-tfidf-svd{n_components}"
        self._tfidf = TfidfVectorizer(
            sublinear_tf=True, stop_words="english", ngram_range=(1, 2), min_df=1
        )
        self._svd: TruncatedSVD | None = None

    def fit(self, texts: list[str]) -> LSAEmbedder:
        x = self._tfidf.fit_transform(texts)
        k = max(1, min(self.n_components, x.shape[1] - 1, x.shape[0] - 1))
        self._svd = TruncatedSVD(n_components=k, random_state=self.seed).fit(x)
        return self

    def _embed(self, texts: list[str]) -> np.ndarray:
        if self._svd is None:
            raise RuntimeError("Embedder não treinado: chame fit() antes.")
        vecs = self._svd.transform(self._tfidf.transform(texts))
        return normalize(vecs).astype(np.float32)

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts)

    def embed_query(self, text: str) -> np.ndarray:
        return self._embed([text])[0]


class FastEmbedEmbedder:
    """Embeddings neurais ONNX via fastembed (extra opcional `neural`)."""

    def __init__(self, model: str = "BAAI/bge-small-en-v1.5") -> None:
        from fastembed import TextEmbedding  # import tardio: dependência opcional

        self.name = f"fastembed:{model}"
        self._model = TextEmbedding(model_name=model)

    def fit(self, texts: list[str]) -> FastEmbedEmbedder:
        return self

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return normalize(np.array(list(self._model.embed(texts)))).astype(np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_documents([text])[0]


def get_embedder(kind: str | None = None) -> DenseEmbedder:
    kind = (kind or os.environ.get("RAG_EMBEDDER", "lsa")).lower()
    if kind == "fastembed":
        return FastEmbedEmbedder()
    return LSAEmbedder()
