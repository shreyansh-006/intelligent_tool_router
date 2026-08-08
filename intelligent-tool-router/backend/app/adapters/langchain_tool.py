"""Framework shims — register the router as a single tool inside an agent.

Instead of loading a huge catalog into an agent, give the agent ONE meta-tool
("select_tools") that calls the router and returns the right subset to load.

- ``openai_function_spec()`` — the OpenAI function-calling schema for that meta-tool.
- ``make_langchain_tool(router)`` — a LangChain StructuredTool (if langchain is
  installed) wrapping ``router.route``; falls back to a plain dict descriptor.
"""
from __future__ import annotations

from typing import Any, Dict


def openai_function_spec() -> Dict[str, Any]:
    """OpenAI function-calling spec for a router meta-tool an agent can call."""
    return {
        "type": "function",
        "function": {
            "name": "select_tools",
            "description": (
                "Given a natural-language task, return the small, high-precision "
                "set of tools (and a call plan) needed to accomplish it, chosen "
                "from a large catalog. Call this before attempting a task so you "
                "only load the tools you actually need."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The task in natural language"},
                    "top_k": {"type": "integer", "description": "Max tools to return", "default": 5},
                },
                "required": ["query"],
            },
        },
    }


def make_langchain_tool(router: Any):
    """Return a LangChain tool wrapping ``router.route``.

    ``router`` is a ``tool_router.ToolRouter`` (or anything with ``.route``).
    If langchain is not installed, returns a serializable dict descriptor whose
    ``func`` is still callable.
    """
    def _select_tools(query: str, top_k: int = 5) -> Dict[str, Any]:
        res = router.route(query, format="openai")
        return {"tools": (res.tools or [])[:top_k], "plan": res.plan,
                "clarify": res.clarify, "clarify_question": res.clarify_question}

    try:  # pragma: no cover - depends on optional langchain install
        from langchain_core.tools import StructuredTool

        return StructuredTool.from_function(
            func=_select_tools,
            name="select_tools",
            description=openai_function_spec()["function"]["description"],
        )
    except ImportError:
        return {
            "name": "select_tools",
            "description": openai_function_spec()["function"]["description"],
            "func": _select_tools,
        }
