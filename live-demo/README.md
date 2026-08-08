# Intelligent Tool Router — Live Demo (Frontend)

A polished, animated frontend that showcases the Intelligent Tool Router
live. This folder contains **only the UI** — it talks to the real,
independently-running middleware over plain HTTP, exactly the way any other
platform, app, or LLM client would integrate with it.

## Architecture

```
   live-demo/frontend  --HTTP-->  intelligent-tool-router/backend
   (this folder, the UI)          (the middleware — runs on its own,
                                    from its own folder, its own venv)
```

The middleware is **not vendored or duplicated here** — there is exactly one
copy of it, in `../intelligent-tool-router/backend`, and it runs completely
independently of this frontend. That's the point: the middleware is a
standalone service with a plain HTTP API, so this frontend is just one of
potentially many things that can call it — any other app, script, or LLM
integration talks to the exact same running instance the same way.

## Quickstart

**1. Start the middleware** (from its own folder — see that project's own
README for full setup if this is a fresh checkout):
```bash
cd intelligent-tool-router/backend
source venv/bin/activate
uvicorn app.main:app --port 8000
```
Confirm it's up:
```bash
curl http://localhost:8000/api/v1/health
# {"status":"ok","catalog_tools":64,...}
```

**2. Start this frontend:**
```bash
cd live-demo/frontend
npm install
npm run dev
```
Open the URL Vite prints (default `http://localhost:5173`).

**Requirements:** Node.js 22+ for the frontend (see `SETUP_GUIDE.md` for
why, and what to do if you're on an older Node). The middleware's own
requirements (Python 3.9+) are documented in its own project.

If the frontend loads before the middleware is up, it shows a clear
"Can't reach the router at http://localhost:8000 — is it running?" state
(with the exact command to start it) instead of crashing or faking data.
To point the frontend at a middleware running somewhere else, copy
`frontend/.env.example` to `frontend/.env.local` and edit
`VITE_API_BASE_URL`.

## What's in here

- **`frontend/`** — the demo UI only. React + TypeScript + Vite, Tailwind
  CSS v4, Framer Motion. Talks to the middleware over plain HTTP (CORS is
  wide open on the middleware for local dev). No backend code, no routing
  logic, and no secrets live in this folder.

## What the demo shows

- **Hero + query box** — free-text input plus example chips, including an
  out-of-scope example ("what's the capital of France") and an
  under-specified one ("Send it to the team.") to demonstrate the `clarify`
  flow (answer inline and it re-submits the merged query).
- **Results** — animated tool cards (confidence, cluster badge, read/write
  side-effect badge, selection reason, rejected alternatives), a
  step-by-step / parallel execution plan with dependency arrows, and a
  token-savings panel that counts down from the full catalog token count to
  the routed subset.
- **Catalog switcher** — hot-swaps between `enterprise` / `crest` /
  `productivity` / `mega` via `POST /catalog/load` and shows the new tool
  count, live.
- **Benchmark showcase** — runs the scored 29-case internal benchmark live
  and animates in the pass rate, accuracy, token savings, and a
  per-category breakdown.
- **Light/dark theme** — a toggle in the top-right corner. Respects
  `prefers-color-scheme` on first load and remembers your choice afterward.

## Live LLM gateway (optional layer)

The middleware's deterministic routing needs no LLM and no API key at all
— that's the default, and it's what powers everything above. A real,
provider-agnostic LLM layer can additionally be enabled on the middleware
side (`ENABLE_LLM=true`, `LLM_PROVIDER=gateway`, pointed at a real Bedrock
gateway) for genuinely ambiguous queries the deterministic path can't
resolve on its own. That configuration lives entirely in the middleware
project's own `.env` — nothing about it touches this frontend folder.

## See also

- `SETUP_GUIDE.md` — complete first-time setup instructions for a new
  machine (includes setting up the middleware, not just this frontend).
- `DEMO_SCRIPT.md` — a speaking script for presenting this live.
