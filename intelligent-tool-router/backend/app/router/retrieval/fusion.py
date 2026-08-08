"""Reciprocal Rank Fusion — merge ranked lists without weight tuning."""
from __future__ import annotations

from typing import Dict, List, Tuple


def rrf_fuse(*ranked_lists: List[Tuple[str, float]], k: int = 60) -> List[Tuple[str, float]]:
    """RRF(tool) = Σ 1/(k + rank_in_list). Returns fused ranking, best first."""
    scores: Dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, (tool_id, _score) in enumerate(ranked):
            scores[tool_id] = scores.get(tool_id, 0.0) + 1.0 / (k + rank + 1)
    fused = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return fused
