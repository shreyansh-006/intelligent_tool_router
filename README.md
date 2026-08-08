## Project Overview

**Intelligent Tool Router** is our submission for the Crest Data AI Innovation Challenge (Problem 02): an AI-native middleware layer that sits between an LLM agent and a large enterprise tool catalog. Instead of stuffing hundreds or thousands of tool definitions into a model's context window, the router takes a natural-language query and returns a small, high-precision subset of relevant tools — complete with confidence scores, an execution plan, and token-savings metrics.

We built it because tool bloat is one of the biggest practical blockers to agentic systems at enterprise scale: every extra tool definition in context costs tokens, adds latency, and increases the chance the model picks the wrong tool. Our router filters a catalog of 60 to 1000+ tools down to just what's needed per query, deterministically by default (no LLM call required), with an optional LLM fallback for genuinely ambiguous cases.

## Technical Design / Architecture Decision Record

Inline summary (full docs live in [intelligent-tool-router/README.md](intelligent-tool-router/README.md), [UNDERSTANDING.md](intelligent-tool-router/UNDERSTANDING.md), and [ONE-PAGER.md](intelligent-tool-router/ONE-PAGER.md)):

- **Hybrid retrieval** — combines embedding similarity (`all-MiniLM-L6-v2`), BM25 keyword search, and Reciprocal Rank Fusion (RRF), followed by a cross-encoder re-rank (`ms-marco-MiniLM-L-6-v2`) for precision.
- **Reasoner** — applies capability matching, scope checks, deduplication, and version resolution on top of the retrieved candidates.
- **Validator** — widens the result set via fallback logic if confidence is too low, to avoid false negatives.
- **Planner** — orders the final tool set and groups independent tools for parallel execution.
- **Optional LLM layer** — provider-agnostic (Bedrock, Anthropic, OpenAI, Gemini), disabled by default (`ENABLE_LLM=false`), and only engaged for ambiguous queries the deterministic pipeline can't confidently resolve.

This keeps the common case fast, cheap, and fully deterministic, while still allowing an LLM tie-breaker when needed.

**Benchmark results** (against the provided 29-case test kit): 29/29 (100%) accuracy, 97% token savings vs. sending the full catalog, 11/11 guardrail tests passed, 7/7 mutation tests passed, 118 passing pytest cases.

## Tech Stack

**Backend / Core**
- Python 3.9+, FastAPI, Pydantic, Uvicorn
- Deterministic core has zero required dependencies beyond the stdlib
- Optional extras: `sentence-transformers`, `rank-bm25`, `boto3` (AWS Bedrock), `anthropic`, `openai`, `google-generativeai`, `mcp` (MCP stdio server), `rich` (TUI)
- Testing/lint: `pytest`, `ruff`
- Docker (`backend/Dockerfile`, `docker-compose.yml`)

**Frontend (live demo)**
- React 19.2, TypeScript 6.0, Vite 8.1, Tailwind CSS v4, Framer Motion, oxlint
- Node.js 22+ required

**Interfaces exposed**
- pip-installable SDK (`backend/tool_router/`)
- FastAPI HTTP gateway (`backend/app/`)
- MCP (Model Context Protocol) stdio server

## Setup & Run Instructions

### 1. Backend / Router API

Using Docker (recommended):
```bash
cd intelligent-tool-router
docker compose up --build
# Gateway available at http://localhost:8000 (OpenAPI docs at /docs)
```

Or locally:
```bash
cd intelligent-tool-router/backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# http://localhost:8000/docs
```

Verify it's up:
```bash
curl http://localhost:8000/api/v1/health
```

To install as an SDK instead of running the gateway:
```bash
cd intelligent-tool-router/backend
pip install -e .
```

Copy the relevant `.env.example` files (`intelligent-tool-router/.env.example`, `intelligent-tool-router/backend/.env.example`) to `.env` and fill in any provider keys if you want to enable the optional LLM layer (`ENABLE_LLM=true`).

### 2. Live Demo Frontend

```bash
cd live-demo/frontend
npm install
npm run dev
# Opens http://localhost:5173
```

Set `VITE_API_BASE_URL` in `live-demo/frontend/.env` (see `.env.example`) to point at the backend gateway (defaults to `http://localhost:8000`).

### 3. Running the Benchmark / Test Suite

```bash
cd intelligent-tool-router
bash backend/scripts/gate.sh          # full gate: tests + benchmark + guardrail + mutation
python reference/router-testkit/harness/run_benchmark.py
pytest -q
```

## Additional Links / Resources

- Hackathon site: https://crest-hackathon.vercel.app/
- Organizer: https://www.crestdata.ai/
- Presentation deck: [live-demo/Intelligent_Tool_Router.pptx](live-demo/Intelligent_Tool_Router.pptx)
- Demo script / walkthrough: [live-demo/DEMO_SCRIPT.md](live-demo/DEMO_SCRIPT.md)
- Problem statement (as given): [reference/Problem.md](reference/Problem.md)
- Evaluation dataset: [reference/crest_tool_catalog_dataset.md](reference/crest_tool_catalog_dataset.md), [reference/router-testkit/catalog/tools_catalog.json](reference/router-testkit/catalog/tools_catalog.json)
- Curated test prompts: [reference/75_curated_prompts.md](reference/75_curated_prompts.md)
- Background reading: [Anthropic — Advanced tool use](https://www.anthropic.com/engineering/advanced-tool-use), [Anthropic — Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
