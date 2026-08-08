"""Phase 8 — generalized metrics + evaluator artifact."""
from __future__ import annotations

import json
import os
import subprocess
import sys

HERE = os.path.dirname(__file__)
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(BACKEND, "harness"))

import metrics as M  # noqa: E402


def test_prf_micro_average():
    gold = [["a", "b"], ["c"]]
    pred = [["a"], ["c", "d"]]
    r = M.prf(gold, pred)
    # tp=2 (a,c), fp=1 (d), fn=1 (b)
    assert r["precision"] == round(2 / 3, 4)
    assert r["recall"] == round(2 / 3, 4)


def test_mrr_first_gold_rank():
    assert M.mrr([["x", "a", "b"]], [["a"]]) == 0.5   # gold at rank 2
    assert M.mrr([["a", "x"]], [["a"]]) == 1.0         # gold at rank 1


def test_order_and_count_accuracy():
    assert M.order_accuracy([["a", "b"]], [["a", "z", "b"]]) == 1.0
    assert M.order_accuracy([["a", "b"]], [["b", "a"]]) == 0.0
    assert M.count_accuracy([{"svc": (3, 3)}], [["svc", "svc", "svc"]]) == 1.0
    assert M.count_accuracy([{"svc": (3, 3)}], [["svc"]]) == 0.0


def test_percentiles_monotonic():
    p = M.percentiles([1, 2, 3, 4, 5, 100])
    assert p["p50"] <= p["p95"] <= p["p99"] <= p["max"]


def test_evaluator_runs_and_writes_artifact(tmp_path):
    out = tmp_path / "run.json"
    proc = subprocess.run(
        [sys.executable, "harness/evaluate.py",
         "--catalog", "data/tools_catalog.json",
         "--queries", "data/test_cases",
         "--router", "app.router.core:Router",
         "--out", str(out)],
        cwd=BACKEND, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    report = json.load(open(out))
    assert report["case_accuracy"] == 1.0   # 29/29
    assert report["order_accuracy"] == 1.0
    assert report["tool_prf"]["f1"] > 0
    assert "latency_ms" in report and "token_savings_pct" in report
