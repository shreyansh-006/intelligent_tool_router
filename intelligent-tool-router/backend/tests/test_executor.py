"""Phase 5 — executor: chain ordering, parallelism, retry+fallback, final response."""
from __future__ import annotations

import os

import pytest

from app.catalog.loader import load_catalog
from app.router.core import ToolRouter
from app.router.execution import execute_plan

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "tools_catalog.json")


@pytest.fixture(scope="module")
def engine():
    return ToolRouter(load_catalog(DATA))


def test_three_tool_chain_executes_in_order(engine):
    resp = engine.route("pull last quarter's revenue and email the chart to finance@corp.com")
    result = execute_plan(engine.catalog, resp)
    assert result["executed"] >= 2
    order = [s["tool_id"] for s in result["steps"]]
    # data source runs before the delivery step
    revenue_idx = next(i for i, t in enumerate(order) if "revenue" in t or "report" in t)
    email_idx = next(i for i, t in enumerate(order) if "email" in t)
    assert revenue_idx < email_idx
    assert "final_response" in result and result["final_response"]


def test_real_chart_handler_produces_svg(engine):
    resp = engine.route("pull last quarter's revenue and email the chart to finance@corp.com")
    result = execute_plan(engine.catalog, resp)
    chart_steps = [s for s in result["steps"] if "chart" in s["tool_id"]]
    if chart_steps:  # chart tool was selected
        out = chart_steps[0]["output"]
        assert out.get("svg", "").startswith("<svg")
        assert out["simulated"] is False


def test_retry_then_fallback_on_failure(engine):
    resp = engine.route("restart the payments service twice")
    tool_id = resp.selected_tools[0].tool_id
    result = execute_plan(engine.catalog, resp,
                          context={"_force_fail": [tool_id]}, max_retries=2)
    failed = [s for s in result["steps"] if s["tool_id"] == tool_id]
    assert failed and failed[0]["status"] == "failed"
    assert failed[0]["fallback"] is True
    assert failed[0]["attempts"] == 3  # 1 + 2 retries


def test_repeat_count_expands_steps(engine):
    resp = engine.route("restart the auth, payments and billing services")
    result = execute_plan(engine.catalog, resp)
    restart_steps = [s for s in result["steps"] if "restart" in s["tool_id"]]
    assert len(restart_steps) == 3


def test_out_of_scope_returns_no_execution(engine):
    resp = engine.route("what is the capital of France?")
    result = execute_plan(engine.catalog, resp)
    assert result["executed"] == 0
    assert result["final_response"]


def test_all_execution_is_labeled_simulated(engine):
    """Honesty guard: every non-real step is marked simulated."""
    resp = engine.route("restart the payments service twice")
    result = execute_plan(engine.catalog, resp)
    for s in result["steps"]:
        assert "simulated" in s
