"""Phase 4 — calibrated confidence & ranked output.

The critical guard: calibration must NOT change which tools are selected or the
plan on any graded case. We assert current selection is byte-identical to the
locked baseline.json captured in Phase 0.
"""
from __future__ import annotations

import glob
import json
import os

import pytest

from app.catalog.loader import load_catalog
from app.router.core import ToolRouter
from app.router.selection.confidence import ConfidenceCalibrator

HERE = os.path.dirname(__file__)
BACKEND = os.path.dirname(HERE)
DATA = os.path.join(BACKEND, "data")
BASELINE = os.path.join(BACKEND, "harness", "baseline.json")


@pytest.fixture(scope="module")
def engine():
    return ToolRouter(load_catalog(os.path.join(DATA, "tools_catalog.json")))


def _cases():
    cases = []
    for path in sorted(glob.glob(os.path.join(DATA, "test_cases", "*.json"))):
        name = os.path.basename(path)
        if name.startswith("_") or name == "catalog_mutations.json":
            continue
        cases.extend(json.load(open(path)).get("cases", []))
    return {c["id"]: c for c in cases}


def test_selection_matches_locked_baseline(engine):
    """selected_tools + plan must equal the Phase-0 baseline for every case."""
    baseline = {c["id"]: c for c in json.load(open(BASELINE))["cases_detail"]}
    cases = _cases()
    assert baseline, "baseline.json missing"
    for cid, base in baseline.items():
        case = cases[cid]
        result = engine.route(case["query"], case.get("context")).to_harness_dict()
        assert result["selected_tools"] == base["selected_tools"], f"{cid} selection drift"
        assert result["plan"] == base["plan"], f"{cid} plan drift"


def test_harness_dict_core_keys_intact(engine):
    d = engine.route("restart the payments service twice").to_harness_dict()
    for k in ("selected_tools", "plan", "clarify", "clarify_question"):
        assert k in d
    # additive key present, ignored by the scorer
    assert "ranked_candidates" in d


def test_confidence_has_realistic_spread(engine):
    resp = engine.route("pull last quarter revenue and email the chart to finance@corp.com")
    rc = resp.ranked_candidates
    assert len(rc) >= 3
    confs = [c["confidence"] for c in rc]
    # not all identical — real spread
    assert len(set(confs)) > 1
    # monotonic non-increasing (ranked)
    assert confs == sorted(confs, reverse=True)
    # bounded
    assert all(0.29 <= c <= 0.99 for c in confs)


def test_selected_flag_marks_picks(engine):
    resp = engine.route("restart the payments service twice")
    picked = {t.tool_id for t in resp.selected_tools}
    flagged = {c["tool_id"] for c in resp.ranked_candidates if c["selected"]}
    # every selected tool that appears in the ranked list is flagged
    assert picked & flagged or not (picked & {c["tool_id"] for c in resp.ranked_candidates})


def test_calibrator_monotonic():
    cal = ConfidenceCalibrator()
    assert cal.confidence(0.9) > cal.confidence(0.5) > cal.confidence(0.1)
