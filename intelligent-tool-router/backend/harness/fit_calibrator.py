#!/usr/bin/env python3
"""Offline confidence calibrator fitter.

Runs the retriever over every benchmark + CREST query, collects the raw fused
scores of the top candidates, and derives percentile-based logistic parameters
so reported confidence spreads realistically. Writes the committed artifact
``app/router/selection/calibrator.json``. Run once (or whenever retrieval
changes); NOT invoked at request time.

    python harness/fit_calibrator.py
"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from app.catalog.loader import load_catalog  # noqa: E402
from app.config import DATA_DIR  # noqa: E402
from app.router.retrieval import HybridRetriever  # noqa: E402

ARTIFACT = os.path.join(BACKEND, "app", "router", "selection", "calibrator.json")


def _queries():
    qs = []
    for path in sorted(glob.glob(str(DATA_DIR / "test_cases" / "*.json"))):
        name = os.path.basename(path)
        if name.startswith("_") or name == "catalog_mutations.json":
            continue
        for c in json.load(open(path)).get("cases", []):
            qs.append(c["query"])
    crest = DATA_DIR / "crest_test_cases.json"
    if crest.exists():
        data = json.load(open(crest))
        for c in (data.get("cases") or data.get("tests") or []):
            if isinstance(c, dict) and c.get("query"):
                qs.append(c["query"])
    return qs


def _percentile(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def main():
    catalog = load_catalog(str(DATA_DIR / "tools_catalog.json"))
    retr = HybridRetriever(catalog)
    top_scores = []
    for q in _queries():
        cands = retr.retrieve(q, top_n=8)
        top_scores.extend(c.score for c in cands[:3])  # top-few scores per query
    top_scores.sort()
    if not top_scores:
        print("no scores collected; keeping defaults")
        return
    p25 = _percentile(top_scores, 0.25)
    p50 = _percentile(top_scores, 0.50)
    p75 = _percentile(top_scores, 0.75)
    scale = max(0.03, (p75 - p25) / 2.0)
    params = {
        "midpoint": round(p50, 4),
        "scale": round(scale, 4),
        "floor": 0.30,
        "ceil": 0.985,
        "margin_boost": 0.05,
        "_fitted_from": {"n_scores": len(top_scores),
                         "p25": round(p25, 4), "p50": round(p50, 4), "p75": round(p75, 4)},
    }
    with open(ARTIFACT, "w") as fh:
        json.dump(params, fh, indent=2, sort_keys=True)
    print(f"wrote {ARTIFACT}")
    print(json.dumps(params, indent=2))


if __name__ == "__main__":
    main()
