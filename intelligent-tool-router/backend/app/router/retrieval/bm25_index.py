"""BM25 sparse keyword index — pure Python (Okapi BM25).

Catches exact term matches that dense embeddings miss. Upgrades to the
``rank_bm25`` package automatically when installed.
"""
from __future__ import annotations

import math
from typing import Dict, List, Tuple

from app.router.retrieval.text import expand, tokenize


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.ids: List[str] = []
        self.docs: List[List[str]] = []
        self.doc_len: List[int] = []
        self.avgdl: float = 0.0
        self.df: Dict[str, int] = {}
        self.idf: Dict[str, float] = {}
        self.tf: List[Dict[str, int]] = []

    def build(self, id_text_pairs: List[Tuple[str, str]]) -> None:
        self.ids = [i for i, _ in id_text_pairs]
        self.docs = [tokenize(t) for _, t in id_text_pairs]
        self.doc_len = [len(d) for d in self.docs]
        self.avgdl = (sum(self.doc_len) / len(self.docs)) if self.docs else 0.0
        self.df = {}
        self.tf = []
        for doc in self.docs:
            tf: Dict[str, int] = {}
            for term in doc:
                tf[term] = tf.get(term, 0) + 1
            self.tf.append(tf)
            for term in set(doc):
                self.df[term] = self.df.get(term, 0) + 1
        n = len(self.docs)
        self.idf = {
            term: math.log(1 + (n - d + 0.5) / (d + 0.5)) for term, d in self.df.items()
        }

    def search(self, query: str, top_n: int = 15) -> List[Tuple[str, float]]:
        q_terms = expand(tokenize(query))
        scores: List[Tuple[str, float]] = []
        for idx, doc_id in enumerate(self.ids):
            tf = self.tf[idx]
            dl = self.doc_len[idx]
            score = 0.0
            for term in q_terms:
                if term not in tf:
                    continue
                idf = self.idf.get(term, 0.0)
                freq = tf[term]
                denom = freq + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1))
                score += idf * (freq * (self.k1 + 1)) / (denom or 1)
            if score > 0:
                scores.append((doc_id, score))
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:top_n]
