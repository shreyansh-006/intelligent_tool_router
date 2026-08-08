"""Format adapters: import foreign tool catalogs, export the selected subset.

Makes the router a drop-in middleware for any agent stack — OpenAI
function-calling, Anthropic tool-use, MCP, and LangChain.
"""
from app.adapters.exporters import (
    export,
    to_anthropic,
    to_langchain,
    to_mcp,
    to_openai,
)
from app.adapters.importers import (
    from_anthropic_tools,
    from_langchain_tools,
    from_mcp_list_tools,
    from_openai_tools,
)

__all__ = [
    "from_openai_tools",
    "from_anthropic_tools",
    "from_mcp_list_tools",
    "from_langchain_tools",
    "to_openai",
    "to_anthropic",
    "to_mcp",
    "to_langchain",
    "export",
]
