#!/usr/bin/env bash
# Scripted 3-minute demo — problem → solution → impact, end to end.
# Run from the backend dir:  bash ../demo/story.sh   (or: cd backend && bash ../demo/story.sh)
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$(cd "$HERE/../backend" && pwd)"
cd "$BACKEND"
[[ -x venv/bin/python ]] && PY="venv/bin/python" || PY="python3"

say() { printf "\n\033[1;36m== %s ==\033[0m\n" "$1"; }

say "1. Route + explain + ranked confidence + token savings"
$PY - <<'PY'
from tool_router import ToolRouter
r = ToolRouter.from_catalog_file("data/tools_catalog.json")
res = r.route("pull last quarter's revenue and email the chart to finance@corp.com")
print("selected:")
for t in res.selected_tools:
    print(f"   {t['tool_id']:<38} {t['confidence']*100:5.1f}%  ({t['side_effects']})")
print("plan    :", " → ".join(res.plan))
ts = res.token_savings
print(f"savings : {ts['routed_subset_tokens']} vs {ts['full_catalog_tokens']} tokens "
      f"({ts['savings_percent']:.1f}%)")
PY

say "2. Hot-add a tool — routable immediately, no restart"
$PY - <<'PY'
from tool_router import ToolRouter
r = ToolRouter.from_catalog_file("data/tools_catalog.json")
r.add_tool({"id": "weather.get_current", "name": "get_current_weather",
            "description": "Get the current temperature and conditions for a city.",
            "cluster": "misc", "parameters": [{"name": "city", "type": "string", "required": True}]})
print("added weather.get_current; catalog now", r.tool_count, "tools")
PY

say "3. Execute the plan → final natural-language response (simulated, declared)"
$PY - <<'PY'
from tool_router import ToolRouter
from app.router.execution import execute_plan
r = ToolRouter.from_catalog_file("data/tools_catalog.json")
resp = r._engine.route("pull last quarter's revenue and email the chart to finance@corp.com")
out = execute_plan(r.catalog, resp)
print("final   :", out["final_response"])
PY

say "4. Scale — same engine at 100 / 500 / 1000 / 2000 tools"
$PY harness/run_scale.py

say "5. Judge-supplied catalog routes via the generic path (no code change)"
$PY harness/run_crest.py | tail -4

say "Done — every gate stays green:  bash scripts/gate.sh"
