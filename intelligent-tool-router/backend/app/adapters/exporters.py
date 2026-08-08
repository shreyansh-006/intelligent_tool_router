"""Exporters — the SELECTED tool subset → a downstream agent's native tool block.

The reverse of the importers: after the router narrows N tools to K, emit those
K tools already serialized in the caller's schema so they can be passed straight
into an LLM/agent's ``tools=[...]`` argument with no re-lookup. This is the
integration contract that makes the router a true drop-in middleware.
"""
from __future__ import annotations

from typing import Any, Dict, List

from app.adapters.schema import json_schema_from_params


def _tools(tool_ids: List[str], catalog) -> List[Dict[str, Any]]:
    return [catalog.get(tid) for tid in tool_ids if catalog.get(tid)]


def to_openai(tool_ids: List[str], catalog) -> List[Dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["id"],
                "description": t.get("description", ""),
                "parameters": json_schema_from_params(t.get("parameters", [])),
            },
        }
        for t in _tools(tool_ids, catalog)
    ]


def to_anthropic(tool_ids: List[str], catalog) -> List[Dict[str, Any]]:
    return [
        {
            "name": t["id"],
            "description": t.get("description", ""),
            "input_schema": json_schema_from_params(t.get("parameters", [])),
        }
        for t in _tools(tool_ids, catalog)
    ]


def to_mcp(tool_ids: List[str], catalog) -> List[Dict[str, Any]]:
    return [
        {
            "name": t["id"],
            "description": t.get("description", ""),
            "inputSchema": json_schema_from_params(t.get("parameters", [])),
        }
        for t in _tools(tool_ids, catalog)
    ]


def to_langchain(tool_ids: List[str], catalog) -> List[Dict[str, Any]]:
    """Serializable dicts LangChain's StructuredTool.from_function can consume."""
    return [
        {
            "name": t["id"],
            "description": t.get("description", ""),
            "args_schema": json_schema_from_params(t.get("parameters", [])),
        }
        for t in _tools(tool_ids, catalog)
    ]


_EXPORTERS = {
    "openai": to_openai,
    "anthropic": to_anthropic,
    "mcp": to_mcp,
    "langchain": to_langchain,
}


def export(tool_ids: List[str], catalog, fmt: str) -> List[Dict[str, Any]]:
    fn = _EXPORTERS.get(fmt)
    if fn is None:
        raise ValueError(f"unknown export format {fmt!r}; expected one of {sorted(_EXPORTERS)}")
    return fn(tool_ids, catalog)
