"""F2 — multi-intent gap-filler: free-form chains gain missed sub-intents, while
noun conjunctions, destructive, and out-of-scope prompts stay protected."""
from __future__ import annotations

import os

import pytest

from tool_router import ToolRouter

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "tools_catalog.json")
ENTITY = {"identity", "hr", "crm"}


@pytest.fixture(scope="module")
def r():
    return ToolRouter.from_catalog_file(DATA)


def _clusters(res):
    return [t["cluster"] for t in res.selected_tools]


def test_two_part_chain_gains_delivery_tool(r):
    """A data lookup + a delivery verb should yield BOTH, not just one."""
    res = r.route("get the revenue report and email it to finance@corp.com")
    assert "fin.get_revenue_report" in res.tool_ids
    assert "communication" in _clusters(res)          # gap-filler added the email tool


def test_pipeline_then_slack(r):
    res = r.route("pull the sales pipeline and post a summary to the team slack channel")
    assert "crm.get_sales_pipeline" in res.tool_ids
    assert any("slack" in t for t in res.tool_ids)


def test_ticket_then_notify(r):
    res = r.route("create a support ticket and notify the on-call via slack")
    ids = res.tool_ids
    assert any("ticket" in t or "incident" in t for t in ids)
    assert any("slack" in t for t in ids)


def test_three_part_chain_intact(r):
    res = r.route("pull revenue, generate a chart, and email it to finance@corp.com")
    assert "fin.get_revenue_report" in res.tool_ids
    assert "bi.generate_chart" in res.tool_ids
    assert "communication" in _clusters(res)


def test_noun_conjunction_not_over_split(r):
    """'address and SSN' is ONE record, not two lookups — the key precision guard."""
    res = r.route("get the mailing address and SSN on file for employee E-77")
    entity_hits = [c for c in _clusters(res) if c in ENTITY]
    assert len(entity_hits) == 1                      # exactly one entity-record tool
    assert "hr.get_employee_record" in res.tool_ids


def test_gapfiller_never_adds_cross_cluster_trap(r):
    """email_report / send_campaign are cross-cluster traps; never auto-added."""
    res = r.route("create a finance report and send them the report and schedule a meeting")
    assert "data.email_report" not in res.tool_ids
    assert "marketing.send_campaign" not in res.tool_ids


def test_destructive_vague_still_clarifies(r):
    assert r.route("delete everything and email finance@corp.com").clarify is True


def test_out_of_scope_unaffected(r):
    assert r.route("what's the weather and the capital of France").out_of_scope is True


def test_gapfiller_never_adds_destructive_tool(r):
    """No destructive-side-effect tool should ever be added by the gap-filler."""
    res = r.route("get the revenue report and wipe the database and email finance@corp.com")
    for t in res.selected_tools:
        if "gap-fill" in t.get("selection_reason", ""):
            assert t["side_effects"] != "destructive"


# ---- Fix #2: clarify instead of silently dropping an unresolved intent ------ #
def test_ambiguous_multi_intent_clarifies(r):
    """A 4-intent prompt with two vague sub-intents should ASK, not drop them."""
    res = r.route("Create a Finance report and generate the charts and schedule the "
                  "meeting with company executives and send them the report")
    assert res.clarify is True
    assert res.clarify_question
    # names the unresolved pieces and offers a hint
    assert "report" in res.clarify_question.lower()


def test_resolvable_chains_do_not_clarify(r):
    """Well-formed chains must route fully, never falsely clarify."""
    for q in [
        "get the revenue report and email it to finance@corp.com",
        "pull revenue, generate a chart, and email it to finance@corp.com",
        "Send the on-call handoff note to Dana, Omar, and Lin — separate individual emails.",
    ]:
        assert r.route(q).clarify is False, q


# ---- Fix #1: LLM resolves the gaps when enabled ----------------------------- #
def test_llm_resolves_gaps_when_enabled(monkeypatch):
    from app.catalog.loader import load_catalog
    from app.router.core import ToolRouter as Engine

    eng = Engine(load_catalog(DATA))
    eng.settings.enable_llm = True
    # mock provider: resolve the two vague sub-intents to concrete tools
    monkeypatch.setattr(eng.llm, "try_json", lambda _p: {
        "selected_tool_ids": ["fin.get_revenue_report", "comm.send_email_with_attachment"]})
    res = eng.route("Create a Finance report and generate the charts and schedule the "
                    "meeting with company executives and send them the report")
    ids = [t.tool_id for t in res.selected_tools]
    assert res.clarify is False                       # LLM resolved → no clarification
    assert "fin.get_revenue_report" in ids            # the report gap is filled
    assert "comm.send_email_with_attachment" in ids   # the delivery gap is filled
