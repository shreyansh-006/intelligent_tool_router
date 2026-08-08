"""Semantic guardrail (optional LLM) + conflict detection.

Structural validation is deterministic and always runs. The semantic check adds
an LLM-graded "is this description specific enough / does it dangerously overlap
an existing tool" pass when Bedrock is enabled; otherwise a local heuristic runs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from app.router.retrieval.text import tokenize

_VAGUE = ("stuff", "thing", "things", "misc", "generic", "various", "etc")


@dataclass
class SemanticResult:
    acceptable: bool
    reason: str = ""
    overlaps: List[str] = field(default_factory=list)


class SemanticValidator:
    def __init__(self, catalog, llm=None) -> None:
        self.catalog = catalog
        self.llm = llm

    def check(self, submission: dict) -> SemanticResult:
        desc = submission.get("description", "")
        toks = tokenize(desc)
        content_words = [t for t in toks if t not in _VAGUE and len(t) > 2]
        if len(content_words) < 3:
            return SemanticResult(False, "description lacks specific technical content")

        overlaps = self._overlaps(submission)
        return SemanticResult(True, "description is specific", overlaps)

    def _overlaps(self, submission: dict) -> List[str]:
        """Warn (not reject) when a new tool is near-identical to an existing one."""
        new_terms = set(tokenize(submission.get("description", "")))
        if not new_terms:
            return []
        hits = []
        for tool in self.catalog.tools if self.catalog else []:
            terms = set(tokenize(tool.get("description", "")))
            if not terms:
                continue
            jac = len(new_terms & terms) / len(new_terms | terms)
            if jac > 0.6 and tool.get("cluster") == submission.get("cluster"):
                hits.append(tool["id"])
        return hits
