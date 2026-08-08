"""Phase 2 — bidirectional format adapters (importers + exporters)."""
from __future__ import annotations

import json
import os

import pytest

from app.adapters import (
    export,
    from_anthropic_tools,
    from_langchain_tools,
    from_mcp_list_tools,
    from_openai_tools,
    to_anthropic,
    to_mcp,
    to_openai,
)
from app.adapters.schema import json_schema_from_params, params_from_json_schema
from app.catalog.loader import Catalog, load_catalog
from tool_router import ToolRouter

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "tools_catalog.json")

OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "weather_get_current",
            "description": "Get the current temperature and conditions for a city.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "City name"},
                    "units": {"type": "string", "enum": ["c", "f"]},
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "weather_get_forecast",
            "description": "Get a weather forecast for a city (legacy).",
            "parameters": {"type": "object", "properties": {"city": {"type": "string"}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "weather_get_forecast_v2",
            "description": "Get a multi-day weather forecast for a city.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}, "days": {"type": "integer"}},
                "required": ["city"],
            },
        },
    },
]


def test_schema_roundtrip():
    params = [
        {"name": "city", "type": "string", "required": True, "description": "City"},
        {"name": "days", "type": "integer", "required": False},
    ]
    schema = json_schema_from_params(params)
    assert schema["type"] == "object"
    assert schema["required"] == ["city"]
    back = params_from_json_schema(schema)
    assert {p["name"] for p in back} == {"city", "days"}
    assert next(p for p in back if p["name"] == "city")["required"] is True


def test_from_openai_and_derivations():
    cat = Catalog(from_openai_tools(OPENAI_TOOLS))
    assert cat.count() == 3
    # cluster derived from namespace prefix
    assert cat.get("weather_get_current")["cluster"] == "weather"
    # version family derived from _v2 suffix + v1 sibling
    fams = cat.version_families
    fam = next((f for f in fams if f["current"] == "weather_get_forecast_v2"), None)
    assert fam is not None
    assert "weather_get_forecast" in fam["deprecated"]
    # imported catalogs route via the generic semantic path
    assert cat.raw["routing_profile"] == "generic_semantic"


def test_import_export_roundtrip_openai():
    raw = from_openai_tools(OPENAI_TOOLS)
    cat = Catalog(raw)
    exported = to_openai(["weather_get_current"], cat)
    assert exported[0]["type"] == "function"
    fn = exported[0]["function"]
    assert fn["name"] == "weather_get_current"
    assert "city" in fn["parameters"]["properties"]
    assert fn["parameters"]["required"] == ["city"]


def test_anthropic_and_mcp_roundtrip():
    anthropic_in = [{"name": "t.x", "description": "d",
                     "input_schema": {"type": "object", "properties": {"a": {"type": "string"}},
                                      "required": ["a"]}}]
    cat = Catalog(from_anthropic_tools(anthropic_in))
    out = to_anthropic(["t.x"], cat)
    assert out[0]["input_schema"]["required"] == ["a"]

    mcp_in = {"tools": [{"name": "m.y", "description": "d",
                         "inputSchema": {"type": "object", "properties": {"b": {"type": "integer"}}}}]}
    cat2 = Catalog(from_mcp_list_tools(mcp_in))
    out2 = to_mcp(["m.y"], cat2)
    assert out2[0]["inputSchema"]["properties"]["b"]["type"] == "integer"


def test_langchain_dict_import():
    lc = [{"name": "lc.tool", "description": "d",
           "args": {"q": {"type": "string"}}}]
    cat = Catalog(from_langchain_tools(lc))
    assert cat.get("lc.tool")
    assert cat.get("lc.tool")["parameters"][0]["name"] == "q"


def test_native_catalog_import_preserves_metadata():
    """Loading the native catalog must NOT lose cluster / dedup / version metadata."""
    cat = load_catalog(DATA)
    assert len(cat.clusters) == 13
    assert len(cat.near_duplicate_groups) >= 1
    assert len(cat.version_families) >= 1
    assert cat.trap_ids  # cross_cluster_traps preserved


def test_route_format_export_matches_selection():
    router = ToolRouter.from_catalog_file(DATA)
    res = router.route("restart the payments service twice", format="openai")
    assert res.tools is not None
    exported_names = {t["function"]["name"] for t in res.tools}
    assert exported_names == set(res.tool_ids)


def test_export_unknown_format_raises():
    cat = load_catalog(DATA)
    with pytest.raises(ValueError):
        export(["fin.get_revenue_report"], cat, "protobuf")
