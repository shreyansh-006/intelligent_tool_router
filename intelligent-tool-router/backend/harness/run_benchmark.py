#!/usr/bin/env python3
"""run_benchmark.py — scores a tool router against the test suite.

Superset of the official test-kit scorer: identical PASS/FAIL logic, but reads
the catalog + cases from ``backend/data`` and adds ``--threshold`` and
``--categories`` flags used by the project's gate runner.

    python run_benchmark.py                                   # baseline (~24%)
    python run_benchmark.py --router app.router.core:Router   # our router
    python run_benchmark.py --router app.router.core:Router --verbose --threshold 27
    python run_benchmark.py --router app.router.core:Router --categories clarification
"""
import argparse
import glob
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

DATA = os.path.join(BACKEND, "data")
CATALOG = os.path.join(DATA, "tools_catalog.json")
TESTS = os.path.join(DATA, "test_cases")


# ---- scoring (verbatim from the official harness) ------------------------- #
def tokens(obj):
    return max(1, len(json.dumps(obj)) // 4)


def is_subsequence(needed, actual):
    it = iter(actual)
    return all(item in it for item in needed)


def load_cases(categories=None):
    cases = []
    for path in sorted(glob.glob(os.path.join(TESTS, "*.json"))):
        name = os.path.basename(path)
        if name.startswith("_") or name == "catalog_mutations.json":
            continue
        cases.extend(json.load(open(path)).get("cases", []))
    if categories:
        cases = [c for c in cases if c["category"] in categories]
    return cases


def check(case, result):
    exp = case["expected"]
    picked = set(result.get("selected_tools", []))
    plan = list(result.get("plan", []))
    required = [r["tool_id"] for r in exp["tools_required"]]
    reasons = []

    if exp["should_clarify"]:
        if not result.get("clarify"):
            reasons.append("should have asked for clarification but didn't")
        return (len(reasons) == 0), reasons

    for tid in required:
        if tid not in picked:
            reasons.append(f"missing required tool {tid}")

    if "*" in exp["forbidden"]:
        if picked:
            reasons.append("expected NO tools, but some were selected")
    else:
        bad = picked & set(exp["forbidden"])
        if bad:
            reasons.append(f"selected forbidden tool(s): {sorted(bad)}")

    for group in exp["allow_any_of"]:
        chosen = picked & set(group)
        if len(chosen) != 1:
            reasons.append(f"should pick exactly 1 of {group}, picked {sorted(chosen)}")

    if exp["order"] and not is_subsequence(exp["order"], plan):
        reasons.append(f"wrong call order (wanted {exp['order']})")

    for r in exp["tools_required"]:
        n = plan.count(r["tool_id"])
        if not plan and r["tool_id"] in picked:
            n = 1
        if r["min_calls"] > 1 and not (r["min_calls"] <= n <= r["max_calls"]):
            reasons.append(
                f"{r['tool_id']} called {n}x, wanted {r['min_calls']}-{r['max_calls']}x"
            )

    return (len(reasons) == 0), reasons


def load_router(spec):
    if spec is None:
        sys.path.insert(0, HERE)
        from baseline_router import Router

        return Router
    module, cls = spec.split(":")
    return getattr(importlib.import_module(module), cls)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--router", default=None, help="module:ClassName")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--threshold", type=int, default=0, help="min cases to pass (exit code)")
    ap.add_argument("--categories", default=None, help="comma-separated category filter")
    ap.add_argument("--out", default=None,
                    help="write a machine-readable JSON run artifact to this path")
    args = ap.parse_args()

    categories = args.categories.split(",") if args.categories else None
    catalog = json.load(open(CATALOG))
    tool_by_id = {t["id"]: t for t in catalog["tools"]}
    router = load_router(args.router)(catalog)
    cases = load_cases(categories)

    full_cost = tokens(catalog["tools"])
    passed, routed_costs = 0, []
    by_category = {}
    records = []

    print(f"\nCatalog: {catalog['tool_count']} tools  |  "
          f"full-catalog injection ~= {full_cost} tokens\n")
    header = f"{'CASE':<10}{'CATEGORY':<22}{'RESULT':<8}{'TOKENS'}"
    print(header + "\n" + "-" * len(header))

    for case in cases:
        result = router.route(case["query"], context=case.get("context"))
        ok, reasons = check(case, result)
        cost = tokens([tool_by_id[t] for t in result.get("selected_tools", [])
                       if t in tool_by_id])
        routed_costs.append(cost)
        passed += ok
        cat = case["category"]
        by_category.setdefault(cat, [0, 0])
        by_category[cat][0] += ok
        by_category[cat][1] += 1
        records.append({
            "id": case["id"],
            "category": cat,
            "passed": bool(ok),
            "selected_tools": result.get("selected_tools", []),
            "plan": result.get("plan", []),
            "clarify": bool(result.get("clarify")),
            "reasons": reasons,
            "routed_tokens": cost,
        })
        print(f"{case['id']:<10}{cat:<22}{'PASS' if ok else 'FAIL':<8}{cost}")
        if args.verbose and not ok:
            for r in reasons:
                print(f"           - {r}")

    n = len(cases)
    avg = sum(routed_costs) / n if n else 0
    print("-" * len(header))
    print("\nBy category:")
    for cat, (p, t) in sorted(by_category.items()):
        print(f"  {cat:<24}{p}/{t}")

    savings = (1 - avg / full_cost) if full_cost else 0
    print("\nSummary:")
    print(f"  Cases passed        : {passed}/{n}  ({(passed / n if n else 0):.0%})")
    print(f"  Avg tokens (routed) : {avg:.0f}")
    print(f"  Tokens (full dump)  : {full_cost}")
    print(f"  Token savings       : {savings:.0%}\n")

    if args.out:
        artifact = {
            "catalog_tools": catalog.get("tool_count", len(catalog["tools"])),
            "cases": n,
            "passed": passed,
            "accuracy": round(passed / n, 4) if n else 0.0,
            "avg_routed_tokens": round(avg, 1),
            "full_catalog_tokens": full_cost,
            "token_savings": round(savings, 4),
            "by_category": {k: {"passed": v[0], "total": v[1]}
                            for k, v in sorted(by_category.items())},
            "cases_detail": records,
        }
        with open(args.out, "w") as fh:
            json.dump(artifact, fh, indent=2, sort_keys=True)
        print(f"\nWrote run artifact → {args.out}")

    if args.threshold and passed < args.threshold:
        print(f"THRESHOLD FAIL: {passed} < {args.threshold}")
        sys.exit(1)


if __name__ == "__main__":
    main()
