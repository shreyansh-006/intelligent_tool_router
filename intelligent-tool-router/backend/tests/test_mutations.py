"""G-7a: catalog mutation resilience (add/remove/replace/upgrade/scale)."""
import copy

from app.catalog.loader import Catalog
from app.catalog.mutation_handler import scaled_catalog
from app.router.core import ToolRouter


def _ids(raw, query, context=None):
    return ToolRouter(Catalog(copy.deepcopy(raw))).route(query, context).to_harness_dict()["selected_tools"]


def test_add_tool_routable(catalog_raw):
    raw = copy.deepcopy(catalog_raw)
    cat = Catalog(raw)
    cat.add_tool({"id": "fin.get_cashflow_statement", "name": "get_cashflow_statement",
                  "cluster": "finance", "description": "Generate a statement of cash flows.",
                  "parameters": [{"name": "period", "type": "string", "required": True}],
                  "returns": {"type": "object", "fields": ["operating"]}})
    raw["tools"] = cat.tools
    assert "fin.get_cashflow_statement" in _ids(raw, "Show me the cash flow statement for Q1.")


def test_remove_tool_graceful(catalog_raw):
    raw = copy.deepcopy(catalog_raw)
    cat = Catalog(raw)
    cat.remove_tool("bi.generate_chart")
    raw["tools"] = cat.tools
    ids = _ids(raw, "Pull revenue and email the chart to finance@corp.com")
    assert "bi.generate_chart" not in ids and len(ids) >= 1


def test_replace_routes_by_capability(catalog_raw):
    raw = copy.deepcopy(catalog_raw)
    cat = Catalog(raw)
    cat.remove_tool("comm.send_slack_message")
    cat.add_tool({"id": "comm.post_slack_message", "name": "post_slack_message",
                  "cluster": "communication",
                  "description": "Post a message to a Slack channel. Replacement tool.",
                  "parameters": [{"name": "channel", "type": "string", "required": True},
                                 {"name": "text", "type": "string", "required": True}],
                  "returns": {"type": "object", "fields": ["ts"]}})
    raw["tools"] = cat.tools
    assert "comm.post_slack_message" in _ids(raw, "Post 'ship it' to the #eng Slack channel.")


def test_upgrade_prefers_current_never_both(catalog_raw):
    ids = _ids(catalog_raw, "Create an invoice for CUST-5 for $900.")
    assert "fin.create_invoice_v2" in ids and "fin.create_invoice" not in ids


def test_scale_stress_accuracy_holds(catalog_raw):
    raw = scaled_catalog(catalog_raw, 104)
    ids = _ids(raw, "Pull last quarter's revenue and email the chart to finance@corp.com")
    assert set(["fin.get_revenue_report", "bi.generate_chart",
                "comm.send_email_with_attachment"]).issubset(set(ids))
