"""ToolRouter — the public SDK entry point.

Wraps the internal ``app.router.core.ToolRouter`` engine with ergonomic
constructors (from a file, a dict, or a foreign tool-schema list) and a
``route()`` that returns the stable :class:`RouteResult`.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from tool_router.result import RouteResult


class ToolRouter:
    """Drop-in routing middleware. Give it a catalog, ask it to route a query."""

    def __init__(self, catalog: Any, settings: Any = None) -> None:
        from app.catalog.loader import Catalog
        from app.router.core import ToolRouter as _Engine

        if isinstance(catalog, dict):
            catalog = Catalog(catalog)
        self._engine = _Engine(catalog, settings)
        self.catalog = self._engine.catalog

    # ------------------------------------------------------------------ #
    # Constructors — bring your own catalog in any format
    # ------------------------------------------------------------------ #
    @classmethod
    def from_catalog_file(cls, path: str, settings: Any = None) -> "ToolRouter":
        from app.catalog.loader import load_catalog

        return cls(load_catalog(path), settings)

    @classmethod
    def from_catalog(cls, raw: Dict[str, Any], settings: Any = None) -> "ToolRouter":
        return cls(raw, settings)

    @classmethod
    def from_openai_tools(cls, tools: List[Dict[str, Any]], settings: Any = None) -> "ToolRouter":
        from app.adapters.importers import from_openai_tools

        return cls(from_openai_tools(tools), settings)

    @classmethod
    def from_anthropic_tools(cls, tools: List[Dict[str, Any]], settings: Any = None) -> "ToolRouter":
        from app.adapters.importers import from_anthropic_tools

        return cls(from_anthropic_tools(tools), settings)

    @classmethod
    def from_mcp_list_tools(cls, result: Any, settings: Any = None) -> "ToolRouter":
        from app.adapters.importers import from_mcp_list_tools

        return cls(from_mcp_list_tools(result), settings)

    @classmethod
    def from_langchain_tools(cls, tools: Any, settings: Any = None) -> "ToolRouter":
        from app.adapters.importers import from_langchain_tools

        return cls(from_langchain_tools(tools), settings)

    # ------------------------------------------------------------------ #
    # Routing
    # ------------------------------------------------------------------ #
    def route(
        self,
        query: str,
        context: Optional[Dict[str, Any]] = None,
        format: str = "native",
    ) -> RouteResult:
        """Route a query. ``format`` in {native, openai, anthropic, langchain, mcp}.

        For non-native formats, ``result.tools`` holds the selected tools already
        serialized in the caller's schema, ready to pass to their LLM/agent.
        """
        resp = self._engine.route(query, context)
        result = RouteResult.from_response(resp)
        if format and format != "native":
            from app.adapters import exporters

            result.tools = exporters.export(result.tool_ids, self.catalog, format)
        return result

    # ------------------------------------------------------------------ #
    # Live catalog management (hot-swap, no restart)
    # ------------------------------------------------------------------ #
    def add_tool(self, tool: Dict[str, Any]) -> None:
        self.catalog.add_tool(tool)
        self._engine.reindex()

    def remove_tool(self, tool_id: str) -> Dict[str, Any]:
        removed = self.catalog.remove_tool(tool_id)
        self._engine.reindex()
        return removed

    def reindex(self) -> None:
        self._engine.reindex()

    @property
    def tool_count(self) -> int:
        return self.catalog.count()
