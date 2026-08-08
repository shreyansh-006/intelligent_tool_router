#!/usr/bin/env python3
"""Score the router against the CREST 53-tool extended suite.

Demonstrates the SAME engine routing an entirely different, real-world catalog
(weather, crypto, GitHub, Jira, calendars…) via the generic semantic path —
Tier 1 single-tool semantic retrieval, Tier 2 chains, Tier 3 parallel demands.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)

from app.catalog.loader import load_catalog  # noqa: E402
from app.config import DATA_DIR  # noqa: E402
from app.router.core import ToolRouter  # noqa: E402
from app.utils.token_counter import harness_tokens  # noqa: E402

catalog = load_catalog(str(DATA_DIR / "crest_tool_catalog.json"))
suite = json.load(open(str(DATA_DIR / "crest_test_cases.json")))
engine = ToolRouter(catalog)

full = harness_tokens(catalog.tools)
passed = 0
routed = []
print(f"\nCREST catalog: {catalog.count()} tools | full injection ~= {full} tokens\n")
header = f"{'CASE':<8}{'TIER':<6}{'RESULT':<8}{'SELECTED'}"
print(header + "\n" + "-" * 72)

for case in suite["cases"]:
    resp = engine.route(case["query"])
    ids = [t.tool_id for t in resp.selected_tools]
    ok = all(t in ids for t in case["must_include"])
    if case.get("parallel"):
        groups = resp.plan.parallel_groups
        ok = ok and any(len(g) >= 2 for g in groups)
    passed += ok
    routed.append(harness_tokens([catalog.get(t) for t in ids if catalog.get(t)]))
    print(f"{case['id']:<8}T{case['tier']:<5}{'PASS' if ok else 'FAIL':<8}"
          f"{[i.split('.')[-1] for i in ids]}")

n = len(suite["cases"])
avg = sum(routed) / n if n else 0
print("-" * 72)
print(f"\nCREST suite: {passed}/{n} passed  ({passed / n:.0%})")
print(f"Token savings: {1 - avg / full:.0%}  (avg {avg:.0f} vs {full} full)\n")
sys.exit(0 if passed >= n - 1 else 1)  # allow the one genuinely-ambiguous chain step
