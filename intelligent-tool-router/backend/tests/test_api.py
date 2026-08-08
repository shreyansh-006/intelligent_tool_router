"""G-API: middleware gateway endpoint contracts through FastAPI TestClient."""
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_route_single_tool():
    r = client.post("/api/v1/route", json={"query": "What was our total revenue last quarter?"})
    assert r.status_code == 200
    ids = [t["tool_id"] for t in r.json()["selected_tools"]]
    assert ids == ["fin.get_revenue_report"]


def test_route_multi_tool_order():
    r = client.post("/api/v1/route",
                    json={"query": "Pull revenue and email the chart to finance@corp.com"})
    plan = r.json()["plan"]["call_plan"]
    assert plan.index("fin.get_revenue_report") < plan.index("comm.send_email_with_attachment")


def test_route_empty_query_422():
    r = client.post("/api/v1/route", json={"query": ""})
    assert r.status_code == 422


def test_catalog_list():
    r = client.get("/api/v1/catalog")
    assert r.status_code == 200
    assert r.json()["tool_count"] >= 64


def test_catalog_hot_swap():
    """Switch to the CREST catalog live, route a CREST query, then reset."""
    avail = client.get("/api/v1/catalog/available").json()
    assert "crest" in avail["available"]
    try:
        loaded = client.post("/api/v1/catalog/load", json={"name": "crest"}).json()
        assert loaded["tool_count"] == 53
        data = client.post("/api/v1/route",
                           json={"query": "How hot is Mumbai today?"}).json()
        ids = [t["tool_id"] for t in data["selected_tools"]]
        assert "environmental.openweather_current_stats" in ids
    finally:
        client.post("/api/v1/catalog/load", json={"name": "enterprise"})


def test_validate_rejects_vague():
    r = client.post("/api/v1/validate", json={"tool_schema": {
        "id": "misc.do_stuff", "name": "do_stuff", "cluster": "misc",
        "description": "Does stuff.", "parameters": [], "returns": {}}})
    body = r.json()
    assert body["valid"] is False and body["reason"] == "DESCRIPTION_TOO_VAGUE"


def test_benchmark_endpoint():
    r = client.post("/api/v1/benchmark", json={})
    body = r.json()
    assert body["passed"] >= 27
    assert body["token_savings"] > 0.9


def test_benchmark_is_catalog_independent():
    """The 29-case suite must score against its enterprise catalog even when the
    UI has the CREST catalog loaded."""
    try:
        client.post("/api/v1/catalog/load", json={"name": "crest"})
        body = client.post("/api/v1/benchmark", json={}).json()
        assert body["passed"] == 29
        assert body["full_catalog_tokens"] == 9876  # enterprise catalog size
    finally:
        client.post("/api/v1/catalog/load", json={"name": "enterprise"})


@pytest.mark.parametrize("query,expect", [
    ("Get profile for user U-1002", {"exact": 1}),
    ("Send it to the team", {"clarify": True}),
    ("What is the capital of France?", {"oos": True}),
    ("Create legacy v1 invoice for CUST-3 at $500", {"include": "fin.create_invoice"}),
])
def test_e2e_scenarios(query, expect):
    data = client.post("/api/v1/route", json={"query": query}).json()
    if expect.get("clarify"):
        assert data["clarify"] is True
    if expect.get("oos"):
        assert data["out_of_scope"] is True
    if "exact" in expect:
        assert len(data["selected_tools"]) == expect["exact"]
    if "include" in expect:
        assert expect["include"] in [t["tool_id"] for t in data["selected_tools"]]


# --- batch routing, format validation, productivity catalog (added) -------- #
def test_route_batch():
    r = client.post("/api/v1/route/batch", json={
        "queries": ["What was our total revenue last quarter?",
                    "What is the capital of France?"]})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 2
    assert body["results"][0]["selected_tools"][0]["tool_id"] == "fin.get_revenue_report"
    assert body["results"][1]["out_of_scope"] is True


def test_route_batch_empty_422():
    r = client.post("/api/v1/route/batch", json={"queries": ["   ", ""]})
    assert r.status_code == 422


def test_route_unknown_format_422():
    r = client.post("/api/v1/route", json={"query": "revenue", "format": "bogus"})
    assert r.status_code == 422


def test_route_format_case_insensitive():
    r = client.post("/api/v1/route",
                    json={"query": "Pull revenue and email finance@corp.com", "format": "OpenAI"})
    assert r.status_code == 200
    assert isinstance(r.json().get("tools"), list)


def test_productivity_catalog_available_and_loads():
    assert "productivity" in client.get("/api/v1/catalog/available").json()["available"]
    load = client.post("/api/v1/catalog/load", json={"name": "productivity"})
    assert load.status_code == 200 and load.json()["tool_count"] == 23
    try:
        ids = [t["tool_id"] for t in client.post(
            "/api/v1/route",
            json={"query": "schedule a Zoom with the client"}).json()["selected_tools"]]
        assert "zoom.create_meeting" in ids
    finally:
        client.post("/api/v1/catalog/load", json={"name": "enterprise"})  # restore
