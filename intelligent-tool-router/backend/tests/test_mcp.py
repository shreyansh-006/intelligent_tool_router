"""Phase 3 — MCP server handlers + framework shims (no MCP SDK required)."""
from __future__ import annotations

from app.adapters.langchain_tool import make_langchain_tool, openai_function_spec
from app.mcp_server import handle_route, handle_search_tools
from tool_router import ToolRouter

DATA = "data/tools_catalog.json"


def test_handle_route_returns_formatted_tools():
    out = handle_route("email last quarter's revenue to finance@corp.com",
                       top_k=5, format="anthropic")
    assert out["selected_tools"], "expected selected tools"
    assert out["tools"], "expected serialized anthropic tool blocks"
    # every serialized tool corresponds to a selected id
    names = {t["name"] for t in out["tools"]}
    assert names == set(out["selected_tools"])
    assert out["token_savings"]["savings_percent"] > 0


def test_handle_route_respects_top_k():
    out = handle_route("restart the payments service twice", top_k=1, format="openai")
    assert len(out["selected_tools"]) <= 1


def test_handle_search_tools_shortlist():
    out = handle_search_tools("post a note to the team chat", k=5)
    assert 1 <= len(out["candidates"]) <= 5
    assert all("score" in c for c in out["candidates"])


def test_openai_function_spec_shape():
    spec = openai_function_spec()
    assert spec["type"] == "function"
    assert spec["function"]["name"] == "select_tools"
    assert "query" in spec["function"]["parameters"]["properties"]


def test_langchain_shim_callable():
    router = ToolRouter.from_catalog_file(DATA)
    tool = make_langchain_tool(router)
    # dict fallback when langchain isn't installed
    func = tool["func"] if isinstance(tool, dict) else tool.func
    res = func("restart the payments service twice", top_k=3)
    assert "tools" in res and "plan" in res
