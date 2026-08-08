"""Hot-swap catalog mutations + synthetic tool generation for scale tests.

Add / remove / replace / upgrade tools at runtime with no restart. New tools
are routable immediately because the retriever re-indexes incrementally.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List

_CLUSTERS = [
    "finance", "communication", "analytics", "hr", "identity", "it_devops",
    "crm", "calendar", "documents", "cloud_storage", "marketing", "legal", "data_export",
]

# neutral verb/noun templates so synthetic tools are plausible but don't collide
# with the semantics of the graded tools
_TEMPLATES = [
    ("list_{n}", "List {n} entries for reporting.", "read"),
    ("archive_{n}", "Archive a {n} record for long-term retention.", "write"),
    ("get_{n}_status", "Return the current status of a {n}.", "read"),
    ("tag_{n}", "Attach a label to a {n} record.", "write"),
    ("refresh_{n}", "Refresh the cached view of a {n}.", "write"),
]
_NOUNS = ["widget", "ledger_entry", "batch_job", "audit_log", "webhook", "quota",
          "snapshot", "policy", "token", "region"]


def generate_synthetic_tools(count: int, start_index: int = 0) -> List[Dict[str, Any]]:
    """Generate N plausible, semantically-neutral tools spread across clusters."""
    tools = []
    for i in range(count):
        idx = start_index + i
        cluster = _CLUSTERS[idx % len(_CLUSTERS)]
        tmpl_name, tmpl_desc, se = _TEMPLATES[idx % len(_TEMPLATES)]
        noun = _NOUNS[idx % len(_NOUNS)]
        name = tmpl_name.format(n=noun) + f"_{idx}"
        prefix = cluster.split("_")[0][:4]
        tools.append(
            {
                "id": f"{prefix}.{name}",
                "name": name,
                "cluster": cluster,
                "description": tmpl_desc.format(n=noun) + f" (synthetic tool #{idx}).",
                "version": "1.0.0",
                "deprecated": False,
                "replaced_by": None,
                "tags": [noun, "synthetic"],
                "side_effects": se,
                "parameters": [{"name": f"{noun}_id", "type": "string", "required": True,
                                "description": ""}],
                "returns": {"type": "object", "fields": ["result"]},
            }
        )
    return tools


def scaled_catalog(base_raw: Dict[str, Any], target: int) -> Dict[str, Any]:
    """Return a copy of the raw catalog grown to ``target`` tools."""
    raw = copy.deepcopy(base_raw)
    current = len(raw["tools"])
    if target > current:
        raw["tools"].extend(generate_synthetic_tools(target - current, current))
    raw["tool_count"] = len(raw["tools"])
    return raw
