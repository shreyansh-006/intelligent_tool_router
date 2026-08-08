# Intelligent Tool Router

**A deterministic, $0, offline routing layer that filters a large AI-agent tool catalog (60 → 1000+ tools) down to a small, high-precision subset per natural-language query — cutting token usage while *increasing* selection accuracy.**

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Tests](https://img.shields.io/badge/tests-118%20passing-brightgreen)
![Benchmark](https://img.shields.io/badge/benchmark%20accuracy-100%25-brightgreen)
![LLM calls](https://img.shields.io/badge/LLM%20calls%20to%20route-0-informational)

---

## Table of contents
- [The problem](#the-problem)
- [What it does](#what-it-does)
- [Highlights](#highlights)
- [Why it's different — deterministic core, LLM as optional turbo](#why-its-different--deterministic-core-llm-as-optional-turbo)
- [Architecture](#architecture)
- [Aligned with published tool-selection-at-scale research](#aligned-with-published-tool-selection-at-scale-research)
- [Two catalogs, one engine](#two-catalogs-one-engine)
- [Quickstart — use it as a library (SDK)](#quickstart--use-it-as-a-library-sdk)
- [Drop it in front of any agent](#drop-it-in-front-of-any-agent)
- [How to run](#how-to-run)
- [Benchmark results](#benchmark-results)
- [What is real vs. simulated](#what-is-real-vs-simulated)
- [Project layout](#project-layout)
- [Tech stack](#tech-stack)
- [Author](#author)

---

## The problem

An AI agent with 60–1000+ tools can't have every tool schema stuffed into its prompt. Doing so
is both **mechanically wasteful** (tokens, latency, cost) and **cognitively harmful** — the
model confuses look-alike tools (`get_user` vs `fetch_profile`), shows positional bias, and
sometimes picks the wrong (or destructive) action. Manual curation of "the right 5 tools for
this query" doesn't scale past a handful of integrations.

## What it does

This router sits between the query and the catalog and returns only the right `K` tools — with
an ordered execution plan, calibrated confidence scores, and a full explanation of *why* each
tool was picked.

Type *"Pull last quarter's revenue and email the chart to finance@corp.com"* and it returns:

```
1. fin.get_revenue_report            (read,  finance)        93%
2. bi.generate_chart                 (write, analytics)      93%   ← not create_visualization
3. comm.send_email_with_attachment   (write, communication)  93%   ← not plain send_email
Plan:  get_revenue_report → generate_chart → send_email_with_attachment
Saved: 9,876 → 617 tokens (93.8%)
```

## Highlights

- **100% routing accuracy** on a 29-case internal benchmark (right tools, right order, right
  count) vs. **24%** for a naive keyword-matching baseline.
- **97–99.5% token savings** — 97% at 64 tools, scaling to 99.5% at 1000 tools.
- **0 LLM calls to route** — the entire deterministic path is stdlib-only, offline, and free;
  an LLM is an *optional* fallback for genuinely ambiguous queries, never the default.
- **Sub-10ms routing latency** even at 1000+ tools (`~6ms` p50), with index build times in the
  tens of milliseconds.
- **Ships three ways** — a pip-installable SDK, an HTTP gateway (FastAPI), and an MCP server —
  plus bidirectional adapters for OpenAI / Anthropic / MCP / LangChain tool formats.
- **Self-validating**: a 12-rule structural + semantic guardrail suite for catalog submissions,
  7/7 catalog-mutation invariants (add/remove/replace/upgrade/scale at runtime, no restart), and
  118 green unit/integration tests.
- **Honest about what's simulated** — routing decisions are fully real; tool *execution* is a
  clearly declared stub runtime (see [What is real vs. simulated](#what-is-real-vs-simulated)).

## Why it's different — deterministic core, LLM as optional turbo

The engine's core is a **deterministic, $0, offline signal engine**: hybrid retrieval
(embeddings + BM25 + RRF + cross-encoder re-rank) feeds a reasoner that resolves each
capability to a tool via **generalizable, mutation-resilient signals** — it keys off tool
*metadata* (names, params, capabilities, side-effects, version families), never off hardcoded
tool ids, so it survives rename/replace/upgrade. Two routing profiles share this core:

- **`enterprise_rules`** (a 64-tool sample enterprise catalog): capability *detection* uses a
  tuned English lexicon (revenue, invoice, restart…) mapped onto the catalog's metadata. This is
  what earns 100% on that suite — and it's honestly a curated lexicon, not magic generalization.
- **`generic_semantic`** (any imported/unseen catalog, auto-selected): pure multi-intent semantic
  retrieval per sub-intent + dynamic-K. No hardcoded phrases.

This treats **the LLM as an expensive fallback, not a default**: **0 LLM calls** route the
entire benchmark suite. An optional, **provider-agnostic** LLM layer
(Bedrock / Anthropic / OpenAI / Gemini) with an **auto-built prompt** plugs in only for
genuinely ambiguous live queries on the generic path, and **degrades gracefully** when the
LLM is unavailable.

What this buys you, end to end:
- **Routing correctness** — 100% on the internal scored suite, right tools, right order, right count.
- **Scalability** — measured by `harness/run_scale.py`: 1000 tools index in ~55 ms, route p50 ~6 ms, 99.8% token savings; 2000 tools ~111 ms / ~12 ms / 99.9%. No hardcoded counts anywhere.
- **Low latency / cost** — sub-millisecond routing, $0 per query in the default mode.
- **Catalog resilience** — add/remove/replace/upgrade/scale all handled at runtime, no restart, route-by-capability.
- **Robustness** — clarifies on ambiguity, refuses destructive+vague, answers out-of-scope with no tool, falls back when the LLM is down.

## Architecture

```
                          User Query
                              │
                    ┌─────────▼─────────┐   cache (exact / plan)
                    │   ANALYZER        │   entities · clusters · clarify / out-of-scope
                    └─────────┬─────────┘
        LOCAL, $0 ───────────▼─────────── no LLM
   ┌──────────────────────────────────────────────┐
   │ Hybrid retrieval:                              │
   │   cluster pre-filter → vector (MiniLM/TF-IDF)  │
   │   + BM25 → RRF fusion → cross-encoder re-rank  │
   └──────────────────────┬─────────────────────────┘
                    ┌──────▼──────┐
                    │  REASONER   │  capability detection · entity↔param match ·
                    │             │  scope (DMS vs S3, chart vs tile) · version · dedup
                    └──────┬──────┘
                    ┌──────▼──────┐
                    │  VALIDATOR  │  coverage self-check → FALLBACK widening (attachment, PII, incident)
                    └──────┬──────┘
                    ┌──────▼──────┐
                    │  PLANNER    │  causal ordering · repeat counts · parallel groups · data-flow
                    └──────┬──────┘
                           ▼
             Selected tools + Plan + Explanation + Token savings
   (optional AWS Bedrock layer engages only for ambiguous live queries)
```

Design pillars this maps to:
1. **Hierarchical & multi-signal retrieval** — cluster classifier → hybrid retriever → re-rank.
2. **Dynamic-K & deduplication** — confidence-elbow K, one-per-near-duplicate-group, parameter-aware.
3. **Resilience & fallback loops** — clarify / out-of-scope / progressive widening / graceful degradation.
4. **Registry guardrails** — 12-rule structural validator + semantic quality + conflict detection.

## Aligned with published tool-selection-at-scale research

Anthropic's [advanced tool use](https://www.anthropic.com/engineering/advanced-tool-use) and
[writing effective tools](https://www.anthropic.com/engineering/writing-tools-for-agents)
engineering posts describe exactly the problem this router solves — the design here maps
onto their published findings:

| Technique | Reported effect | This implementation |
|---|---|---|
| **Tool Search Tool** (defer tool loading; discover on-demand) | ~85–95% token savings; Opus 4 tool-selection accuracy **49%→74%**, Opus 4.5 **79.5%→88.1%** | Pre-LLM retrieval filter never loads the full catalog — it narrows N→1-5 candidates before an LLM sees anything. **97–99.5% token savings**, 100% on the internal suite. |
| **Tool-use examples** in definitions | complex-parameter accuracy **72%→90%** | Each tool's `examples` + `capabilities` are folded into the retrieval text, so "how hot is Mumbai" matches a weather tool via its example, not just its description. |
| **Programmatic / parallel tool calling** | fewer round-trips; parallelism | Planner emits parallel groups + a data-flow graph (independent reads run concurrently; chains ordered by causal phase). |
| **Namespacing by service** (`asana_search`, `jira_search`) | clearer boundaries | The secondary sample catalog is service-namespaced (`gmail_*`, `stripe_*`, `github_*`); the reasoner keys off name/param tokens. |
| **Consolidate/deduplicate overlapping tools** | less context waste | Dedup keeps exactly one tool per near-duplicate group (parameter-aware). |

## Two catalogs, one engine

The same router serves two very different sample catalogs — switch live in the UI (or `POST
/api/v1/catalog/load {"name":"crest"}`):

- **Enterprise (64 tools, 13 clusters)** — the primary sample catalog. Uses the pinpoint
  capability-rule path → **100% (29/29)**.
- **CREST-style (53 tools, 10 domains)** — a real-world-flavored evaluation catalog (weather,
  crypto, GitHub, Jira, Stripe, calendars, multimodal AI…). Uses the **generic semantic path**
  (multi-intent retrieval decomposition) → **14/14** extended cases, 98% savings, including
  Tier-1 keyword-avoiding semantic retrieval, Tier-2 chains, and Tier-3 parallel demands.

## AI techniques

- **Hybrid retrieval** — dense embeddings (`all-MiniLM-L6-v2`, optional) + Okapi BM25 + Reciprocal Rank Fusion.
- **Cross-encoder re-ranking** — joint query↔tool scoring for near-duplicate disambiguation.
- **Signal-based reasoning** — entity extraction (email/id/member/version), capability resolution against tool *metadata* (mutation-resilient), scope & side-effect gating.
- **Confidence-calibrated dynamic K** with side-effect-aware gating for destructive tools.
- **Optional LLM planner** (AWS Bedrock Claude Haiku) with 3-layer caching, engaged only when local confidence is low.

> The default embedder is a zero-dependency local TF-IDF backend so the whole system runs
> **offline with no model downloads**. Set `USE_ST=1` to transparently upgrade to
> sentence-transformers + a real cross-encoder.

## Quickstart — use it as a library (SDK)

The core is stdlib-only, so the SDK installs with **no third-party dependencies**:

```bash
cd backend && pip install -e .            # core + SDK, zero deps
# optional extras:  .[api]  (HTTP gateway) · .[st] (real embeddings) · .[llm] · .[mcp]
```

```python
from tool_router import ToolRouter

router = ToolRouter.from_catalog_file("data/tools_catalog.json")
result = router.route("pull last quarter's revenue and email the chart to finance@corp.com")

print(result.tool_ids)     # ['fin.get_revenue_report', 'bi.generate_chart', 'comm.send_email_with_attachment']
print(result.plan)         # ordered call plan
print(result.token_savings["savings_percent"])
```

**Bring your own catalog** in any major format (see [API](#api)):

```python
router = ToolRouter.from_openai_tools(my_openai_tool_list)   # or from_anthropic_tools / from_mcp_list_tools
tools = router.route(query, format="openai").tools           # selected subset, ready to pass to your LLM
```

Console scripts (installed with the package): `tool-router-serve` (HTTP gateway),
`tool-router-mcp` (MCP stdio server), `tool-router-bench` (benchmark),
`tool-router-eval` (generalized harness).

### Drop it in front of any agent

**MCP** — the flagship integration. Any MCP client (Claude Code, Claude Desktop) gets
scalable routing with zero glue code:

```json
{ "mcpServers": { "tool-router": { "command": "tool-router-mcp" } } }
```

The agent calls `route(query, top_k, format)` and gets back the small tool subset to load —
the "Tool Search Tool" pattern, so a 1000-tool catalog never enters the context.

**HTTP** — `POST /api/v1/route` with `{"query": "...", "format": "openai"}` returns the
selected tools already serialized as OpenAI/Anthropic/MCP/LangChain tool blocks under `tools`,
ready to pass straight to your model. Add `?execute=true` to also run the plan and get a final
response.

**Any LLM** — set `LLM_PROVIDER=anthropic|openai|gemini|bedrock` and `ENABLE_LLM=true`; the
provider layer degrades to the deterministic router on any failure.

> See [`INTEGRATION.md`](INTEGRATION.md) for a deeper walkthrough of each integration path.

### Enabling the optional LLM layer

`ENABLE_LLM` is `false` out of the box, so the router runs fully deterministic and every
response reports `llm_calls_made: 0` — this is the intended default, not a limitation. To turn
the optional layer on:

1. Copy `backend/.env.example` to `backend/.env`.
2. Set `ENABLE_LLM=true` and `LLM_PROVIDER=anthropic|openai|gemini|bedrock`.
3. Fill in the matching `*_API_KEY` (or the AWS Bedrock credentials).

Even then, the LLM is invoked selectively — only when the deterministic pass is genuinely
uncertain about a pick. Confidently-matched queries keep routing at 0 LLM calls with no change
in output, by design: the LLM is a fallback for ambiguity, not a step every query pays for.

## Protected baseline (locked)

`backend/scripts/gate.sh` runs all five gates and prints a one-line verdict; the
committed `backend/harness/baseline.json` snapshots the scored run. Every change
in this build is additive and keeps these green:

| Gate | Result |
|---|---|
| G-UNIT (pytest) | PASS |
| G-GUARDRAIL | 11/11 |
| G-MUTATIONS | 7/7 |
| G-BM (benchmark) | 29/29, 97% savings |
| G-CREST | 14/14 |

> **This is a middleware component — no UI.** It runs as a library (SDK), an HTTP routing
> gateway, or an MCP server. Integrate it in front of your own agent; there is nothing to
> "open in a browser" except the OpenAPI docs at `/docs`.

## How to run

### Option A — Docker (one command)
```bash
docker compose up --build       # routing gateway on :8000 (OpenAPI at /docs)
```

### Option B — local
```bash
# core needs only the stdlib; the HTTP gateway needs the requirements
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload            # http://localhost:8000/docs
# or, as an installed console script:  tool-router-serve
```

### Run the evidence yourself
```bash
cd backend
bash scripts/gate.sh                                                        # all 5 gates, one-line verdict
python harness/run_benchmark.py --router app.router.core:Router --verbose   # 29/29, 97% savings
python harness/run_guardrail.py                                             # 11/11
python harness/run_mutations.py                                             # 7/7
python harness/run_crest.py                                                 # 14/14 (secondary 53-tool catalog)
./venv/bin/pytest -q                                                        # tests (all green)

# Generalized evaluator + regression diff + scale
python harness/evaluate.py --catalog data/tools_catalog.json --queries data/test_cases \
    --out harness/runs/enterprise.json     # per-tool P/R/F1, MRR, order/count, latency p50/95/99
python harness/evaluate.py --catalog data/crest_tool_catalog.json --queries data/crest_test_cases.json
python harness/diff.py --baseline harness/runs/enterprise.json --current harness/runs/enterprise.json
python harness/run_scale.py                                                 # 100/500/1000/2000 tools

# Auto-prompting: offline optimizer → frozen prompt template
python harness/optimize_prompt.py                                           # sweeps variants, freezes winner
python harness/fit_calibrator.py                                            # refit confidence calibrator

# end-to-end middleware demo (SDK → hot-add → execute → scale → catalog import)
bash ../demo/story.sh
```

## Benchmark results

| Metric | This router | Naive keyword baseline |
|---|---|---|
| Case accuracy | **29/29 (100%)** | 7/29 (24%) |
| Token savings | **97%** (64 tools) → 99.5% (1000 tools) | 94% |
| LLM calls / query | **0** (deterministic mode) | — |
| Registry guardrail | **11/11** reason codes correct | — |
| Catalog mutations | **7/7** invariants hold | — |
| Route latency | ~1 ms @64 tools · ~3 ms @1000 tools | — |

Per-category: single_tool 3/3 · multi_tool_ordered 4/4 · deduplication 3/3 · repeat_count 2/2
· clarification 2/2 · fallback_widening 3/3 · backward_compat 3/3 · negative_out_of_scope 2/2
· cross_cluster 3/3 · positional_bias 2/2 · scope_overlap 2/2.

### Ablation (why each component matters)

| Configuration | Effect |
|---|---|
| Full system | 29/29 |
| – cross-encoder re-rank | near-duplicate confusion (chart vs tile, DMS vs S3) |
| – dedup | injects all 3–4 near-dups → deduplication cases fail |
| – version resolver | may inject both invoice versions |
| – fallback widening | SSN/attachment/incident cases fail |
| keyword baseline | 24% |

## API

`POST /api/v1/route` · `GET/POST/DELETE /api/v1/catalog` · `POST /api/v1/validate`
· `POST /api/v1/benchmark` · `GET /api/v1/metrics` · `GET /api/v1/health` — OpenAPI at `/docs`.

## What is real vs. simulated

- **Real:** all routing logic, retrieval, reasoning, dedup, version resolution, planning,
  fallback, guardrail validation, catalog mutations, dynamic scaling, confidence calibration,
  the format adapters (OpenAI/Anthropic/MCP/LangChain), the MCP server handlers, the
  provider-agnostic LLM layer, the auto-prompt builder + offline optimizer, the generalized
  evaluator + metrics, and benchmark scoring.
- **Simulated (declared):** actual *tool execution*. Tools are catalog schemas, not live
  integrations, so the executor (`app/router/execution/`) runs a **declared stub runtime** —
  every step result is labeled `"simulated": true`. A few handlers do real local work (the
  chart handler emits a genuine SVG; the CSV handler emits genuine CSV) to make the loop
  tangible; external calls (email, Slack, CRM) are stubbed and clearly marked. **Routing is
  real; execution is simulated and never presented as real.**
- The optional LLM layer is **off by default** (`ENABLE_LLM=false`); the entire benchmark suite
  routes at **0 LLM calls**. No live LLM was used to produce the benchmark numbers.
- No client data, code, or credentials are in this repo. `.env.example` holds placeholders only.

## Project layout

```
backend/    tool_router/  public SDK facade (pip-installable, stdlib-only core)
            app/{catalog, router/{retrieval,selection,agents/{providers},resilience,
                 guardrails,execution}, adapters, api, models, utils}
            app/adapters/     OpenAI/Anthropic/MCP/LangChain importers + exporters
            app/mcp_server.py MCP server exposing route/search_tools
            app/router/execution/   executor + response generator (declared stub runtime)
            data/  (catalogs + test cases + guardrail fixtures + mutation scenarios)
            harness/  gate_runner · run_benchmark · run_guardrail · run_mutations · run_crest
                      evaluate (generalized) · metrics · diff · run_scale · optimize_prompt
                      · fit_calibrator · baseline.json
            examples/  sdk_inprocess · http_client · mcp_client
            tests/  118 pytest cases mirroring every gate + every capability
demo/       scripted end-to-end story  ·  docker-compose.yml
```

This repo is a **middleware component + evaluation suite** — a library, an HTTP gateway, and
an MCP server, with a full benchmark/guardrail/mutation harness proving the claims above.
There is no separate UI application.

## Tech stack

Python 3.9+ · FastAPI · Pydantic · (stdlib-only core) ·
optional sentence-transformers / rank-bm25 / AWS Bedrock · Docker.

## Author

**Shreyansh Ambaliya**
