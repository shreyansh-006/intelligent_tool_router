#!/usr/bin/env python3
"""Generalized evaluator — score ANY catalog + queries with one command.

    python harness/evaluate.py --catalog data/tools_catalog.json \
        --queries data/test_cases --router app.router.core:Router
    python harness/evaluate.py --catalog data/crest_tool_catalog.json \
        --queries data/crest_test_cases.json --out runs/crest.json --fail-under 0.9

Accepts the official input format (a tool-catalog JSON + a queries JSON with
ground-truth tools) and up-converts the project's two in-repo suites (the
`expected`-block benchmark format and the CREST `must_include` format) into one
canonical schema, then reports PASS/FAIL plus rich metrics: per-tool
precision/recall/F1, MRR, order & count accuracy, latency p50/p95/p99, and the
token-savings distribution. Writes a machine-readable run artifact and can gate
CI with --fail-under.
"""
import argparse
import glob
import importlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import metrics as M  # noqa: E402  (harness-local)

from app.utils.token_counter import harness_tokens  # noqa: E402


# --------------------------------------------------------------------------- #
# Canonical schema + format adapters
# --------------------------------------------------------------------------- #
def _canonical(case):
    """Up-convert a benchmark- or CREST-format case to the canonical record."""
    if "expected" in case:  # benchmark format
        exp = case["expected"]
        return {
            "id": case["id"], "query": case["query"], "context": case.get("context"),
            "category": case.get("category", "uncategorized"),
            "required": [r["tool_id"] for r in exp["tools_required"]],
            "forbidden": exp.get("forbidden", []),
            "allow_any_of": exp.get("allow_any_of", []),
            "order": exp.get("order"),
            "counts": {r["tool_id"]: (r["min_calls"], r["max_calls"]) for r in exp["tools_required"]},
            "should_clarify": exp.get("should_clarify", False),
            "parallel": False,
        }
    # CREST format
    return {
        "id": case["id"], "query": case["query"], "context": case.get("context"),
        "category": f"tier{case.get('tier', 0)}",
        "required": case.get("must_include", []),
        "forbidden": [], "allow_any_of": [], "order": None, "counts": {},
        "should_clarify": False, "parallel": bool(case.get("parallel")),
    }


def load_queries(path):
    cases = []
    if os.path.isdir(path):
        for f in sorted(glob.glob(os.path.join(path, "*.json"))):
            name = os.path.basename(f)
            if name.startswith("_") or name == "catalog_mutations.json":
                continue
            cases.extend(json.load(open(f)).get("cases", []))
    else:
        data = json.load(open(path))
        cases = data.get("cases", data if isinstance(data, list) else [])
    return [_canonical(c) for c in cases]


def load_router(spec, catalog):
    module, cls = spec.split(":")
    return getattr(importlib.import_module(module), cls)(catalog)


# --------------------------------------------------------------------------- #
# Oracle
# --------------------------------------------------------------------------- #
def check(case, result, plan):
    picked = set(result.get("selected_tools", []))
    reasons = []
    if case["should_clarify"]:
        if not result.get("clarify"):
            reasons.append("should have clarified")
        return (not reasons), reasons
    for tid in case["required"]:
        if tid not in picked:
            reasons.append(f"missing {tid}")
    if "*" in case["forbidden"]:
        if picked:
            reasons.append("expected NO tools")
    else:
        bad = picked & set(case["forbidden"])
        if bad:
            reasons.append(f"forbidden {sorted(bad)}")
    for group in case["allow_any_of"]:
        if len(picked & set(group)) != 1:
            reasons.append(f"pick exactly 1 of {group}")
    if case["order"] and not M._is_subsequence(case["order"], plan):
        reasons.append(f"wrong order (wanted {case['order']})")
    for tool, (lo, hi) in case["counts"].items():
        if lo > 1:
            n = plan.count(tool) or (1 if (not plan and tool in picked) else 0)
            if not (lo <= n <= hi):
                reasons.append(f"{tool} x{n}, wanted {lo}-{hi}")
    if case["parallel"]:
        groups = result.get("parallel_groups") or []
        if not any(len(g) >= 2 for g in groups):
            reasons.append("expected a parallel group")
    return (not reasons), reasons


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--queries", required=True)
    ap.add_argument("--router", default="app.router.core:Router")
    ap.add_argument("--out", default=None)
    ap.add_argument("--repeat", type=int, default=1, help="repeat routing for latency stats")
    ap.add_argument("--fail-under", type=float, default=0.0, help="min case accuracy for exit 0")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    catalog = json.load(open(args.catalog))
    tool_by_id = {t["id"]: t for t in catalog["tools"]}
    router = load_router(args.router, catalog)
    cases = load_queries(args.queries)
    full_cost = harness_tokens(catalog["tools"])

    gold, pred, ranked, plans, orders, counts = [], [], [], [], [], []
    latencies, savings, per_cat, passed, records = [], [], {}, 0, []

    for case in cases:
        t0 = time.time()
        result = router.route(case["query"], context=case.get("context"))
        for _ in range(max(0, args.repeat - 1)):
            router.route(case["query"], context=case.get("context"))
        latencies.append((time.time() - t0) * 1000.0)

        plan = list(result.get("plan", []))
        selected = result.get("selected_tools", [])
        ok, reasons = check(case, result, plan)
        passed += ok
        cat = case["category"]
        per_cat.setdefault(cat, [0, 0])
        per_cat[cat][0] += ok
        per_cat[cat][1] += 1

        gold.append(case["required"])
        pred.append(selected)
        ranked.append([c["tool_id"] for c in result.get("ranked_candidates", [])] or selected)
        plans.append(plan)
        orders.append(case["order"])
        counts.append(case["counts"])
        cost = harness_tokens([tool_by_id[t] for t in selected if t in tool_by_id])
        savings.append((1 - cost / full_cost) * 100 if full_cost else 0.0)
        records.append({"id": case["id"], "category": cat, "passed": bool(ok),
                        "selected": selected, "reasons": reasons})
        if args.verbose and not ok:
            print(f"  FAIL {case['id']}: {reasons}")

    n = len(cases) or 1
    report = {
        "catalog_tools": len(catalog["tools"]),
        "cases": len(cases),
        "case_accuracy": round(passed / n, 4),
        "passed": passed,
        "tool_prf": M.prf(gold, pred),
        "mrr": M.mrr(ranked, gold),
        "order_accuracy": M.order_accuracy(orders, plans),
        "count_accuracy": M.count_accuracy(counts, plans),
        "latency_ms": M.percentiles(latencies),
        "token_savings_pct": M.savings_distribution(savings),
        "full_catalog_tokens": full_cost,
        "by_category": {k: {"passed": v[0], "total": v[1]} for k, v in sorted(per_cat.items())},
        "cases_detail": records,
    }

    print(f"\nEvaluated {len(cases)} cases over {report['catalog_tools']} tools")
    print(f"  case accuracy : {report['case_accuracy']:.1%}  ({passed}/{len(cases)})")
    print(f"  tool P/R/F1   : {report['tool_prf']}")
    print(f"  MRR           : {report['mrr']}")
    print(f"  order / count : {report['order_accuracy']:.0%} / {report['count_accuracy']:.0%}")
    print(f"  latency ms    : {report['latency_ms']}")
    print(f"  token savings : {report['token_savings_pct']}")
    print("  by category   :")
    for cat, v in report["by_category"].items():
        print(f"    {cat:<22}{v['passed']}/{v['total']}")

    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        json.dump(report, open(args.out, "w"), indent=2, sort_keys=True)
        print(f"\nWrote run artifact → {args.out}")

    if args.fail_under and report["case_accuracy"] < args.fail_under:
        print(f"\nFAIL-UNDER: {report['case_accuracy']:.3f} < {args.fail_under}")
        sys.exit(1)


if __name__ == "__main__":
    main()
