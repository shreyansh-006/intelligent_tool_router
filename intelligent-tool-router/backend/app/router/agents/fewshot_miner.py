"""FewShotMiner — pick the k nearest solved exemplars for a query.

Embeds the incoming query with the router's existing embedder and returns the
closest examples from a corpus of solved (query → selected tools) pairs. Used to
inject dynamic few-shot into the auto-built prompt. Zero extra dependencies —
reuses the retriever's embedder.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


class FewShotMiner:
    def __init__(self, embedder, corpus: Optional[List[Dict[str, Any]]] = None) -> None:
        self.embedder = embedder
        self.corpus: List[Dict[str, Any]] = []
        self._vectors: List[Any] = []
        if corpus:
            self.fit(corpus)

    def fit(self, corpus: List[Dict[str, Any]]) -> None:
        """corpus: list of {"query": str, "selected": [tool_id, ...]}."""
        self.corpus = list(corpus)
        self._vectors = [self._vec(c["query"]) for c in self.corpus]

    def _vec(self, text: str):
        return self.embedder.vector(text)

    def mine(self, query: str, k: int = 3) -> List[Dict[str, str]]:
        if not self.corpus:
            return []
        qv = self._vec(query)
        scored = []
        for c, v in zip(self.corpus, self._vectors):
            try:
                sim = self.embedder.cosine(qv, v)
            except Exception:
                sim = type(self.embedder).cosine(qv, v)
            scored.append((sim, c))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"query": c["query"], "selected": str(c["selected"])}
                for _, c in scored[:k]]
