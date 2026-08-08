# intelligent-tool-router

Universal, easily-integrable **tool-routing middleware** for large tool catalogs.
Filters a catalog of 60 → 1000+ tools down to the small, high-precision subset an
agent should actually load for a given query — minimizing token usage while
increasing selection accuracy.

Ships as a **Python SDK**, an **HTTP routing gateway**, and an **MCP server**, with
bidirectional adapters for OpenAI / Anthropic / MCP / LangChain and a
provider-agnostic optional LLM layer. The core is stdlib-only (offline, $0).

```python
from tool_router import ToolRouter

router = ToolRouter.from_catalog_file("data/tools_catalog.json")
result = router.route("pull last quarter's revenue and email the chart to finance@corp.com")
print(result.tool_ids)   # ['fin.get_revenue_report', 'bi.generate_chart', 'comm.send_email_with_attachment']

# hand the selected subset straight to your model:
tools = router.route(query, format="openai").tools
```

Install: `pip install -e .` (core, zero deps). Extras: `.[api]` (HTTP gateway),
`.[st]` (real embeddings), `.[llm]` (Bedrock/Anthropic/OpenAI/Gemini), `.[mcp]`.

Console scripts: `tool-router-serve`, `tool-router-mcp`, `tool-router-bench`,
`tool-router-eval`.

See the repository root `README.md` for the full architecture, benchmarks, and the
five protected evaluation gates.
