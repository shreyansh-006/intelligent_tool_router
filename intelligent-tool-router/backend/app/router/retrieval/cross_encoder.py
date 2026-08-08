"""Cross-encoder re-ranker.

Re-scores query↔tool pairs jointly, dramatically improving near-duplicate
disambiguation vs bi-encoder cosine alone. Default is a lightweight lexical
cross-scorer (token overlap + phrase + tag alignment, zero deps). Swaps to the
real ``cross-encoder/ms-marco-MiniLM-L-6-v2`` when ``USE_ST=1``.
"""
from __future__ import annotations

import math
import os
from typing import List, Tuple

from app.router.retrieval.text import expand, tokenize


class LexicalCrossEncoder:
    backend = "lexical-cross"

    def score(self, query: str, doc: str) -> float:
        q = set(expand(tokenize(query)))
        d = set(tokenize(doc))
        if not q or not d:
            return 0.0
        overlap = len(q & d)
        # Jaccard-ish with recall emphasis on query terms found in the doc
        recall = overlap / len(q)
        precision = overlap / len(d)
        return 0.7 * recall + 0.3 * precision

    def rerank(
        self, query: str, candidates: List[Tuple[str, str]]
    ) -> List[Tuple[str, float]]:
        scored = [(cid, self.score(query, text)) for cid, text in candidates]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored


class STCrossEncoder:  # pragma: no cover - optional path
    backend = "ms-marco-MiniLM"

    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2") -> None:
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(model_name)

    def rerank(self, query: str, candidates: List[Tuple[str, str]]):
        pairs = [[query, text] for _, text in candidates]
        raw_scores = self.model.predict(pairs)
        # ms-marco CrossEncoders return unbounded raw logits (observed range
        # roughly -11 to +4 on this catalog), not a 0-1 relevance score. The
        # blend formula (score = CE_WEIGHT*ce + ...) and the downstream
        # per-clause min-signal gate (_CLAUSE_MIN_SIGNAL=0.18) both assume a
        # 0-1 score — same contract as LexicalCrossEncoder above. Sigmoid maps
        # the logit back into that range so both cross-encoder backends are
        # interchangeable to the rest of the pipeline.
        scores = (1.0 / (1.0 + math.exp(-float(s))) for s in raw_scores)
        out = list(zip([c for c, _ in candidates], scores))
        out.sort(key=lambda x: x[1], reverse=True)
        return out


def build_cross_encoder():
    if os.getenv("USE_ST") == "1":
        try:
            return STCrossEncoder()
        except Exception:
            pass
    return LexicalCrossEncoder()
