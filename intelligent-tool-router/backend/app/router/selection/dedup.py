"""Deduplication engine — collapse near-duplicate groups to a single winner.

Given several candidates from the same near-duplicate group, keep exactly ONE:
the highest-scoring tool whose parameters best match the query's entities. This
is the parameter-aware selection that lets an email in the query pick
``get_user_by_email`` over ``get_user``.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from app.models import Entities, ToolCandidate


class DedupEngine:
    def __init__(self, catalog) -> None:
        self.catalog = catalog

    def _param_bonus(self, tool_id: str, entities: Entities) -> float:
        """Parameter-aware bonus: reward tools whose *parameters* match the
        entities in the query. Keyed on param names only — descriptions can
        mention fields a tool does not accept as input."""
        tool = self.catalog.get(tool_id)
        if not tool:
            return 0.0
        pnames = " ".join(p.get("name", "") for p in tool.get("parameters", [])).lower()
        bonus = 0.0
        if entities.emails and "email" in pnames:
            bonus += 0.5
        if entities.member_ids and "member" in pnames:
            bonus += 0.5
        if entities.user_ids and "user_id" in pnames:
            bonus += 0.3
        return bonus

    def deduplicate(
        self,
        candidates: List[ToolCandidate],
        entities: Optional[Entities] = None,
    ) -> List[ToolCandidate]:
        """Return candidates with each near-duplicate group collapsed to one
        winner, preserving the original (score-descending) ordering."""
        entities = entities or Entities()
        by_id = {c.tool_id: c for c in candidates}

        # decide the single winner id for each group that has >1 present
        group_winner: Dict[tuple, str] = {}
        for cand in candidates:
            group = self.catalog.dedup_group_of.get(cand.tool_id)
            if not group:
                continue
            key = tuple(sorted(group))
            if key in group_winner:
                continue
            present = [by_id[g] for g in group if g in by_id]
            winner = max(
                present,
                key=lambda c: c.score + self._param_bonus(c.tool_id, entities),
            )
            winner.reason = "dedup:winner of near-duplicate group"
            group_winner[key] = winner.tool_id

        result: List[ToolCandidate] = []
        seen = set()
        for cand in candidates:
            if cand.tool_id in seen:
                continue
            group = self.catalog.dedup_group_of.get(cand.tool_id)
            if group:
                key = tuple(sorted(group))
                if group_winner.get(key) != cand.tool_id:
                    continue  # a different member won this group
            result.append(cand)
            seen.add(cand.tool_id)
        return result
