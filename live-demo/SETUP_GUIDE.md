# Setup Guide — Running This Project on a New Laptop

This is a complete, start-to-finish guide for getting the Intelligent Tool
Router live demo running on a machine that has never seen this project
before. Follow it top to bottom the first time; use the **Quick Reference**
below if you've done this once already.

**Two projects, one running independently in front of the other:**
- `intelligent-tool-router/` — the middleware itself (the routing engine).
  Runs completely on its own, as a standalone HTTP service. This is the
  reusable, integrable piece — any frontend, script, or platform can talk
  to it the same way.
- `live-demo/frontend/` — just the UI you're setting up here. It calls the
  middleware over plain HTTP; it doesn't contain or duplicate any routing
  logic itself.

Both need to be copied over and both need to run — the middleware first,
then the frontend.

---

## Quick Reference (for the second time onward)

```bash
# Terminal 1 — the middleware (its own folder, its own venv)
cd intelligent-tool-router/backend
source venv/bin/activate
uvicorn app.main:app --port 8000

# Terminal 2 — the demo frontend
cd live-demo/frontend
npm run dev
```
Open **http://localhost:5173**. Confirm the middleware is alive any time
with `curl http://localhost:8000/api/v1/health`.

If anything below is unfamiliar, or this is the *first* time on this
machine, read on.

---

## 1. What you need on the new laptop

| Requirement | Version | Why |
|---|---|---|
| **Python** | 3.9 or newer | Runs the middleware (FastAPI + routing engine) |
| **Node.js** | **22.x or newer** (not 20) | Runs the Vite dev server for the UI |
| **npm** | comes with Node | Installs frontend dependencies |
| Disk space | ~1 GB free | Python venv + `node_modules` |
| Internet access | only during setup | To `pip install` and `npm install` — no internet needed once running |

**Check what you have:**
```bash
python3 --version
node --version
npm --version
```

> **Node version matters more than people expect.** The frontend's build
> tooling (Vite) uses a Node API (`node:util`'s `styleText`) that only exists
> in Node 21.7+ / 22+. On Node 20 or older, `npm run dev` fails with a
> `SyntaxError` that has nothing obviously to do with Node versions — it just
> looks like a broken install. If `node --version` prints anything starting
> with `v20` or lower, install a newer Node first:
> ```bash
> # using nvm (recommended — https://github.com/nvm-sh/nvm)
> nvm install 22
> nvm use 22
> ```
> If you don't have `nvm`, install Node 22+ from https://nodejs.org (LTS or
> current) instead.

Python's version is much more forgiving — anything 3.9+ works, no special
install needed beyond what's likely already on the machine (check with
`python3 --version`; on macOS this is preinstalled, on a fresh Linux box you
may need `sudo apt install python3 python3-venv` or your distro's equivalent).

---

## 2. Get the files onto the new laptop

Neither project is published anywhere — you're moving both folders (they're
siblings, e.g. under `Intelligent Tool Route/`). Any of these work:

- **Zip and transfer**: zip both `intelligent-tool-router/` and `live-demo/`
  (excluding `node_modules/` and `venv/` first — see below — keeps it small),
  then AirDrop / USB / cloud-drive it over and unzip on the new machine.
- **Git**, if these have since been put in a repo: `git clone <your-remote>`.
- **Direct copy** (same network / external drive): just copy both folders.

**Before zipping**, delete these if present — they're large, machine-specific,
and get rebuilt fresh by the steps below anyway:
```bash
rm -rf intelligent-tool-router/backend/venv
rm -rf live-demo/frontend/node_modules
```

---

## 3. Set up the middleware (`intelligent-tool-router/backend/`)

```bash
cd intelligent-tool-router/backend
python3 -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

This installs FastAPI, Uvicorn, Pydantic, and the router engine's core
dependencies. It does **not** install `sentence-transformers` / `torch` (a
much larger, optional download) — the engine runs a fast, zero-download
local retrieval backend by default and doesn't need them.

**Start it:**
```bash
uvicorn app.main:app --port 8000
```
You should see Uvicorn print `Uvicorn running on http://127.0.0.1:8000`.
Leave this terminal running — this is the middleware server, and it's meant
to run independently of anything that calls it.

**Verify it's healthy** (in a second terminal, or a browser tab):
```bash
curl http://localhost:8000/api/v1/health
```
Expected response:
```json
{"status":"ok","catalog_tools":64,"embedder_backend":"tfidf-local","llm_enabled":false,"active_catalog":"enterprise"}
```
If you see this, the middleware is fully working — no API keys, no external
services, no internet needed at this point. (`llm_enabled` will read `true`
if a real LLM gateway has been configured in that project's own `.env` —
that's an optional layer, not required for anything above.)

**Try a real query right from the terminal**, if you want proof before
touching the UI at all:
```bash
curl -sS -X POST http://localhost:8000/api/v1/route \
  -H "Content-Type: application/json" \
  -d '{"query":"restart the payments-api service in production"}'
```
You should get back a JSON response with `selected_tools` containing
`it.restart_service` at roughly 96% confidence.

---

## 4. Set up the frontend (`live-demo/frontend/`)

Open a **new terminal** (leave the middleware running in the first one):

```bash
cd live-demo/frontend
npm install
npm run dev
```

Vite will print a local URL — normally:
```
  ➜  Local:   http://localhost:5173/
```
Open that URL in a browser. You should see the animated landing page with a
query box and a handful of example chips.

If instead you get a `SyntaxError` mentioning `styleText` or similar, your
Node version is too old — go back to step 1.

---

## 5. Confirm everything is actually wired together

1. In the browser, click one of the example chips (e.g. *"restart the
   payments-api service in production"*).
2. You should see a brief animated "thinking" state, then a single tool card
   appear (`it.restart_service`) with a confidence bar and a `write` badge.
3. Click the *"pull last quarter's revenue…"* chip — you should get **three**
   tool cards and a connected execution-plan chain underneath them, plus a
   token-savings counter animating down.

If instead you see a message like *"Can't reach the router at
http://localhost:8000 — is it running?"* — the middleware isn't up (or isn't
on port 8000). Go back to Terminal 1 and confirm `uvicorn` is still running
without errors.

---

## Troubleshooting

**"Address already in use" on port 8000 or 5173**
Something else is already listening on that port (maybe a previous run of
this same project still running). Find and stop it:
```bash
lsof -i :8000        # or :5173
kill <PID>
```
Or just use a different port: `uvicorn app.main:app --port 8001` (and update
`live-demo/frontend/.env.example` → `.env.local` → `VITE_API_BASE_URL` to
match).

**`pip install` fails / hangs**
Check internet connectivity. If a corporate proxy/VPN is involved, you may
need `pip install --proxy <your-proxy> -r requirements.txt`, or ask your IT
team for the correct pip configuration.

**`npm install` is very slow or fails on a sandboxed/offline machine**
Same as above — `npm` needs internet the first time. Once `node_modules/`
exists, it isn't needed again unless you run `npm install` fresh.

**Frontend loads but every query shows the "can't reach the router" state**
Almost always means the middleware isn't running, is on a different port
than the frontend expects, or crashed on startup — scroll up in Terminal 1
for a Python traceback.

**I want to reset everything and start clean**
```bash
rm -rf intelligent-tool-router/backend/venv live-demo/frontend/node_modules
```
Then repeat steps 3 and 4.

---

## Stopping everything

`Ctrl+C` in both terminals (middleware and frontend). Nothing runs in the
background beyond those two processes, and nothing needs "uninstalling" —
deleting both folders removes everything.
