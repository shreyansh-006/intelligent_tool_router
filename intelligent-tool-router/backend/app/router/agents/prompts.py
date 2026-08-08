"""All LLM prompt templates — single source of truth.

These power the OPTIONAL Bedrock enhancement layer. The deterministic engine
routes without them; when ``ENABLE_LLM=true`` and Bedrock is reachable, the
merged analyze+reason prompt can override the deterministic pick on genuinely
ambiguous queries.
"""
from __future__ import annotations

MERGED_ANALYZE_REASON = """You are the reasoning core of an enterprise tool router.
Given a user query and a shortlist of candidate tools (already retrieved locally),
choose the minimal set of tools that fulfils the query.

Rules:
- Pick exactly ONE tool per capability; never inject near-duplicates together.
- Match parameters to entities in the query (email→email-based lookup, id→id lookup).
- Respect scope: "document system"→DMS not raw S3; "chart"→image not dashboard tile.
- Prefer the current (non-deprecated) tool unless the query explicitly asks for legacy/v1.
- If the query is underspecified or destructive+vague, set needs_clarification=true.
- If no tool applies (general knowledge), return an empty selection.

Return STRICT JSON:
{{
  "selected_tool_ids": [str, ...],
  "order": [str, ...],
  "needs_clarification": bool,
  "clarification_question": str | null,
  "out_of_scope": bool,
  "reasoning": str
}}

QUERY: {query}

CANDIDATE TOOLS:
{candidates}
"""

MERGED_VALIDATE_PLAN = """You are validating and planning a tool execution.
Given the query and selected tools, confirm coverage and produce an ordered plan.

Return STRICT JSON:
{{ "valid": bool, "missing_capability": str | null, "plan": [str, ...] }}

QUERY: {query}
SELECTED: {selected}
"""

SEMANTIC_GUARDRAIL = """Rate whether this tool description is specific enough to
route safely. A description like "does stuff" is too vague. Return STRICT JSON:
{{ "acceptable": bool, "reason": str }}

DESCRIPTION: {description}
"""
