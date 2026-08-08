"""Dynamic-K selection: confidence-elbow detection + side-effect gating.

Replaces a static top-K with an adaptive cut. Destructive tools require a
higher confidence floor before they can be selected on their own.
"""
from __future__ import annotations

from typing import Dict, List, Optional


class DynamicKSelector:
    def __init__(self, destructive_threshold: float = 0.85, elbow_drop: float = 0.20) -> None:
        self.destructive_threshold = destructive_threshold
        self.elbow_drop = elbow_drop

    def select_k(
        self, scores: List[float], tools: Optional[List[Dict]] = None
    ) -> int:
        if not scores:
            return 0
        # side-effect gating: a lone destructive tool below threshold is blocked
        if tools and len(tools) == 1 and tools[0].get("side_effects") == "destructive":
            return 1 if scores[0] >= self.destructive_threshold else 0

        # normalise to [0,1] for stable elbow detection
        top = scores[0] or 1.0
        norm = [s / top for s in scores]
        k = 1
        for i in range(1, len(norm)):
            drop = norm[i - 1] - norm[i]
            if drop > self.elbow_drop:
                break
            k += 1
        return k
