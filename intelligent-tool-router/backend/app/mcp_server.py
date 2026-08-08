"""MCP server — expose the router as a meta-tool over the Model Context Protocol.

This is the flagship integrability surface: any MCP-capable agent (Claude Code,
Claude Desktop, …) gains scalable tool routing with *zero* integration code —
the "Tool Search Tool" pattern. Instead of loading a 1000-tool catalog into the
context, the agent calls one of:

    route(query, top_k=5, format="anthropic", execute=False)
        → the small, ranked subset of tools to actually load (plus a plan)
    search_tools(query, k=10)
        → a lightweight shortlist for discovery

The heavy ``mcp`` dependency is guarded behind the ``[mcp]`` extra and imported
lazily. The request handlers below are pure and dependency-free, so they can be
unit-tested (and reused) without the MCP SDK installed.
"""
from __future__ import annotations

import os
from typing import Any, Dict, Optional

from app.adapters import exporters
from app.catalog.loader import load_catalog
from app.config import DATA_DIR
from app.router.core import ToolRouter

_engine: Optional[ToolRouter] = None


def _get_engine() -> ToolRouter:
    global _engine
    if _engine is None:
        path = os.getenv("CATALOG_PATH", str(DATA_DIR / "tools_catalog.json"))
        _engine = ToolRouter(load_catalog(path))
    return _engine


# --------------------------------------------------------------------------- #
# Pure handlers (no MCP dependency) — the testable core
# --------------------------------------------------------------------------- #
def handle_route(query: str, top_k: int = 5, format: str = "anthropic",
                 execute: bool = False) -> Dict[str, Any]:
    """Route a query and return the tool subset in the caller's format."""
    engine = _get_engine()
    resp = engine.route(query)
    out = resp.to_api_dict()
    tool_ids = [t["tool_id"] for t in out["selected_tools"]][: max(1, top_k)] if top_k else \
        [t["tool_id"] for t in out["selected_tools"]]
    result: Dict[str, Any] = {
        "selected_tools": tool_ids,
        "plan": out["plan"]["call_plan"],
        "clarify": out["clarify"],
        "clarify_question": out["clarify_question"],
        "out_of_scope": out["out_of_scope"],
        "tools": exporters.export(tool_ids, engine.catalog,
                                  format if format != "native" else "anthropic"),
        "token_savings": (out.get("explanation") or {}).get("token_savings"),
    }
    if execute:
        try:
            from app.router.execution.executor import execute_plan

            result["execution"] = execute_plan(engine.catalog, resp)
        except Exception as exc:  # executor optional / stubbed
            result["execution_error"] = str(exc)
    return result


def handle_search_tools(query: str, k: int = 10) -> Dict[str, Any]:
    """Return a lightweight ranked shortlist for tool discovery."""
    engine = _get_engine()
    cands = engine.retriever.retrieve(query, top_n=max(1, k))
    ids = [c.tool_id for c in cands][:k]
    return {
        "query": query,
        "candidates": [
            {"tool_id": c.tool_id, "cluster": c.cluster, "score": round(c.score, 4)}
            for c in cands[:k]
        ],
        "tools": exporters.export(ids, engine.catalog, "anthropic"),
    }


# --------------------------------------------------------------------------- #
# MCP wiring (needs the [mcp] extra) — thin adapter over the pure handlers
# --------------------------------------------------------------------------- #
def build_server():
    """Construct a FastMCP server exposing route/search_tools. Lazy MCP import."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise ImportError(
            "MCP server needs the [mcp] extra: pip install 'intelligent-tool-router[mcp]'"
        ) from exc

    server = FastMCP("intelligent-tool-router")

    @server.tool()
    def route(query: str, top_k: int = 5, format: str = "anthropic",
              execute: bool = False) -> Dict[str, Any]:
        """Route a natural-language request to the best K tools from the catalog."""
        return handle_route(query, top_k=top_k, format=format, execute=execute)

    @server.tool()
    def search_tools(query: str, k: int = 10) -> Dict[str, Any]:
        """Return a ranked shortlist of candidate tools for a query."""
        return handle_search_tools(query, k=k)

    return server


def run_stdio() -> None:  # pragma: no cover - process entry point
    """Console entry (tool-router-mcp): serve over stdio."""
    build_server().run()
