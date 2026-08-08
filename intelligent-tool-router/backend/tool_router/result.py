"""RouteResult — the stable, public routing result contract.

Decoupled from the internal ``app.models.RouteResponse`` so the SDK surface can
stay backward-compatible even if internals change. Built from the engine's
``to_api_dict()`` view.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class RouteResult:
    """What a routing call returns to an SDK caller."""

    query: str
    selected_tools: List[Dict[str, Any]] = field(default_factory=list)
    plan: List[str] = field(default_factory=list)           # ordered call plan (ids may repeat)
    clarify: bool = False
    clarify_question: Optional[str] = None
    out_of_scope: bool = False
    ranked_candidates: List[Dict[str, Any]] = field(default_factory=list)  # Phase 4
    token_savings: Optional[Dict[str, Any]] = None
    latency_ms: float = 0.0
    llm_calls_made: int = 0
    explanation: Optional[Dict[str, Any]] = None
    # Populated when route(format=...) is used — selected tools in the caller's
    # native tool-schema format, ready to pass straight to their LLM/agent.
    tools: Optional[List[Dict[str, Any]]] = None
    _raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    # ------------------------------------------------------------------ #
    @classmethod
    def from_response(cls, resp) -> "RouteResult":
        d = resp.to_api_dict()
        exp = d.get("explanation") or {}
        plan = d.get("plan") or {}
        return cls(
            query=d.get("query", ""),
            selected_tools=d.get("selected_tools", []),
            plan=plan.get("call_plan", []),
            clarify=d.get("clarify", False),
            clarify_question=d.get("clarify_question"),
            out_of_scope=d.get("out_of_scope", False),
            ranked_candidates=d.get("ranked_candidates", []),
            token_savings=exp.get("token_savings"),
            latency_ms=exp.get("latency_ms", 0.0),
            llm_calls_made=d.get("llm_calls_made", 0),
            explanation=d.get("explanation"),
            _raw=d,
        )

    # ------------------------------------------------------------------ #
    @property
    def tool_ids(self) -> List[str]:
        return [t.get("tool_id") for t in self.selected_tools]

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._raw)
