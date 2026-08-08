"""Shared conversions between internal params and JSON-Schema.

Internal parameter shape (native catalog):
    {"name": str, "type": str, "required": bool, "description": str, "enum": [...]}

JSON-Schema shape (OpenAI / Anthropic / MCP / LangChain):
    {"type": "object", "properties": {name: {"type": ..., "description": ...}},
     "required": [names]}
"""
from __future__ import annotations

from typing import Any, Dict, List

# internal type token -> JSON-Schema type
_TO_JSON = {
    "str": "string", "string": "string", "text": "string", "email": "string",
    "id": "string", "uuid": "string", "date": "string", "datetime": "string",
    "int": "integer", "integer": "integer",
    "float": "number", "number": "number", "double": "number",
    "bool": "boolean", "boolean": "boolean",
    "list": "array", "array": "array",
    "dict": "object", "object": "object", "json": "object",
}
# JSON-Schema type -> internal token (kept readable/native)
_FROM_JSON = {
    "string": "string", "integer": "integer", "number": "number",
    "boolean": "boolean", "array": "array", "object": "object",
}


def json_schema_from_params(params: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Internal parameter list -> JSON-Schema object."""
    properties: Dict[str, Any] = {}
    required: List[str] = []
    for p in params or []:
        name = p.get("name")
        if not name:
            continue
        prop: Dict[str, Any] = {"type": _TO_JSON.get(str(p.get("type", "string")).lower(), "string")}
        if p.get("description"):
            prop["description"] = p["description"]
        if p.get("enum"):
            prop["enum"] = p["enum"]
        properties[name] = prop
        if p.get("required"):
            required.append(name)
    schema: Dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        schema["required"] = required
    return schema


def params_from_json_schema(schema: Dict[str, Any]) -> List[Dict[str, Any]]:
    """JSON-Schema object -> internal parameter list."""
    if not isinstance(schema, dict):
        return []
    props = schema.get("properties", {}) or {}
    required = set(schema.get("required", []) or [])
    out: List[Dict[str, Any]] = []
    for name, spec in props.items():
        spec = spec or {}
        jtype = spec.get("type", "string")
        if isinstance(jtype, list):  # ["string","null"]
            jtype = next((t for t in jtype if t != "null"), "string")
        param: Dict[str, Any] = {
            "name": name,
            "type": _FROM_JSON.get(jtype, "string"),
            "required": name in required,
        }
        if spec.get("description"):
            param["description"] = spec["description"]
        if spec.get("enum"):
            param["enum"] = spec["enum"]
        out.append(param)
    return out


def is_json_schema_params(params: Any) -> bool:
    """True if ``params`` looks like a JSON-Schema object rather than the native list."""
    return isinstance(params, dict) and (
        "properties" in params or params.get("type") == "object"
    )
