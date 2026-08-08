"""Out-of-scope detection.

A query is out of scope when no enterprise capability applies and retrieval has
no confident match — e.g. general-knowledge questions. The router then returns
an empty tool set (answer directly) rather than force-fitting a tool.
"""
from __future__ import annotations

from app.router.agents import signals as S


class ScopeDetector:
    def __init__(self, catalog, retriever) -> None:
        self.catalog = catalog
        self.retriever = retriever

    def is_out_of_scope(self, query: str, has_picks: bool) -> bool:
        if has_picks:
            return False
        q = query.lower()
        if S.contains_any(q, S.GENERAL_KNOWLEDGE):
            return True
        # no capability fired and retrieval is weak → out of scope
        cands = self.retriever.retrieve(query, top_n=3)
        if not cands or cands[0].score < 0.15:
            return True
        return False
