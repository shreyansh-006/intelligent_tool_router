# Integration Guide — drop the router in front of any agent

The Intelligent Tool Router is **middleware**. It sits between a user query and
your tool catalog and returns the *small, high-precision* tool subset (plus a
call plan, confidence, and token savings) to hand to your model — instead of
dumping every tool schema into the prompt.

There is nothing platform-specific about it. You integrate at whichever layer
fits your stack:

| You have… | Use | Effort |
|---|---|---|
| Python code / any agent framework | **SDK** (`pip install -e backend`) | 2 lines |
| A non-Python service, or want a network boundary | **HTTP gateway** (`/api/v1/route`) | 1 HTTP call |
| An MCP client (Claude Code / Claude Desktop) | **MCP server** (`tool-router-mcp`) | 1 config block |
| OpenAI / Anthropic / Gemini / LangChain | any of the above + `format=` | +0 lines |

The contract is always the same: **query in → selected tools (in your schema) out.**

---

## The universal pattern

```
your_query ──▶ router.route(query, format="<your platform>") ──▶ result.tools
                                                                     │
                                              pass straight into your model's tools=[...]
```

`format` accepts `native | openai | anthropic | mcp | langchain`. For any format
other than `native`, `result.tools` is the selected subset already serialized in
that platform's tool-schema shape — no re-lookup, no glue code.

---

## 1. SDK (in-process, zero deps)

```bash
cd backend && pip install -e .        # stdlib-only core; extras: .[api] .[st] .[llm] .[mcp]
```

```python
from tool_router import ToolRouter

router = ToolRouter.from_catalog_file("data/tools_catalog.json")
result = router.route("pull last quarter revenue and email the chart to finance@corp.com")

result.tool_ids        # ['fin.get_revenue_report', 'bi.generate_chart', 'comm.send_email_with_attachment']
result.plan            # ordered call plan
result.clarify         # True  -> result.clarify_question is set (ask the user, don't route)
result.out_of_scope    # True  -> no tool fits; answer directly
result.token_savings   # {'savings_percent': 93.8, ...}
```

> **Empty `tool_ids` is not an error.** When `clarify` or `out_of_scope` is true
> the router is deliberately returning no tools. Always branch on those two flags
> before treating a result as "nothing found".

### Bring your own catalog (any format)

```python
router = ToolRouter.from_openai_tools(my_openai_tool_list)     # or:
router = ToolRouter.from_anthropic_tools(my_anthropic_tools)
router = ToolRouter.from_mcp_list_tools(mcp_list_tools_result)
router = ToolRouter.from_langchain_tools(my_langchain_tools)
```

### Live catalog updates (no restart)

```python
router.add_tool({...})      # guardrail-checked, re-indexed immediately
router.remove_tool("id")
router.reindex()
```

---

## 2. Wire it to any LLM

The router narrows the catalog; your model does the calling. Two lines change.

### OpenAI

```python
from openai import OpenAI
from tool_router import ToolRouter

client = OpenAI()
router = ToolRouter.from_catalog_file("data/tools_catalog.json")

def ask(query: str):
    routed = router.route(query, format="openai")
    if routed.clarify:      return routed.clarify_question   # ask the user
    if routed.out_of_scope: return client.responses.create(model="gpt-4.1", input=query)
    return client.chat.completions.create(
        model="gpt-4.1",
        messages=[{"role": "user", "content": query}],
        tools=routed.tools,            # only the routed subset — not the whole catalog
    )
```

### Anthropic (Claude)

```python
from anthropic import Anthropic
from tool_router import ToolRouter

client = Anthropic()
router = ToolRouter.from_catalog_file("data/tools_catalog.json")

routed = router.route("schedule a Zoom with the client and put it on my calendar",
                      format="anthropic")
msg = client.messages.create(
    model="claude-sonnet-5",
    max_tokens=1024,
    messages=[{"role": "user", "content": "..."}],
    tools=routed.tools,                # Anthropic tool blocks, ready to pass
)
```

### Any other model

Use `format="native"` and read `result.selected_tools` (id, confidence,
side_effects, parameters via the catalog). Serialize into whatever shape your
model expects — or add a small exporter in `app/adapters/exporters.py`.

---

## 3. HTTP gateway (language-agnostic)

```bash
cd backend && uvicorn app.main:app --reload      # http://localhost:8000/docs
# or: docker compose up --build
```

**Route one query** — returns the selected subset, optionally in your schema:

```bash
curl -s localhost:8000/api/v1/route \
  -H 'content-type: application/json' \
  -d '{"query": "pull last quarter revenue and email finance", "format": "openai"}'
```

```jsonc
{
  "selected_tools": [{"tool_id": "fin.get_revenue_report", "confidence": 0.93, "side_effects": "read", ...}],
  "plan": {"call_plan": ["fin.get_revenue_report", "bi.generate_chart", "comm.send_email_with_attachment"], ...},
  "clarify": false, "out_of_scope": false,
  "tools": [ /* OpenAI tool blocks, ready to pass to your model */ ],
  "explanation": {"token_savings": {"savings_percent": 93.8}, ...}
}
```

**Route many at once** (evals / test suites — one round-trip):

```bash
curl -s localhost:8000/api/v1/route/batch \
  -H 'content-type: application/json' \
  -d '{"queries": ["restart the payments-api", "what is the capital of France"]}'
# -> {"count": 2, "results": [ {...}, {...} ]}
```

**Add `?execute=true`** to also run the (simulated) plan and get step outputs.

### Full endpoint map

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/route` | route one query (`format`, `?execute=true`) |
| POST | `/api/v1/route/batch` | route up to 256 queries in one call |
| GET | `/api/v1/catalog` | list tools (`?q=`, `?cluster=`) |
| POST | `/api/v1/catalog` | add a tool (guardrail-checked) |
| DELETE | `/api/v1/catalog/{id}` | remove a tool |
| GET | `/api/v1/catalog/available` | list named catalogs + active one |
| POST | `/api/v1/catalog/load` | hot-swap catalog: `{"name": "enterprise\|crest\|productivity"}` |
| POST | `/api/v1/validate` | run registry guardrails on a tool schema |
| GET | `/api/v1/health` · `/api/v1/metrics` | ops |
| POST | `/api/v1/benchmark` | scored 29-case suite |

Errors are typed JSON with a `correlation_id` (never a raw traceback); an
unknown `format` returns **422**, not 500.

---

## 4. MCP server (Claude Code / Desktop)

The flagship integration — the Anthropic "Tool Search Tool" pattern, so a
1000-tool catalog never enters the model's context:

```json
{ "mcpServers": { "tool-router": { "command": "tool-router-mcp" } } }
```

The agent calls `route(query, top_k, format)` and gets back the small subset to
load on demand.

---

## 5. Test / demo it locally

```bash
python script.py "pull last quarter revenue and email the chart to finance"
python script.py                                   # built-in demo queries
python script.py -c productivity "file a Jira bug and DM my manager"
python script.py -f openai "schedule a Zoom with the client"   # show OpenAI schema
python script.py --batch queries.txt               # one query per line
python script.py --json "restart the payments-api" # raw JSON, for piping/asserts
```

Catalogs: `enterprise` (64 tools) · `crest` (53) · `productivity` (23:
Slack / Jira / Google Drive / Zoom / GitHub / Salesforce / …) · or a path to any
`*.json` catalog.

---

## Choosing where to integrate

- **Same Python process as your agent?** → SDK. Lowest latency, zero network.
- **Polyglot stack or a shared routing service?** → HTTP gateway.
- **MCP-based agent?** → MCP server; nothing else to write.
- **Want the model to call tools directly?** → any of the above + `format=` set
  to your platform, then pass `result.tools` into `tools=[...]`.
