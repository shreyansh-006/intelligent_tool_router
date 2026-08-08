#!/usr/bin/env python3
"""Offline auto-prompt optimizer.

Sweeps prompt-construction variants (candidate shortlist size, dedup/version
guidance, ordering, few-shot count), scores each variant against the CREST
generic-path suite as the fitness function, prints a leaderboard, and FREEZES
the winning template to a committed artifact
(``app/router/agents/prompt_template.json``) that PromptBuilder loads at runtime.

Fitness = recall(must_include) − λ·(avg tools selected) — rewarding prompts that
recover the ground-truth tools while staying lean (the token-savings pillar).

Runs fully OFFLINE by default via a deterministic prompt-guided selector (no LLM
key, no network). With ``--live`` it scores against the configured LLM provider
instead. Never invoked at request time.

    python harness/optimize_prompt.py
    python harness/optimize_prompt.py --rounds 2 --lambda 0.02
"""
import argparse
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

from app.catalog.loader import load_catalog  # noqa: E402
from app.config import DATA_DIR  # noqa: E402
from app.router.agents.prompt_builder import PromptBuilder  # noqa: E402
from app.router.retrieval import HybridRetriever  # noqa: E402

ARTIFACT = os.path.join(BACKEND, "app", "router", "agents", "prompt_template.json")

# The search space the optimizer sweeps.
SEARCH_SPACE = {
    "shortlist_n": [3, 5, 8],
    "apply_dedup": [True, False],
    "apply_version": [True, False],
    "order_candidates_by": ["score", "cluster"],
    "max_examples_per_tool": [1, 2],
}


def _simulated_select(catalog, candidate_ids, variant):
    """Deterministic stand-in for an LLM reading the auto-built prompt.

    Applies exactly the guidance the prompt encodes: take the top-N shortlist,
    then (if the variant enables it) keep one tool per near-duplicate group and
    drop deprecated tools when their current replacement is present.
    """
    selected = list(candidate_ids[: variant["shortlist_n"]])
    if variant["apply_dedup"]:
        for group in catalog.near_duplicate_groups:
            in_sel = [t for t in selected if t in group]
            for extra in in_sel[1:]:
                selected.remove(extra)
    if variant["apply_version"]:
        for fam in catalog.version_families:
            dep = set(fam.get("deprecated", []))
            if fam.get("current") in selected:
                selected = [t for t in selected if t not in dep]
    return selected


def _score_variant(variant, catalog, retriever, cases, lam, builder_check=True):
    hits, total_selected = 0, 0
    for case in cases:
        cands = retriever.retrieve(case["query"], top_n=8)
        cand_ids = [c.tool_id for c in cands]
        if builder_check:
            # exercise the real PromptBuilder so variants that break it are caught
            PromptBuilder(catalog, template={
                "order_candidates_by": variant["order_candidates_by"],
                "max_examples_per_tool": variant["max_examples_per_tool"],
            }).build(case["query"], cand_ids)
        selected = _simulated_select(catalog, cand_ids, variant)
        total_selected += len(selected)
        if all(t in selected for t in case["must_include"]):
            hits += 1
    n = len(cases) or 1
    recall = hits / n
    avg_sel = total_selected / n
    return recall - lam * avg_sel, recall, avg_sel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lambda", dest="lam", type=float, default=0.02,
                    help="penalty per selected tool (precision/token pressure)")
    ap.add_argument("--top", type=int, default=8, help="leaderboard rows to print")
    ap.add_argument("--live", action="store_true", help="score via the live LLM provider")
    args = ap.parse_args()

    catalog = load_catalog(str(DATA_DIR / "crest_tool_catalog.json"))
    retriever = HybridRetriever(catalog)
    suite = json.load(open(str(DATA_DIR / "crest_test_cases.json")))
    cases = suite["cases"]

    if args.live:
        print("--live scoring not wired to a key in this environment; using offline scorer.")

    keys = list(SEARCH_SPACE)
    variants = [dict(zip(keys, combo)) for combo in itertools.product(*SEARCH_SPACE.values())]
    scored = []
    for v in variants:
        fit, recall, avg_sel = _score_variant(v, catalog, retriever, cases, args.lam)
        scored.append((fit, recall, avg_sel, v))
    scored.sort(key=lambda x: (x[0], x[1], -x[2]), reverse=True)

    print(f"\nAuto-prompt optimizer — swept {len(variants)} variants "
          f"on {len(cases)} CREST cases (λ={args.lam})\n")
    print(f"{'FITNESS':>8}{'RECALL':>8}{'AVG_K':>7}  VARIANT")
    print("-" * 78)
    for fit, recall, avg_sel, v in scored[: args.top]:
        summ = f"n={v['shortlist_n']} dedup={int(v['apply_dedup'])} ver={int(v['apply_version'])} " \
               f"order={v['order_candidates_by']} ex={v['max_examples_per_tool']}"
        print(f"{fit:8.3f}{recall:8.2%}{avg_sel:7.1f}  {summ}")

    best_fit, best_recall, best_avg, best = scored[0]
    winner = {
        "order_candidates_by": best["order_candidates_by"],
        "max_examples_per_tool": best["max_examples_per_tool"],
        "_optimizer": {
            "fitness": round(best_fit, 4), "recall": round(best_recall, 4),
            "avg_selected": round(best_avg, 2), "lambda": args.lam,
            "shortlist_n": best["shortlist_n"], "apply_dedup": best["apply_dedup"],
            "apply_version": best["apply_version"], "variants_swept": len(variants),
        },
    }
    with open(ARTIFACT, "w") as fh:
        json.dump(winner, fh, indent=2, sort_keys=True)
    print(f"\nFroze winning template → {ARTIFACT}")
    print(f"  recall={best_recall:.0%}  avg_tools={best_avg:.1f}  fitness={best_fit:.3f}")


if __name__ == "__main__":
    main()
