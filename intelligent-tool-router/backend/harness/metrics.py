"""Rich routing metrics — the measurable sub-signals behind PASS/FAIL.

Pure stdlib. Every function takes plain lists/dicts so the harness stays
dependency-free and the same code scores any catalog.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence


def _is_subsequence(needed: Sequence[str], actual: Sequence[str]) -> bool:
    it = iter(actual)
    return all(item in it for item in needed)


def prf(gold: List[List[str]], pred: List[List[str]]) -> Dict[str, float]:
    """Micro-averaged precision / recall / F1 over per-case tool sets."""
    tp = fp = fn = 0
    for g, p in zip(gold, pred):
        gs, ps = set(g), set(p)
        tp += len(gs & ps)
        fp += len(ps - gs)
        fn += len(gs - ps)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4)}


def mrr(ranked: List[List[str]], gold: List[List[str]]) -> float:
    """Mean reciprocal rank of the first gold tool within each ranked list."""
    total = 0.0
    n = 0
    for ranks, g in zip(ranked, gold):
        gs = set(g)
        if not gs:
            continue
        n += 1
        rr = 0.0
        for i, tid in enumerate(ranks, start=1):
            if tid in gs:
                rr = 1.0 / i
                break
        total += rr
    return round(total / n, 4) if n else 0.0


def order_accuracy(expected_orders: List[Optional[List[str]]], plans: List[List[str]]) -> float:
    """Fraction of cases whose required order appears as a subsequence of the plan."""
    checked = hits = 0
    for exp, plan in zip(expected_orders, plans):
        if not exp:
            continue
        checked += 1
        hits += _is_subsequence(exp, plan)
    return round(hits / checked, 4) if checked else 1.0


def count_accuracy(expected_counts: List[Dict[str, Sequence[int]]],
                   plans: List[List[str]]) -> float:
    """Fraction of (tool, band) count constraints satisfied by the plan."""
    checked = hits = 0
    for counts, plan in zip(expected_counts, plans):
        for tool, band in (counts or {}).items():
            lo, hi = band
            if lo <= 1:
                continue  # only score explicit repeat demands
            checked += 1
            n = plan.count(tool)
            hits += (lo <= n <= hi)
    return round(hits / checked, 4) if checked else 1.0


def percentiles(values: List[float]) -> Dict[str, float]:
    if not values:
        return {"p50": 0.0, "p95": 0.0, "p99": 0.0, "mean": 0.0, "max": 0.0}
    s = sorted(values)

    def pct(q: float) -> float:
        idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
        return round(s[idx], 3)

    return {"p50": pct(0.50), "p95": pct(0.95), "p99": pct(0.99),
            "mean": round(sum(s) / len(s), 3), "max": round(s[-1], 3)}


def savings_distribution(savings_pct: List[float]) -> Dict[str, float]:
    if not savings_pct:
        return {"min": 0.0, "median": 0.0, "mean": 0.0}
    s = sorted(savings_pct)
    return {
        "min": round(s[0], 2),
        "median": round(s[len(s) // 2], 2),
        "mean": round(sum(s) / len(s), 2),
    }
