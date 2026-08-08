"""Local embedding / vectorization service.

Default backend is a pure-Python TF-IDF vectorizer (zero dependencies, works
offline). If ``sentence-transformers`` is installed and ``USE_ST=1`` is set,
it transparently swaps in ``all-MiniLM-L6-v2`` for dense embeddings. Either way
the interface is identical: ``embed(text) -> vector`` and cosine similarity.
"""
from __future__ import annotations

import math
import os
from typing import Dict, List, Sequence

from app.router.retrieval.text import expand, term_freqs, tokenize


class TfidfEmbedder:
    """Deterministic sparse embedder — no model download, works offline."""

    backend = "tfidf-local"

    def __init__(self) -> None:
        self.idf: Dict[str, float] = {}
        self._fitted = False

    def fit(self, documents: Sequence[str]) -> None:
        n = len(documents)
        df: Dict[str, int] = {}
        for doc in documents:
            for term in set(tokenize(doc)):
                df[term] = df.get(term, 0) + 1
        # smoothed idf
        self.idf = {t: math.log((1 + n) / (1 + d)) + 1.0 for t, d in df.items()}
        self._fitted = True

    def vector(self, text: str) -> Dict[str, float]:
        toks = expand(tokenize(text))
        tf = term_freqs(toks)
        vec: Dict[str, float] = {}
        for term, freq in tf.items():
            idf = self.idf.get(term, 1.0)
            vec[term] = (1 + math.log(freq)) * idf
        return vec

    @staticmethod
    def cosine(a: Dict[str, float], b: Dict[str, float]) -> float:
        if not a or not b:
            return 0.0
        common = set(a) & set(b)
        dot = sum(a[t] * b[t] for t in common)
        na = math.sqrt(sum(v * v for v in a.values()))
        nb = math.sqrt(sum(v * v for v in b.values()))
        if na == 0 or nb == 0:
            return 0.0
        return dot / (na * nb)


class SentenceTransformerEmbedder:  # pragma: no cover - optional path
    """Dense embedder backend used only when explicitly enabled."""

    backend = "sentence-transformers"

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)
        self._docs: List[str] = []

    def fit(self, documents: Sequence[str]) -> None:
        self._docs = list(documents)

    def vector(self, text: str):
        return self.model.encode(text, normalize_embeddings=True)

    def vectors(self, texts: Sequence[str]) -> List[object]:
        """Batch-encode — one forward pass for the whole catalog instead of a
        Python loop calling ``vector()`` once per tool (essential once the
        catalog is more than a handful of tools: a naive per-tool encode makes
        every single retrieve() call re-run the model N times)."""
        if not texts:
            return []
        return list(self.model.encode(list(texts), normalize_embeddings=True))

    @staticmethod
    def cosine(a, b) -> float:
        return float(sum(x * y for x, y in zip(a, b)))


def build_embedder():
    if os.getenv("USE_ST") == "1":
        try:
            return SentenceTransformerEmbedder()
        except Exception:
            pass
    return TfidfEmbedder()
