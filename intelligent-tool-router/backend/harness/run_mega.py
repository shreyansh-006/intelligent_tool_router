#!/usr/bin/env python3
"""Accuracy harness for the 150+ tool multi-domain catalog.

Measures, over the labeled cases in ``data/mega_test_cases.json``:
  * recall   — fraction of required (must_include) tools that were selected
  * exact    — every required tool present AND no must_exclude trap selected
  * extras   — average count of selected tools beyond those required (precision proxy)
  * savings  — token savings vs dumping all 150+ tools

Run before/after a retrieval change to see the effect. Exits non-zero if recall
drops below RECALL_GATE, so it can act as a regression gate.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.catalog.loader import load_catalog  # noqa: E402
from app.router.core import ToolRouter  # noqa: E402
from app.utils.token_counter import harness_tokens  # noqa: E402

RECALL_GATE = 0.90

DATA = Path(__file__).resolve().parents[1] / "data"


def main() -> int:
    catalog = load_catalog(str(DATA / "mega_tools_catalog.json"))
    engine = ToolRouter(catalog)
    suite = json.load(open(DATA / "mega_test_cases.json"))
    cases = suite["cases"]

    full = harness_tokens(catalog.tools)
    total_req = hit_req = 0
    exact = 0
    extras_total = 0
    routed_tokens = []
    fails = []

    print(f"\nMEGA catalog: {catalog.count()} tools | full injection ~= {full} tokens\n")
    print(f"{'CASE':<7}{'REC':<6}{'EX':<4}{'SELECTED'}")
    print("-" * 78)

    for case in cases:
        ids = [t.tool_id for t in engine.route(case["query"]).selected_tools]
        req = case.get("must_include", [])
        exc = case.get("must_exclude", [])
        # any_of: list of interchangeable groups; each must contribute >=1 tool
        # (for genuinely ambiguous intents like "send an email" with no provider)
        any_of = case.get("any_of", [])
        present = [t for t in req if t in ids]
        total_req += len(req) + len(any_of)
        hit_req += len(present) + sum(1 for g in any_of if set(g) & set(ids))
        trap = [t for t in exc if t in ids]
        any_of_ok = all(set(g) & set(ids) for g in any_of)
        is_exact = len(present) == len(req) and any_of_ok and not trap
        exact += is_exact
        extras_total += max(0, len(ids) - len(req) - len(any_of))
        routed_tokens.append(harness_tokens([catalog.get(t) for t in ids if catalog.get(t)]))
        rec = len(present) / len(req) if req else 1.0
        short = [i.split(".")[-1] for i in ids]
        print(f"{case['id']:<7}{rec:<6.2f}{'Y' if is_exact else 'n':<4}{short}")
        if not is_exact:
            miss = [t for t in req if t not in ids]
            miss += [f"any_of{g}" for g in any_of if not set(g) & set(ids)]
            fails.append((case["id"], miss, trap))

    n = len(cases)
    recall = hit_req / total_req if total_req else 1.0
    avg_routed = sum(routed_tokens) / n if n else 0
    print("-" * 78)
    print(f"\nRecall (required tools found) : {recall:.1%}  ({hit_req}/{total_req})")
    print(f"Exact cases (all req, no trap): {exact}/{n}  ({exact / n:.0%})")
    print(f"Avg extra tools / case        : {extras_total / n:.2f}")
    print(f"Token savings                 : {1 - avg_routed / full:.0%}  (avg {avg_routed:.0f} vs {full})")
    if fails:
        print("\nMisses:")
        for cid, miss, trap in fails:
            note = []
            if miss:
                note.append(f"missing {[m.split('.')[-1] for m in miss]}")
            if trap:
                note.append(f"trap {[t.split('.')[-1] for t in trap]}")
            print(f"  {cid}: {'; '.join(note)}")
    print()
    return 0 if recall >= RECALL_GATE else 1


if __name__ == "__main__":
    sys.exit(main())
