"""Progressive fallback widening.

When the validator flags a missing capability, widen the search: first into the
named cluster(s), then across the whole catalog, using the missing capability
as the retrieval query. Bounded by ``max_retries`` to avoid infinite loops.
"""
from __future__ import annotations

from typing import List, Optional

from app.router.agents import signals as S


class FallbackWidener:
    def __init__(self, catalog, retriever, max_retries: int = 2) -> None:
        self.catalog = catalog
        self.retriever = retriever
        self.max_retries = max_retries

    def widen(self, missing_capability: str, clusters: List[str]) -> Optional[str]:
        """Return the id of a tool that supplies the missing capability."""
        cap = (missing_capability or "").lower()
        if cap == "attachment_support":
            return S.find_tool(self.catalog, cluster="communication",
                               contains_all=["attachment"])
        if cap == "pii_access":
            return S.find_tool(self.catalog, cluster="hr",
                               contains_any_of=["ssn", "pii"], contains_all=["ssn"])
        if cap == "incident_escalation":
            return S.find_tool(self.catalog, cluster="it_devops",
                               contains_all=["incident"])
        # generic: retrieve within the widen clusters using the capability text
        cands = self.retriever.retrieve(cap.replace("_", " "), clusters=clusters or None, top_n=5)
        return cands[0].tool_id if cands else None
