"""Phase 1 — public SDK facade contract."""
from __future__ import annotations

import os

import pytest

from tool_router import Catalog, RouteResult, Router, ToolRouter, load_catalog

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "tools_catalog.json")


@pytest.fixture(scope="module")
def router():
    return ToolRouter.from_catalog_file(DATA)


def test_public_exports_present():
    assert ToolRouter and RouteResult and Router and Catalog and load_catalog


def test_route_returns_stable_result(router):
    res = router.route("pull last quarter revenue and email the chart to finance@corp.com")
    assert isinstance(res, RouteResult)
    assert res.tool_ids, "expected at least one selected tool"
    assert isinstance(res.plan, list)
    assert res.token_savings and res.token_savings["savings_percent"] > 0
    # stable dict view round-trips
    assert res.to_dict()["query"]


def test_from_catalog_dict_and_hot_add():
    raw = load_catalog(DATA).raw
    r = ToolRouter.from_catalog(raw)
    before = r.tool_count
    r.add_tool({
        "id": "misc.ping_probe",
        "name": "ping_probe",
        "description": "Ping a host and report round-trip latency.",
        "cluster": "it_devops",
        "parameters": [{"name": "host", "type": "string", "required": True}],
    })
    assert r.tool_count == before + 1
    removed = r.remove_tool("misc.ping_probe")
    assert removed["id"] == "misc.ping_probe"
    assert r.tool_count == before


def test_facade_matches_harness_adapter(router):
    """The SDK and the graded harness adapter must agree on selection."""
    q = "restart the payments service three times"
    sdk = router.route(q)
    harness = Router(load_catalog(DATA).raw).route(q)
    assert set(sdk.tool_ids) == set(harness["selected_tools"])
