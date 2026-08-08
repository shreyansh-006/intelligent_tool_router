"""Version-family disambiguation.

Policy:
  * PREFER_CURRENT     — no version signal ⇒ pick the non-deprecated tool.
  * HONOR_EXPLICIT     — an explicit "legacy"/"v1"/"old format" signal ⇒ pick
                         the deprecated tool.
Never inject both versions of the same capability at once.
"""
from __future__ import annotations

import re
from typing import List

from app.models import ToolCandidate

_LEGACY_SIGNAL = re.compile(
    r"\blegacy\b|\bv1\b|\bold format\b|\bold way\b|\bdeprecated\b|\bv1-format\b|\bversion 1\b",
    re.IGNORECASE,
)


def has_legacy_signal(query: str) -> bool:
    return bool(_LEGACY_SIGNAL.search(query))


class VersionResolver:
    def __init__(self, catalog) -> None:
        self.catalog = catalog

    def resolve(self, candidates: List[ToolCandidate], query: str) -> List[ToolCandidate]:
        legacy = has_legacy_signal(query)
        # group candidates by version family
        drop: set = set()
        cand_ids = {c.tool_id for c in candidates}
        for family in self.catalog.version_families:
            current = family.get("current")
            deprecated = list(family.get("deprecated", []))
            members = [m for m in ([current] + deprecated) if m in cand_ids]
            if len(members) <= 1:
                continue
            if legacy:
                # keep the deprecated one(s), drop current
                if current in cand_ids:
                    drop.add(current)
            else:
                # keep current, drop deprecated
                for d in deprecated:
                    if d in cand_ids:
                        drop.add(d)
        for c in candidates:
            if c.tool_id in drop:
                c.reason = "version:dropped in favour of preferred version"
        return [c for c in candidates if c.tool_id not in drop]
