"""tool_router — the public SDK facade for the Intelligent Tool Router.

A thin, stable surface over the internal ``app.*`` engine. Import paths under
``app.*`` remain the source of truth (and keep the graded harness working); this
package is what a third party imports to drop the router in front of their agent:

    from tool_router import ToolRouter

    router = ToolRouter.from_catalog_file("my_catalog.json")
    result = router.route("email last quarter's revenue to finance@corp.com")
    print(result.tool_ids)          # ['fin.get_revenue_report', ...]
    print(result.plan)              # ordered call plan
    tools = router.route(q, format="openai").tools   # ready to pass to OpenAI

Bring your own catalog in any major format:

    from tool_router import ToolRouter
    router = ToolRouter.from_openai_tools(my_openai_tool_list)     # (Phase 2)

The core import path is dependency-free (stdlib only). Extras (`api`, `st`,
`llm`, `mcp`) unlock the HTTP gateway, real embeddings, LLM providers, and the
MCP server respectively.
"""
from __future__ import annotations

from tool_router.result import RouteResult
from tool_router.sdk import ToolRouter

# Re-export the stable internal pieces without forcing third-party deps.
from app.catalog.loader import Catalog, load_catalog  # noqa: E402
from app.router.core import Router  # harness adapter (dict in / dict out)  # noqa: E402

__all__ = [
    "ToolRouter",
    "RouteResult",
    "Router",
    "Catalog",
    "load_catalog",
]

__version__ = "1.1.0"
