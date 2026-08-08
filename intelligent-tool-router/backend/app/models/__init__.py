"""Shared data contracts used across all router layers.

Core models are plain dataclasses (stdlib only) so the router engine and the
benchmark harness run with zero third-party dependencies. The API layer wraps
these with Pydantic schemas in ``app.api`` for request/response validation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


# --------------------------------------------------------------------------- #
# Query analysis
# --------------------------------------------------------------------------- #
@dataclass
class Entities:
    """Structured entities extracted from a query via regex (zero-cost)."""

    emails: List[str] = field(default_factory=list)
    user_ids: List[str] = field(default_factory=list)
    member_ids: List[str] = field(default_factory=list)
    employee_ids: List[str] = field(default_factory=list)
    customer_ids: List[str] = field(default_factory=list)
    contract_ids: List[str] = field(default_factory=list)
    versions: List[str] = field(default_factory=list)
    buckets: List[str] = field(default_factory=list)
    amounts: List[str] = field(default_factory=list)
    recipients: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, List[str]]:
        return {k: v for k, v in self.__dict__.items() if v}


@dataclass
class SubIntent:
    text: str
    action_type: str          # retrieve | create | update | delete | notify | analyze
    role: str                 # data_source | transform | deliver | standalone
    tool_id: Optional[str] = None
    repeat: int = 1
    position: int = 0
    required_capabilities: List[str] = field(default_factory=list)
    reason: str = ""


@dataclass
class QueryAnalysis:
    original_query: str
    sub_intents: List[SubIntent] = field(default_factory=list)
    entities: Entities = field(default_factory=Entities)
    clusters: List[str] = field(default_factory=list)
    ambiguity_flags: List[str] = field(default_factory=list)
    requires_clarification: bool = False
    clarification_question: Optional[str] = None
    out_of_scope: bool = False
    # Action sub-intents the deterministic path could not confidently resolve to a
    # tool (populated by the reasoner's gap-filler). The orchestrator either
    # resolves them via the LLM (if enabled) or asks the user to clarify.
    unresolved_intents: List[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Tool candidates & selection
# --------------------------------------------------------------------------- #
@dataclass
class ToolCandidate:
    tool_id: str
    score: float
    cluster: str = ""
    side_effects: str = "read"
    source: str = ""          # which retrieval signal surfaced it
    reason: str = ""


@dataclass
class SelectedTool:
    tool_id: str
    confidence: float
    cluster: str = ""
    side_effects: str = "read"
    selection_reason: str = ""
    alternatives_rejected: List[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Execution plan
# --------------------------------------------------------------------------- #
@dataclass
class PlanStep:
    step_number: int
    tool_id: str
    depends_on: List[int] = field(default_factory=list)
    input_mapping: Dict[str, str] = field(default_factory=dict)
    repeat_count: int = 1
    parallel_group: Optional[int] = None


@dataclass
class ExecutionPlan:
    steps: List[PlanStep] = field(default_factory=list)
    parallel_groups: List[List[int]] = field(default_factory=list)
    estimated_latency_ms: int = 0
    data_flow_graph: Dict[int, List[int]] = field(default_factory=dict)

    def ordered_tool_ids(self) -> List[str]:
        """Flatten steps into a call plan (ids may repeat for repeat_count)."""
        plan: List[str] = []
        for step in self.steps:
            plan.extend([step.tool_id] * max(1, step.repeat_count))
        return plan


# --------------------------------------------------------------------------- #
# Explainability + final response
# --------------------------------------------------------------------------- #
@dataclass
class TokenSavings:
    full_catalog_tokens: int
    routed_subset_tokens: int
    savings_percent: float


@dataclass
class Explanation:
    query: str
    intent_decomposition: List[str] = field(default_factory=list)
    clusters_selected: List[str] = field(default_factory=list)
    candidates_considered: int = 0
    candidates_after_dedup: int = 0
    selected_tools: List[SelectedTool] = field(default_factory=list)
    token_savings: Optional[TokenSavings] = None
    latency_ms: float = 0.0
    fallback_triggered: bool = False
    timeline: List[str] = field(default_factory=list)
    tier: str = ""
    # Sub-intents that stayed genuinely unresolved (no confident tool match,
    # LLM gap-resolve unavailable/unsuccessful) even though the response as a
    # whole still proceeded with everything else it WAS confident about,
    # rather than discarding all of it over one residual gap. Additive/never
    # affects to_harness_dict, which reads a fixed key set.
    partial_gaps: List[str] = field(default_factory=list)


@dataclass
class RouteResponse:
    query: str
    selected_tools: List[SelectedTool] = field(default_factory=list)
    plan: ExecutionPlan = field(default_factory=ExecutionPlan)
    clarify: bool = False
    clarify_question: Optional[str] = None
    out_of_scope: bool = False
    explanation: Optional[Explanation] = None
    llm_calls_made: int = 0
    # Ranked candidate list with calibrated confidence (the 98%/74%/32% view).
    # Additive — does not affect selection.
    ranked_candidates: List[Dict[str, Any]] = field(default_factory=list)

    # --- harness-compatible view -------------------------------------------- #
    def to_harness_dict(self) -> Dict[str, Any]:
        """The contract expected by ``run_benchmark.py``.

        The four scored keys (selected_tools, plan, clarify, clarify_question)
        are unchanged and byte-compatible; ``ranked_candidates`` is an additive
        key the scorer ignores (it reads only the four) and Phase-8 MRR uses.
        """
        return {
            "selected_tools": [t.tool_id for t in self.selected_tools],
            "plan": self.plan.ordered_tool_ids(),
            "clarify": self.clarify,
            "clarify_question": self.clarify_question,
            "ranked_candidates": self.ranked_candidates,
        }

    def to_api_dict(self) -> Dict[str, Any]:
        """Rich response for the API / SDK clients."""
        exp = self.explanation
        return {
            "query": self.query,
            "selected_tools": [
                {
                    "tool_id": t.tool_id,
                    "confidence": round(t.confidence, 4),
                    "cluster": t.cluster,
                    "side_effects": t.side_effects,
                    "selection_reason": t.selection_reason,
                    "alternatives_rejected": t.alternatives_rejected,
                }
                for t in self.selected_tools
            ],
            "plan": {
                "steps": [
                    {
                        "step_number": s.step_number,
                        "tool_id": s.tool_id,
                        "depends_on": s.depends_on,
                        "input_mapping": s.input_mapping,
                        "repeat_count": s.repeat_count,
                        "parallel_group": s.parallel_group,
                    }
                    for s in self.plan.steps
                ],
                "parallel_groups": self.plan.parallel_groups,
                "estimated_latency_ms": self.plan.estimated_latency_ms,
                "data_flow_graph": {str(k): v for k, v in self.plan.data_flow_graph.items()},
                "call_plan": self.plan.ordered_tool_ids(),
            },
            "clarify": self.clarify,
            "clarify_question": self.clarify_question,
            "out_of_scope": self.out_of_scope,
            "llm_calls_made": self.llm_calls_made,
            "ranked_candidates": self.ranked_candidates,
            "explanation": _explanation_dict(exp) if exp else None,
        }


def _explanation_dict(exp: Explanation) -> Dict[str, Any]:
    return {
        "query": exp.query,
        "intent_decomposition": exp.intent_decomposition,
        "clusters_selected": exp.clusters_selected,
        "candidates_considered": exp.candidates_considered,
        "candidates_after_dedup": exp.candidates_after_dedup,
        "tier": exp.tier,
        "fallback_triggered": exp.fallback_triggered,
        "latency_ms": round(exp.latency_ms, 2),
        "timeline": exp.timeline,
        "partial_gaps": exp.partial_gaps,
        "selected_tools": [
            {
                "tool_id": t.tool_id,
                "confidence": round(t.confidence, 4),
                "selection_reason": t.selection_reason,
                "alternatives_rejected": t.alternatives_rejected,
            }
            for t in exp.selected_tools
        ],
        "token_savings": (
            {
                "full_catalog_tokens": exp.token_savings.full_catalog_tokens,
                "routed_subset_tokens": exp.token_savings.routed_subset_tokens,
                "savings_percent": round(exp.token_savings.savings_percent, 2),
            }
            if exp.token_savings
            else None
        ),
    }
