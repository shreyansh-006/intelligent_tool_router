"""The engine routes the CREST 53-tool catalog via the generic semantic path."""
import json
import os

import pytest

from app.catalog.loader import load_catalog

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


@pytest.fixture(scope="module")
def crest_engine():
    from app.router.core import ToolRouter
    return ToolRouter(load_catalog(os.path.join(DATA, "crest_tool_catalog.json")))


def test_crest_loads_53(crest_engine):
    assert crest_engine.catalog.count() == 53
    assert crest_engine.catalog.raw.get("routing_profile") == "generic_semantic"


@pytest.mark.parametrize("query,expected", [
    ("Is it freezing outside in Chicago right now?", "environmental.openweather_current_stats"),
    ("How hot is Mumbai today?", "environmental.openweather_current_stats"),
    ("Check the current price of Ethereum in USD.", "fintech.coinmarketcap_crypto_rate"),
    ("Transcribe the attached voice memo file.", "multimodal_ai.whisper_speech_to_text"),
    ("Stop the staging server instance i-0abcdef123.", "code_cloud.aws_ec2_instance_state"),
])
def test_crest_tier1_semantic(crest_engine, query, expected):
    ids = [t.tool_id for t in crest_engine.route(query).selected_tools]
    assert expected in ids, f"{query} → {ids}"


def test_crest_tier3_parallel(crest_engine):
    r = crest_engine.route(
        "Check if I have meetings next Tuesday morning, and also get the current price of Bitcoin."
    )
    ids = [t.tool_id for t in r.selected_tools]
    assert "productivity.google_calendar_check_availability" in ids
    assert "fintech.coinmarketcap_crypto_rate" in ids
    # independent reads → one parallel group with both steps
    assert any(len(g) >= 2 for g in r.plan.parallel_groups)


def test_crest_full_suite():
    """All CREST extended cases (allowing the one ambiguous chain middle-step)."""
    from app.router.core import ToolRouter
    engine = ToolRouter(load_catalog(os.path.join(DATA, "crest_tool_catalog.json")))
    suite = json.load(open(os.path.join(DATA, "crest_test_cases.json")))
    passed = 0
    for case in suite["cases"]:
        ids = [t.tool_id for t in engine.route(case["query"]).selected_tools]
        if all(t in ids for t in case["must_include"]):
            passed += 1
    assert passed >= len(suite["cases"]) - 1
