# Intelligent Tool Router — One-Pager

**Crest Data AI Innovation Challenge · Problem 02 — Intelligent Tool Router for Large Tool Catalogs**

---

### Problem
An AI agent with 60–1000+ tools can't have every tool schema in its prompt. Doing so **burns
tokens** and **degrades accuracy** — the model confuses look-alike tools (`get_user` vs
`fetch_profile`), shows positional bias, and picks wrong or destructive actions. Manual
curation doesn't scale.

### Solution
A **universal routing middleware** between the query and the catalog that returns only the best
`K` tools per query — with an ordered execution plan, confidence scores, and a full
explanation. It understands **intent**, not keywords: *"How hot is Mumbai?"* → a weather tool
even though "weather" is never said; *"the SSN for user U-1002"* → widens from the identity
cluster to the HR record; *"send it to the team"* → asks for clarification instead of
hallucinating a send. It ships as a **pip-installable SDK, an HTTP gateway, and an MCP server**,
with **bidirectional adapters** (OpenAI / Anthropic / MCP / LangChain) so it drops in front of
any agent, and a **provider-agnostic LLM layer** (Bedrock / Anthropic / OpenAI / Gemini) that
uses an **auto-built prompt** and stays off by default.

### Architecture
```
Query → Analyzer (entities, clusters, ambiguity) → Hybrid Retrieval (embeddings + BM25 + RRF
+ cross-encoder re-rank) → Reasoner (capability + scope + dedup + version) → Validator
(coverage self-check) → Fallback widening → Planner (order, repeat, parallel, data-flow)
→ Selected tools + Plan + Explanation.   Optional AWS Bedrock layer for ambiguous live queries.
```

### AI techniques
Dense embeddings (`all-MiniLM-L6-v2`, optional) + Okapi BM25 + Reciprocal Rank Fusion +
cross-encoder re-ranking; signal-based reasoning over tool metadata (mutation-resilient);
confidence-calibrated dynamic-K with side-effect gating; optional LLM planner with 3-layer
caching. **Key design choice:** the LLM is an *expensive fallback*, not a default — the entire
benchmark routes with **0 LLM calls**, so it is fast, free, offline, and robust when Bedrock is down.

### What is real vs mocked
- **Real:** every routing decision, retrieval, reasoning, dedup, versioning, planning,
  fallback, registry guardrails, live catalog add/remove/replace/scale, calibrated confidence,
  the format adapters, MCP server, provider-agnostic LLM layer, auto-prompt builder + offline
  optimizer, generalized evaluator, and benchmark scoring.
- **Simulated (declared):** actual tool *execution*. Tools are schemas, so the executor runs a
  **declared stub runtime** — every step is labeled `simulated` (a couple of handlers do real
  local work: SVG chart, CSV export). Routing is real; execution is simulated and never
  presented as real. The LLM is **off by default** — the graded suite routes at **0 LLM calls**.

### Key metrics
| | Result |
|---|---|
| **Routing correctness** | **29/29 (100%)** on the scored suite (baseline: 24%) |
| **Token savings** | **97%** at 64 tools → **99.5%** at 1000 tools |
| **Latency** | ~1 ms/query @64 tools · ~3 ms @1000 tools · $0/query |
| **Registry guardrail** | 11/11 malformed-submission reason codes correct |
| **Catalog resilience** | 7/7 mutation invariants (add / remove / replace / upgrade / scale) |
| **Tests** | 118 unit/integration green (SDK · adapters · MCP · providers · executor · harness) |

### Evaluation-criteria coverage
- **Tool count & complexity** — 64 starter tools across 13 clusters (near-dups, versions, cross-cluster traps); scales to 1000+.
- **Routing correctness** — correct tools, order, and call counts; 100% on the suite.
- **Catalog change resilience** — new tools routable instantly; removals degrade gracefully.
- **Tool substitution** — routes by capability semantics, not hardcoded ids (rename/replace works with no query change).
- **Versioned tools** — unversioned → current (v2); explicit "legacy v1" → deprecated; never both; ambiguous → clarify.
