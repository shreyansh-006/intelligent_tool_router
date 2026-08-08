"""MCP integration — register the router in an MCP client config.

Run the server:   tool-router-mcp        (needs: pip install '...[mcp]')

Claude Desktop / Claude Code config (mcpServers):

    {
      "mcpServers": {
        "tool-router": { "command": "tool-router-mcp" }
      }
    }

The agent then calls the `route` tool to get the right subset of tools for a
task instead of loading the whole catalog. You can also invoke the pure handler
directly (no MCP dependency), which is what the test-suite does:
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.mcp_server import handle_route, handle_search_tools  # noqa: E402

if __name__ == "__main__":
    r = handle_route("how hot is Mumbai today?", top_k=3, format="anthropic")
    print("route → selected:", r["selected_tools"])
    s = handle_search_tools("send a message to the team channel", k=5)
    print("search → candidates:", [c["tool_id"] for c in s["candidates"]])
