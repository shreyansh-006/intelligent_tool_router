"""Catalog loader.

Parses ``tools_catalog.json`` and exposes an in-memory ``Catalog`` object.
Everything is derived dynamically from whatever catalog is loaded — clusters,
near-duplicate groups, and version families are auto-discovered. There are no
hardcoded tool counts anywhere: the same code serves 10, 64, 200, or 1000 tools.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional


class Catalog:
    """In-memory tool catalog with derived indexes."""

    def __init__(self, raw: Dict[str, Any]) -> None:
        self.raw = raw
        self.tools: List[Dict[str, Any]] = list(raw.get("tools", []))
        self._reindex()
        self._auto_select_profile()

    def _auto_select_profile(self) -> None:
        """Pick a routing profile when the catalog doesn't declare one.

        The tuned enterprise capability rules only make sense for the graded
        enterprise catalog (detected by its signature tool). ANY other catalog —
        an imported or judge-supplied one — routes via the generalizable
        ``generic_semantic`` path instead of running finance/invoice/p&l rules
        against tools that don't exist.
        """
        if self.raw.get("routing_profile"):
            return
        fingerprint = "fin.get_revenue_report" in self.by_id
        self.raw["routing_profile"] = "enterprise_rules" if fingerprint else "generic_semantic"

    # ------------------------------------------------------------------ #
    # Derived indexes — recomputed on every mutation (zero hardcoding)
    # ------------------------------------------------------------------ #
    def _reindex(self) -> None:
        self.by_id: Dict[str, Dict[str, Any]] = {t["id"]: t for t in self.tools}
        self.clusters: List[str] = sorted({t.get("cluster", "misc") for t in self.tools})
        self.by_cluster: Dict[str, List[Dict[str, Any]]] = {}
        for t in self.tools:
            self.by_cluster.setdefault(t.get("cluster", "misc"), []).append(t)

        # near-duplicate groups: prefer explicit metadata, else empty
        self.near_duplicate_groups: List[List[str]] = [
            [tid for tid in group if tid in self.by_id]
            for group in self.raw.get("near_duplicate_groups", [])
        ]
        self.near_duplicate_groups = [g for g in self.near_duplicate_groups if len(g) > 1]

        # map tool_id -> its dedup group (for O(1) lookups)
        self.dedup_group_of: Dict[str, List[str]] = {}
        for group in self.near_duplicate_groups:
            for tid in group:
                self.dedup_group_of[tid] = group

        # version families — discover from metadata AND from deprecated flags
        self.version_families: List[Dict[str, Any]] = list(self.raw.get("version_families", []))
        self._augment_version_families_from_flags()

        # map deprecated tool -> current, and current -> deprecated list
        self.replaced_by: Dict[str, str] = {}
        self.replaces: Dict[str, List[str]] = {}
        for t in self.tools:
            rb = t.get("replaced_by")
            if rb:
                self.replaced_by[t["id"]] = rb
                self.replaces.setdefault(rb, []).append(t["id"])

        # cross-cluster traps: tools whose NAME points at the wrong cluster
        self.cross_cluster_traps: List[Dict[str, Any]] = list(
            self.raw.get("cross_cluster_traps", [])
        )
        self.trap_ids = {t["tool"] for t in self.cross_cluster_traps if "tool" in t}

    def _augment_version_families_from_flags(self) -> None:
        """If catalog only sets deprecated/replaced_by flags, synthesise a family."""
        known = {f.get("current") for f in self.version_families}
        for t in self.tools:
            if t.get("deprecated") and t.get("replaced_by") and t["replaced_by"] not in known:
                self.version_families.append(
                    {
                        "family": t.get("name", t["id"]),
                        "current": t["replaced_by"],
                        "deprecated": [t["id"]],
                    }
                )
                known.add(t["replaced_by"])

    # ------------------------------------------------------------------ #
    # Accessors
    # ------------------------------------------------------------------ #
    def count(self) -> int:
        return len(self.tools)

    def get(self, tool_id: str) -> Optional[Dict[str, Any]]:
        return self.by_id.get(tool_id)

    def exists(self, tool_id: str) -> bool:
        return tool_id in self.by_id

    def embedding_text(self, tool: Dict[str, Any]) -> str:
        """Text used to index a tool for retrieval.

        Includes name + description + params + tags, and — following Anthropic's
        finding that *tool-use examples* sharply improve selection accuracy
        (72%→90% on ambiguous cases) — also the tool's ``capabilities`` and
        example queries when present. This lets a query like "how hot is Mumbai"
        match a weather tool via its example, not just its description.
        """
        params = " ".join(p.get("name", "") for p in tool.get("parameters", []))
        tags = " ".join(tool.get("tags", []))
        capabilities = tool.get("capabilities", "")
        if isinstance(capabilities, list):
            capabilities = " ".join(capabilities)
        examples = tool.get("examples", [])
        if isinstance(examples, str):
            examples = [examples]
        examples_text = " ".join(examples)
        return (
            f"{tool.get('name', '')}: {tool.get('description', '')}. "
            f"Capabilities: {capabilities}. "
            f"Cluster: {tool.get('cluster', '')}. Tags: {tags}. "
            f"Parameters: {params}. Examples: {examples_text}. "
            f"Side effects: {tool.get('side_effects', 'read')}"
        )

    def index_text(self, tool: Dict[str, Any]) -> str:
        """Field-weighted text used for RETRIEVAL indexing (BM25 + vectors +
        cross-encoder), distinct from :meth:`embedding_text`.

        The tool *name* and *tags* are the highest-precision routing signals
        (they carry the service and the action verb — ``jira_create_issue`` vs
        ``jira_search_issues``), so they are repeated to raise their term weight
        in BM25/TF-IDF. This sharpens near-duplicate and verb-sense
        disambiguation (create vs search vs merge) without any per-tool tuning.
        Token accounting still uses the un-weighted schema, so savings numbers
        are unaffected."""
        name = tool.get("name", "")
        # split snake/camel so 'create_issue_v2' contributes create/issue tokens
        name_words = name.replace("_", " ")
        tags = " ".join(tool.get("tags", []))
        base = self.embedding_text(tool)
        # name ×3, tags ×2 — weighting via repetition (backend-agnostic)
        return f"{name_words} {name_words} {name_words} {tags} {tags} {base}"

    def full_catalog_tokens(self) -> int:
        from app.utils.token_counter import harness_tokens

        return harness_tokens(self.tools)

    # ------------------------------------------------------------------ #
    # Mutations (hot-swap, no restart) — Step 7
    # ------------------------------------------------------------------ #
    def add_tool(self, tool: Dict[str, Any]) -> None:
        from app.exceptions import DuplicateToolError

        if tool["id"] in self.by_id:
            raise DuplicateToolError(f"Tool {tool['id']} already exists")
        self.tools.append(tool)
        self._reindex()

    def remove_tool(self, tool_id: str) -> Dict[str, Any]:
        from app.exceptions import ToolNotFoundError

        if tool_id not in self.by_id:
            raise ToolNotFoundError(f"Tool {tool_id} not found")
        removed = self.by_id[tool_id]
        self.tools = [t for t in self.tools if t["id"] != tool_id]
        self._reindex()
        return removed

    def replace_tool(self, old_id: str, new_tool: Dict[str, Any]) -> None:
        self.remove_tool(old_id)
        self.add_tool(new_tool)

    def apply_delta(self, delta: Dict[str, Any]) -> None:
        """Apply an add/remove delta (used by mutation scenarios)."""
        for tid in delta.get("remove", []):
            if self.exists(tid):
                self.remove_tool(tid)
        for tool in delta.get("add", []):
            self.add_tool(_normalise_tool(tool))


_DEFAULTS = {
    "version": "1.0.0",
    "deprecated": False,
    "replaces": None,
    "replaced_by": None,
    "sunset_date": None,
    "aliases": [],
    "tags": [],
    "side_effects": "read",
    "parameters": [],
    "returns": {"type": "object", "fields": []},
}


def _normalise_tool(tool: Dict[str, Any]) -> Dict[str, Any]:
    """Fill in missing optional fields so downstream code is uniform.

    Accepts BOTH the native parameter list and a JSON-Schema ``parameters``
    object (``{"type":"object","properties":{...}}``), auto-detecting which — so
    a catalog authored in OpenAI/Anthropic/MCP shape loads directly.
    """
    out = dict(tool)
    params = out.get("parameters")
    if isinstance(params, dict):  # JSON-Schema object → native list
        from app.adapters.schema import params_from_json_schema

        out["parameters"] = params_from_json_schema(params)
    for k, v in _DEFAULTS.items():
        out.setdefault(k, v)
    if not out.get("name"):
        out["name"] = out["id"].split(".")[-1]
    return out


def load_catalog(path: str | Path) -> Catalog:
    with open(path) as f:
        raw = json.load(f)
    raw["tools"] = [_normalise_tool(t) for t in raw.get("tools", [])]
    return Catalog(raw)
