# UNDERSTANDING.md — Complete Guide to the Intelligent Tool Router

> **Crest Data AI Innovation Challenge · Problem 02 — Intelligent Tool Router for Large Tool Catalogs**
>
> This is a from-scratch, end-to-end guide: the problem, the architecture (every
> component), the request flow, how to **run** it (as a library, an HTTP gateway,
> or an MCP server), and the exact **steps to run the benchmarks**.
>
> **This repo is a middleware component + evaluation suite** — the two deliverables
> the challenge asks for. There is **no UI application**; the router is consumed by
> other software (an agent, a service, an MCP client).

---

## 1. The problem, in one paragraph

An AI agent with 60–1000+ tools can't put every tool schema in its prompt. Doing so
**burns tokens** (mechanical cost) and **degrades accuracy** (cognitive cost) — the model
confuses look-alike tools (`get_user` vs `fetch_profile`), exhibits positional bias, and
picks wrong or destructive actions. Manual curation doesn't scale. The middleware sits
**between the incoming query and the catalog** and returns only the small, high-precision set
of `K` tools the agent should load for that query — with an execution plan, calibrated
confidence scores, and a full explanation.

The five official scored dimensions, and where each is handled:

| Scored dimension | Where it lives |
|---|---|
| Tool count & complexity | `retrieval/` (hierarchical) + `run_scale.py` (100→2000 tools) |
| Routing correctness (tools, order, count) | `agents/reasoner.py` + `agents/planner.py` |
| Catalog-change resilience (add/remove) | `catalog/loader.py` mutations + `run_mutations.py` |
| Tool substitution (replace) | metadata-keyed resolution in `agents/signals.py` |
| Versioned tools (upgrade + backward compat) | `selection/version_resolver.py` |

---

## 2. The five ideas that make it work

1. **Deterministic-first, LLM-optional.** The core routes with hybrid retrieval + a
   signal-based reasoner and calls **0 LLMs** — fast, free, offline, reproducible. An
   optional, provider-agnostic LLM layer engages only for genuinely ambiguous live queries.

2. **Route on generalizable metadata, not hardcoded ids.** Capabilities resolve against tool
   *names, params, capabilities, side-effects, and version families* — so rename / replace /
   upgrade all work without touching code.

3. **Two routing profiles, one engine.** `enterprise_rules` (a tuned lexicon for the graded
   64-tool catalog) and `generic_semantic` (pure multi-intent retrieval for any other
   catalog). The profile is **auto-selected** per catalog.

4. **Every decision is explainable and measurable.** Ranked candidates with calibrated
   confidence, a timeline, token savings — and a generalized harness that scores any catalog
   with per-tool P/R/F1, MRR, order/count accuracy, and latency percentiles.

5. **It's a drop-in.** Ships as a Python SDK, an HTTP gateway, and an MCP server, with
   bidirectional adapters (OpenAI / Anthropic / MCP / LangChain), so it fits in front of any
   agent stack with almost no glue code.

---

## 3. Architecture

### 3.1 The big picture

```
                                  ┌──────────────────── INTEGRATION SURFACES ─────────────────────┐
   your agent / app  ───────────► │  Python SDK (tool_router)  ·  HTTP gateway (FastAPI)  ·        │
                                  │  MCP server  ·  adapters: OpenAI/Anthropic/MCP/LangChain       │
                                  └──────────────────────────────┬────────────────────────────────┘
                                                                 │  query (+ optional context)
                                                                 ▼
                                                    ┌───────────────────────┐  cache (canonical hash)
                                                    │       ANALYZER         │  entities · clusters ·
                                                    │  (agents/analyzer.py)  │  clarify / out-of-scope
                                                    └───────────┬───────────┘
                       LOCAL · $0 · no LLM ────────────────────▼─────────────────────────
        ┌──────────────────────────────────────────────────────────────────────────────────────┐
        │  HYBRID RETRIEVAL  (router/retrieval/)                                                  │
        │    cluster pre-filter → vector (MiniLM or TF-IDF) + BM25 → RRF fusion → cross-encoder   │
        └──────────────────────────────────┬───────────────────────────────────────────────────┘
                                            ▼
                          ┌─────────────────────────────────────┐
                          │  REASONER  (agents/reasoner.py)      │   profile: enterprise_rules
                          │   capability detection → 1 tool per  │            OR generic_semantic
                          │   capability; entity↔param match;    │   (+ dynamic-K on generic path)
                          │   scope (DMS vs S3, chart vs tile)   │
                          └─────────────────┬───────────────────┘
                                            ▼
                          ┌─────────────────────────────────────┐
                          │  VALIDATOR  (agents/validator.py)    │   coverage self-check →
                          │   → FALLBACK widening (resilience/)  │   attachment / PII / incident
                          └─────────────────┬───────────────────┘
                                            ▼
                          ┌─────────────────────────────────────┐
                          │  SELECTION  (selection/)             │   dedup (1 per near-dup group) ·
                          │   dedup · version_resolver · dynamic │   version (prefer current) ·
                          │   -K · confidence calibration        │   calibrated confidence
                          └─────────────────┬───────────────────┘
                                            ▼
                          ┌─────────────────────────────────────┐
                          │  PLANNER  (agents/planner.py)        │   causal order · repeat counts ·
                          │                                       │   parallel groups · data-flow
                          └─────────────────┬───────────────────┘
                                            ▼
             Selected tools + ranked candidates + Plan + Explanation + token savings
                                            │
                        (optional)          ▼
                          ┌─────────────────────────────────────┐
                          │  EXECUTOR  (router/execution/)       │   ?execute=true : run the plan
                          │   depends_on · parallel · retry →    │   (declared stub runtime) →
                          │   ResponseGenerator                  │   final natural-language response
                          └─────────────────────────────────────┘

   OPTIONAL LLM LAYER (agents/providers/ + agents/prompt_builder.py): engages only when
   ENABLE_LLM=true AND the deterministic path is uncertain (generic_semantic / no rule fired).
   Provider-agnostic (Bedrock/Anthropic/OpenAI/Gemini/Null); prompt auto-built from the
   catalog; degrades to the deterministic result on any failure.
```

### 3.2 Components, layer by layer

**Catalog (`app/catalog/`)** — `loader.py` parses a catalog JSON into an in-memory `Catalog`
with derived indexes (clusters, near-duplicate groups, version families, cross-cluster
traps). Everything is derived dynamically — **no hardcoded tool counts**; the same code
serves 10 or 2000 tools. It auto-detects JSON-Schema vs native parameter shapes, supports
live `add_tool` / `remove_tool` / `replace_tool` (hot-swap, no restart), and **auto-selects
the routing profile** (`enterprise_rules` if the enterprise signature tool is present, else
`generic_semantic`).

**Retrieval (`app/router/retrieval/`)** — the local, $0 shortlisting pipeline:
- `embedder.py` — TF-IDF (default, zero-dependency) or sentence-transformers (`USE_ST=1`).
- `bm25_index.py` — Okapi BM25 lexical scoring.
- `fusion.py` — Reciprocal Rank Fusion of vector + BM25 rankings.
- `cross_encoder.py` — joint query↔tool re-ranking of the top fused candidates.
- `cluster_classifier.py` — pre-filters to the likely capability clusters.
- `hybrid.py` — orchestrates all of the above into `retrieve(query) -> ranked candidates`.
- `text.py` — query/tool text expansion (e.g. "screenshot" → image/vision).

**Reasoning (`app/router/agents/`)**:
- `analyzer.py` — extracts entities (email/id/member/version), clusters, and ambiguity /
  out-of-scope flags.
- `signals.py` — the generalizable signal helpers (capability detection, scope, side-effects)
  used to resolve a capability to a tool via **metadata**, not ids.
- `reasoner.py` — turns the query into `Pick`s. `enterprise_rules` runs a tuned capability
  lexicon; `generic_semantic` runs multi-intent retrieval decomposition + **dynamic-K**.
- `validator.py` — coverage self-check; triggers fallback widening when a needed capability
  is missing.
- `planner.py` — orders picks by causal phase (data → transform → deliver), expands repeat
  counts, groups independent steps for parallel execution, builds the data-flow graph.

**Selection (`app/router/selection/`)**:
- `dedup.py` — keeps exactly one tool per near-duplicate group.
- `version_resolver.py` — prefers the current (non-deprecated) tool unless a legacy version
  is explicitly requested; never injects both.
- `dynamic_k.py` — confidence-elbow K with a destructive-tool floor (generic path only).
- `entity_matcher.py` — matches query entities to tool parameters.
- `confidence.py` — the `ConfidenceCalibrator` (logistic map fitted offline by
  `harness/fit_calibrator.py` → `calibrator.json`), turning raw retrieval scores into the
  98%/74%/32%-style spread.

**Resilience (`app/router/resilience/`)** — `fallback.py` (progressive widening on a missing
capability) and `scope_detector.py` (out-of-scope detection so it answers with no tool).

**Guardrails (`app/router/guardrails/`)** — `structural_validator.py` (12-rule registry
intake: id/name/description/params/semver/dangling-replaced-by/…) and `semantic_validator.py`
(description quality + overlap detection). Powers `POST /api/v1/validate`.

**Execution (`app/router/execution/`)** — `executor.py` runs an `ExecutionPlan` (respects
`depends_on`, parallel groups via a thread pool, `input_mapping`, repeat counts, retry →
fallback); `handlers.py` is the **declared stub runtime** (a couple of handlers do real local
work — SVG chart, CSV — the rest are clearly-labeled `simulated`); `response_generator.py`
aggregates step outputs into a final natural-language response.

**Optional LLM layer (`app/router/agents/`)**:
- `providers/` — `LLMProvider` protocol + `Bedrock` / `Anthropic` / `OpenAI` / `Gemini` /
  `Null`, chosen by `LLM_PROVIDER`; shared caching, token/cost accounting, JSON parsing with
  one repair-retry, and the `LLMUnavailableError` → deterministic-fallback contract.
  `get_provider(settings)` is the factory; `llm_client.py` keeps `BedrockClient` as a
  back-compat alias.
- `prompt_builder.py` — **auto-builds** the analyze+reason prompt live from the catalog
  (clusters, near-dup "choose one", version "prefer current", side-effect warnings, per-tool
  few-shot), wraps untrusted input in `<query>`/`<candidates>` with an injection-hardening
  system rule, and loads the optimizer-frozen template (`prompt_template.json`).
- `fewshot_miner.py` — picks the k nearest solved exemplars via the embedder.

**Orchestrator (`app/router/core.py`)** — `ToolRouter` wires the pipeline with minimum LLM
calls; `Router` is the harness adapter (dict in / dict out) used by `run_benchmark.py`.

**Integration surfaces**:
- `tool_router/` — the public **SDK** (`ToolRouter`, `RouteResult`, `Router`, `Catalog`,
  `load_catalog`, `from_openai_tools`/…); `cli.py` provides the console scripts.
- `app/adapters/` — importers (foreign catalog → internal) and exporters (selected subset →
  the caller's `tools=[...]` block) for OpenAI / Anthropic / MCP / LangChain, plus
  `langchain_tool.py` (register the router as one agent tool).
- `app/mcp_server.py` — exposes `route` / `search_tools` as MCP tools.
- `app/api/` — FastAPI gateway: `routes_router` (`/route`), `routes_catalog`
  (`/catalog`), `routes_misc` (`/validate`, `/benchmark`, `/metrics`, `/health`), `deps`
  (shared hot-swappable router), `middleware` (logger-agnostic audit + error handling),
  `schemas` (request models with size caps).

**Utilities (`app/utils/`)** — `token_counter.py` (harness-compatible token estimate),
`cache.py` (TTL+LRU), `logger.py` (structlog or stdlib fallback). `config.py` is 12-factor
settings (pydantic or stdlib dataclass fallback so the core stays dependency-free).

---

## 4. The request flow — what happens on every query

Take *"Pull last quarter's revenue and email the chart to finance@corp.com."*

1. **Cache** — a canonical `sha256(query, sorted-json(context))` key; a hit returns instantly.
2. **Analyzer** — entities `{emails:[finance@corp.com]}`; clusters `{finance, analytics,
   communication}`; not ambiguous, not out-of-scope.
3. **Retrieval** — cluster pre-filter → vector + BM25 → RRF → cross-encoder → ranked
   candidates with scores.
4. **Reasoner** (enterprise profile) — detects three capabilities and resolves each to one
   tool by metadata: revenue report (not earnings), chart *image* (not dashboard tile), email
   *with attachment* (not plain send / not marketing blast).
5. **Validator** — coverage OK (attachment capability present); no widening needed.
6. **Selection** — dedup (one per near-dup group), version resolution, calibrated confidence
   per tool + a ranked candidate list.
7. **Planner** — order `get_revenue_report → generate_chart → send_email_with_attachment`;
   one phase group each; data-flow edges.
8. **Response** — selected tools + ranked candidates + plan + explanation + token savings
   (9,876 → 617 tokens, 93.8%). With `?execute=true`, the executor runs the plan (chart
   handler emits a real SVG; email is a declared stub) → *"Completed 3/3 steps… [execution
   simulated]."*

Special paths: **clarification** (ambiguous/destructive+vague → asks instead of acting),
**out-of-scope** (general knowledge → no tool), **fallback widening** (missing field/scope →
widen retrieval and swap in the right tool), **LLM refine** (only if `ENABLE_LLM=true` and the
deterministic pick was uncertain).

---

## 5. Where everything lives (module map)

```
intelligent-tool-router/
├── backend/
│   ├── tool_router/            PUBLIC SDK  (__init__, sdk, result, cli)  ← pip-installable
│   ├── app/
│   │   ├── catalog/            loader (dynamic indexes, mutations, profile auto-select), mutation_handler
│   │   ├── router/
│   │   │   ├── retrieval/      embedder · bm25_index · cross_encoder · fusion · cluster_classifier · hybrid · text
│   │   │   ├── agents/         analyzer · reasoner · planner · validator · signals · prompts
│   │   │   │   ├── prompt_builder.py · fewshot_miner.py     (auto-prompting)
│   │   │   │   └── providers/  base · null · bedrock · anthropic_api · openai_api · gemini  (any LLM)
│   │   │   ├── selection/      dedup · version_resolver · dynamic_k · entity_matcher · confidence(+calibrator.json)
│   │   │   ├── resilience/     fallback · scope_detector
│   │   │   ├── guardrails/     structural_validator · semantic_validator
│   │   │   ├── execution/      executor · response_generator · handlers   (declared stub runtime)
│   │   │   └── core.py         ToolRouter (engine) + Router (harness adapter)
│   │   ├── adapters/           importers · exporters · schema · langchain_tool   (OpenAI/Anthropic/MCP/LangChain)
│   │   ├── mcp_server.py       MCP server: route / search_tools
│   │   ├── api/                routes_router · routes_catalog · routes_misc · deps · middleware · schemas
│   │   ├── models/ · config.py · utils/(token_counter · cache · logger)
│   │   ├── data/               catalogs + test cases + guardrail fixtures + mutation scenarios
│   │   ├── harness/            gate_runner · run_benchmark · run_guardrail · run_mutations · run_crest
│   │   │                       evaluate · metrics · diff · run_scale · optimize_prompt · fit_calibrator · baseline.json
│   │   ├── examples/           sdk_inprocess · http_client · mcp_client
│   │   ├── scripts/gate.sh · Dockerfile · pyproject.toml · requirements.txt
│   │   └── tests/              118 pytest cases mirroring every gate + capability
│   ├── reference/              original problem inputs (see §9)
│   ├── demo/story.sh           scripted end-to-end demo
│   └── docker-compose.yml · README.md · ONE-PAGER.md · UNDERSTANDING.md
```

**Golden rule:** inner layers never import outer layers. `models/` and `catalog/` are leaves;
`core.py` orchestrates but implements nothing itself.

---

## 6. How to run it

The middleware runs three ways. Pick whichever fits your integration.

### 6.0 One-time setup

```bash
cd intelligent-tool-router/backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt          # for the HTTP gateway / real embeddings
# (the core engine + benchmarks need only the Python standard library)
```

### 6.1 As a library (SDK) — the simplest integration

```bash
pip install -e .          # installs `tool_router` + the console scripts (zero-dep core)
```

```python
from tool_router import ToolRouter

router = ToolRouter.from_catalog_file("data/tools_catalog.json")
result = router.route("pull last quarter's revenue and email the chart to finance@corp.com")

print(result.tool_ids)                     # ['fin.get_revenue_report', 'bi.generate_chart', ...]
print(result.plan)                         # ordered call plan
print(result.token_savings["savings_percent"])

# hand the selected subset straight to your model, already in its format:
openai_tools = router.route(query, format="openai").tools        # or "anthropic" / "mcp" / "langchain"

# bring your own catalog in any format:
router = ToolRouter.from_openai_tools(my_openai_tool_list)        # or from_anthropic_tools / from_mcp_list_tools

# live catalog changes, no restart:
router.add_tool({...}); router.remove_tool("some.tool")
```

### 6.2 As an HTTP gateway (routing API)

```bash
uvicorn app.main:app --reload            # http://localhost:8000/docs   (or: tool-router-serve)
```

```bash
# route only
curl -s localhost:8000/api/v1/route -H 'content-type: application/json' \
  -d '{"query":"email last quarter revenue to finance@corp.com"}'

# route + return tools in OpenAI format, ready to pass to your model
curl -s localhost:8000/api/v1/route -H 'content-type: application/json' \
  -d '{"query":"restart the payments service","format":"openai"}'

# route + execute the plan and return a final response (execution is simulated)
curl -s 'localhost:8000/api/v1/route?execute=true' -H 'content-type: application/json' \
  -d '{"query":"pull revenue and email the chart to finance@corp.com"}'
```

Endpoints: `POST /api/v1/route` (`?execute=true`, body `format`) · `GET/POST/DELETE
/api/v1/catalog` · `POST /api/v1/catalog/load {"name":"crest"|"enterprise"}` · `POST
/api/v1/validate` · `POST /api/v1/benchmark` · `GET /api/v1/metrics` · `GET /api/v1/health`.
Full OpenAPI at `/docs`.

### 6.3 As an MCP server (zero-glue for MCP agents)

```bash
pip install -e '.[mcp]'
tool-router-mcp                          # serves route / search_tools over stdio
```

MCP client config (Claude Desktop / Claude Code):

```json
{ "mcpServers": { "tool-router": { "command": "tool-router-mcp" } } }
```

The agent calls `route(query, top_k, format)` and gets back the small tool subset to load —
so a 1000-tool catalog never enters its context.

### 6.4 With Docker

```bash
docker compose up --build                # routing gateway on :8000 (no keys required)
```

### 6.5 Enabling the optional LLM (any provider)

Off by default (`ENABLE_LLM=false`) — the graded suite routes at **0 LLM calls**. To turn it
on for genuinely ambiguous queries on the generic path:

```bash
export ENABLE_LLM=true
export LLM_PROVIDER=anthropic      # or bedrock | openai | gemini | null
export ANTHROPIC_API_KEY=sk-...    # or AWS_BEDROCK_* / OPENAI_API_KEY / GOOGLE_API_KEY
```

The LLM never overrides deterministic picks on the graded catalog, and any provider failure
degrades gracefully to the deterministic result.

---

## 7. How to run the benchmarks (step by step)

All commands run from `backend/`. The core benchmarks need **no external services and no
keys**.

### 7.1 The one-command gate (recommended)

```bash
bash scripts/gate.sh          # activates the venv, runs all 5 gates, prints one-line verdict
# or, with the venv already active / using its python:
python harness/gate_runner.py
```

This runs the five protected gates in sequence and stops on the first failure:

| Gate | Command it runs | Pass criterion |
|---|---|---|
| **G-UNIT** | `pytest -q` | all 118 tests pass |
| **G-GUARDRAIL** | `run_guardrail.py` | 11/11 intake reason codes correct |
| **G-MUTATIONS** | `run_mutations.py` | 7/7 add/remove/replace/upgrade/scale invariants |
| **G-BM** | `run_benchmark.py --threshold 27` | ≥27 of 29 (actual: 29/29) |
| **G-CREST** | `run_crest.py` | 14/14 (allows the one ambiguous chain step) |

### 7.2 Each gate individually

```bash
python harness/run_benchmark.py --router app.router.core:Router --verbose   # 29/29, ~97% savings
python harness/run_guardrail.py                                             # 11/11
python harness/run_mutations.py                                             # 7/7
python harness/run_crest.py                                                 # 14/14 (53-tool catalog)
python -m pytest -q                                                         # 118 passed
```

`run_benchmark.py` prints a PASS/FAIL line per case, a per-category tally, overall accuracy,
and token savings. `--verbose` explains each failure; `--categories clarification` filters;
`--threshold N` sets the CI exit code; `--out run.json` writes a machine-readable artifact.

### 7.3 The generalized evaluator — score ANY catalog + queries

This is how you'd score against the official Google-Drive inputs (a tool-catalog JSON + a
ground-truth queries JSON) the moment you have them:

```bash
python harness/evaluate.py \
    --catalog data/tools_catalog.json \
    --queries data/test_cases \
    --router app.router.core:Router \
    --out harness/runs/enterprise.json
```

It up-converts the benchmark and CREST formats to one canonical schema and reports **case
accuracy, per-tool precision/recall/F1, MRR, order & count accuracy, latency p50/p95/p99, and
the token-savings distribution**. Flags: `--fail-under 0.9` (CI gate), `--repeat N` (latency
stability), `--verbose` (why each case failed). Example (CREST):

```bash
python harness/evaluate.py --catalog data/crest_tool_catalog.json --queries data/crest_test_cases.json
```

### 7.4 Regression diff — catch silent drift

```bash
python harness/evaluate.py --catalog data/tools_catalog.json --queries data/test_cases --out /tmp/new.json
python harness/diff.py --baseline harness/runs/enterprise.json --current /tmp/new.json
```

Exits non-zero if accuracy or F1 drops, or if any previously-passing case now fails. The
committed `harness/baseline.json` is the locked Phase-0 snapshot.

### 7.5 Scalability numbers

```bash
python harness/run_scale.py                       # or: --sizes 100,1000,5000
```

Synthesizes catalogs at 100 / 500 / 1000 / 2000 tools and reports index-build time, route
p50/p95, and token savings. Reference figures: **1000 tools → ~52 ms index, ~6 ms route,
99.8% savings; 2000 → ~111 ms / ~12 ms / 99.9%.**

### 7.6 Auto-prompting optimizer (offline)

```bash
python harness/optimize_prompt.py                 # sweeps prompt variants, prints a leaderboard
python harness/fit_calibrator.py                  # refit the confidence calibrator artifact
```

`optimize_prompt.py` scores prompt-construction variants against the CREST suite (fitness =
recall − λ·avg-tools), prints a leaderboard, and **freezes the winner** to
`app/router/agents/prompt_template.json` (which `PromptBuilder` then loads at runtime). It
runs fully offline via a deterministic prompt-guided selector; add `--live` to score against a
configured LLM provider instead.

### 7.7 End-to-end demo

```bash
bash ../demo/story.sh    # route+rank → hot-add a tool → execute → scale → judge-supplied catalog
```

### Interpreting the numbers

- **Case accuracy** = the fraction of cases where the right tools were selected, in the right
  order, the right number of times, and no forbidden tool was chosen (clarify/out-of-scope
  handled). This is the headline routing-correctness metric.
- **Precision < 1.0 on the enterprise suite is expected and report-only** — the router may
  select a helpful extra tool the ground truth doesn't strictly require but doesn't forbid;
  the PASS/FAIL oracle only checks required + forbidden + order + count.
- **Token savings** = 1 − (routed subset tokens / full-catalog tokens); grows with catalog
  size (more tools filtered out).

---

## 8. Two routing profiles (same engine)

`Catalog` carries a `routing_profile`, **auto-selected** when the catalog doesn't declare one:

- **`enterprise_rules`** — chosen when the enterprise signature tool (`fin.get_revenue_report`)
  is present (the graded 64-tool catalog). Runs the tuned capability lexicon in `reasoner.py`
  → **29/29**. Honestly a curated lexicon mapped onto tool metadata, not magic generalization.
- **`generic_semantic`** — chosen for **any other catalog** (CREST, imported, judge-supplied).
  Skips the tuned rules and routes purely by multi-intent retrieval decomposition + dynamic-K
  → **14/14** CREST, and works on catalogs the code has never seen.

Switch live: `POST /api/v1/catalog/load {"name":"crest"}`, or `ToolRouter.from_catalog_file(path)`.

This mirrors Anthropic's tool-selection-at-scale guidance: a **retrieval filter that never
loads the full catalog** (the "Tool Search Tool" pattern), tool-use *examples* folded into the
retrieval text, service **namespacing**, and **consolidation/dedup** of overlapping tools.

---

## 9. The `reference/` folder (original problem inputs)

`reference/` preserves the untouched challenge inputs: `Problem.md`, `Hackathon_Guide.md`, the
CREST tool-catalog dataset, and the `router-testkit/` (64-tool catalog, 29 scored cases,
guardrail fixtures, mutation scenarios, and the baseline router to beat). The in-repo `data/`
is derived from these. The **official sample inputs** referenced on the challenge site live in
a separate Google-Drive folder; drop that catalog + queries JSON into `evaluate.py` (§7.3) to
score against exactly what the judges use.

---

## 10. How to extend it

- **Add a tool** — append its metadata to the catalog JSON (or call `router.add_tool(...)` at
  runtime). No code change; it's routable immediately.
- **Support a new catalog** — just load it. Unknown catalogs auto-select `generic_semantic`.
- **Add an LLM provider** — implement `_raw_complete` in a new `providers/*.py` and register it
  in `providers/__init__.py`.
- **Add an integration format** — add an importer/exporter pair in `app/adapters/`.
- **Add a real tool handler** — register it in `execution/handlers.py` (replace a stub with a
  real call). Keep declaring anything simulated.
- **Tune prompts** — edit the search space in `harness/optimize_prompt.py` and re-freeze.

**Guardrail:** after any change, run `bash scripts/gate.sh` — all five gates must stay green.

---

## 11. Troubleshooting

| Symptom | Fix |
|---|---|
| `ModuleNotFoundError: app` | Run harness/pytest from inside `backend/` (it puts itself on the path), or `pip install -e .`. |
| `pip install -e .` fails | Run it from inside `backend/` (that's where `pyproject.toml` lives). |
| `python harness/gate_runner.py` fails on G-UNIT | Use the venv's python (`venv/bin/python harness/gate_runner.py`) or `bash scripts/gate.sh` — it uses `sys.executable`, so pytest resolves correctly. |
| Benchmark not 29/29 after an edit | `run_benchmark.py --verbose` prints the exact reason per failing case; `diff.py` shows what regressed vs baseline. |
| Want the LLM but it's not firing | Set `ENABLE_LLM=true`, a provider key, and note rule-covered queries never call it by design (only ambiguous generic-path queries do). |
| Which LLM does it use? | `LLM_PROVIDER=null\|bedrock\|anthropic\|openai\|gemini`; defaults to off (`null`). |
| `tool-router-mcp` errors | Install the extra: `pip install -e '.[mcp]'`. |
| Precision < 1.0 in `evaluate.py` | Expected and report-only — see §7 "Interpreting the numbers". |
