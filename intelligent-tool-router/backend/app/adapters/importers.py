"""Importers — foreign tool-schema lists → an internal Catalog raw dict.

Each importer ingests the tool format of a popular agent stack and produces a
catalog dict the engine can load. Router metadata (cluster, version families) is
DERIVED where the source carries hints (namespace prefixes, ``_v2`` suffixes,
``deprecated`` flags) and DEGRADES GRACEFULLY where absent — near-duplicate
groups are left for the Phase-9 auto-discovery pass.

Imported catalogs default to ``routing_profile = "generic_semantic"``: they are
not the tuned enterprise catalog, so they route via pure semantic retrieval.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

from app.adapters.schema import params_from_json_schema

_V_SUFFIX = re.compile(r"_v(\d+)$", re.IGNORECASE)


def _cluster_from_name(name: str, explicit: Any = None) -> str:
    if explicit:
        return str(explicit)
    # namespace prefix convention: gmail_send_email -> gmail, asana_search -> asana
    if "_" in name:
        return name.split("_", 1)[0]
    if "." in name:
        return name.split(".", 1)[0]
    return "imported"


def _base_tool(name: str, description: str, params: List[Dict[str, Any]],
               source: Dict[str, Any]) -> Dict[str, Any]:
    tool: Dict[str, Any] = {
        "id": name,
        "name": name,
        "description": description or "",
        "cluster": _cluster_from_name(name, source.get("cluster") or source.get("x-cluster")),
        "parameters": params,
        "tags": source.get("tags", []) or [],
        "side_effects": source.get("side_effects", "read"),
    }
    if source.get("examples"):
        tool["examples"] = source["examples"]
    if source.get("capabilities"):
        tool["capabilities"] = source["capabilities"]
    if source.get("deprecated"):
        tool["deprecated"] = True
    return tool


def _wrap(tools: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Wrap imported tools into a catalog dict and derive version families."""
    version_families = _derive_version_families(tools)
    return {
        "catalog_version": "imported-1.0",
        "generated_for": "imported catalog",
        "routing_profile": "generic_semantic",
        "tool_count": len(tools),
        "tools": tools,
        "near_duplicate_groups": [],   # auto-discovered later
        "version_families": version_families,
        "cross_cluster_traps": [],
    }


def _derive_version_families(tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by_base: Dict[str, List[str]] = {}
    for t in tools:
        m = _V_SUFFIX.search(t["id"])
        base = _V_SUFFIX.sub("", t["id"]) if m else t["id"]
        by_base.setdefault(base, []).append(t["id"])
    families: List[Dict[str, Any]] = []
    for base, members in by_base.items():
        if len(members) < 2:
            continue
        members_sorted = sorted(members, key=lambda x: (_V_SUFFIX.search(x).group(1)
                                                        if _V_SUFFIX.search(x) else "0"))
        current = members_sorted[-1]
        families.append({"family": base, "current": current,
                         "deprecated": [m for m in members_sorted if m != current]})
    return families


# --------------------------------------------------------------------------- #
# Public importers
# --------------------------------------------------------------------------- #
def from_openai_tools(tools: List[Dict[str, Any]]) -> Dict[str, Any]:
    """OpenAI function-calling: [{"type":"function","function":{name,description,parameters}}]."""
    out = []
    for t in tools or []:
        fn = t.get("function", t)  # tolerate bare function objects
        name = fn.get("name")
        if not name:
            continue
        params = params_from_json_schema(fn.get("parameters", {}))
        out.append(_base_tool(name, fn.get("description", ""), params, fn))
    return _wrap(out)


def from_anthropic_tools(tools: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Anthropic tool-use: [{name, description, input_schema}]."""
    out = []
    for t in tools or []:
        name = t.get("name")
        if not name:
            continue
        params = params_from_json_schema(t.get("input_schema", {}))
        out.append(_base_tool(name, t.get("description", ""), params, t))
    return _wrap(out)


def from_mcp_list_tools(result: Any) -> Dict[str, Any]:
    """MCP list_tools result: object/list of {name, description, inputSchema}."""
    tools = result.get("tools", result) if isinstance(result, dict) else result
    out = []
    for t in tools or []:
        t = t if isinstance(t, dict) else _obj_to_dict(t)
        name = t.get("name")
        if not name:
            continue
        params = params_from_json_schema(t.get("inputSchema", t.get("input_schema", {})))
        out.append(_base_tool(name, t.get("description", ""), params, t))
    return _wrap(out)


def from_langchain_tools(tools: Any) -> Dict[str, Any]:
    """LangChain BaseTool objects: .name, .description, .args (JSON-Schema dict)."""
    out = []
    for t in tools or []:
        name = getattr(t, "name", None) or (t.get("name") if isinstance(t, dict) else None)
        if not name:
            continue
        description = getattr(t, "description", "") or (t.get("description", "") if isinstance(t, dict) else "")
        # LangChain exposes .args (JSON-Schema properties) or .args_schema (pydantic)
        args = getattr(t, "args", None)
        if args is None and isinstance(t, dict):
            args = t.get("args") or t.get("args_schema")
        schema = {"type": "object", "properties": args} if isinstance(args, dict) and "properties" not in args else (args or {})
        params = params_from_json_schema(schema)
        src = t if isinstance(t, dict) else {}
        out.append(_base_tool(name, description, params, src))
    return _wrap(out)


def _obj_to_dict(obj: Any) -> Dict[str, Any]:
    return {
        "name": getattr(obj, "name", None),
        "description": getattr(obj, "description", ""),
        "inputSchema": getattr(obj, "inputSchema", getattr(obj, "input_schema", {})),
    }
