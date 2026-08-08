"""Low-level linguistic signals + a capability-based tool finder.

Everything here keys off *semantics* (query vocabulary + tool metadata), never
off exact query strings or hardcoded tool ids. That is what makes the router
generalize to unseen queries and stay correct across catalog mutations
(rename/replace/add): a detector asks for "the tool in the communication
cluster that talks about Slack", not for the literal id ``comm.send_slack``.
"""
from __future__ import annotations

import re
from typing import Iterable, List, Optional


# --------------------------------------------------------------------------- #
# Position helper — where in the query a concept first appears (for ordering).
# --------------------------------------------------------------------------- #
def first_pos(q: str, *words: str) -> int:
    positions = [q.find(w) for w in words if w in q]
    positions = [p for p in positions if p >= 0]
    return min(positions) if positions else 10_000


def contains_any(q: str, words: Iterable[str]) -> bool:
    return any(w in q for w in words)


# --------------------------------------------------------------------------- #
# Semantic predicates (generalizable — vocabulary, not fixed queries)
# --------------------------------------------------------------------------- #
PII_TERMS = ("ssn", "social security", "national id", "home address", "mailing address",
             "salary", "compensation", "comp band", "payroll")


def wants_pii(q: str) -> bool:
    return contains_any(q, PII_TERMS)


def wants_attachment(q: str) -> bool:
    """The email/message must carry a file artifact."""
    if "attach" in q:
        return True
    # emailing a produced artifact (chart/report/pdf/file/document/contract)
    artifact = contains_any(q, ("chart", "report file", "the file", "pdf", "document",
                                "spreadsheet", "workbook", "attachment", "contract"))
    return artifact and contains_any(q, ("email", "e-mail", "mail "))


def is_urgent_incident(q: str) -> bool:
    urgent = contains_any(q, ("right now", "outage", "down", "500s", "500 error",
                              "throwing 500", "degrad", "customers", "urgent",
                              "page on-call", "on-call", "sev1", "sev2"))
    prod = contains_any(q, ("prod", "production"))
    declare = contains_any(q, ("incident",))
    return declare or (urgent and prod) or ("throwing 500" in q)


def is_routine_ticket(q: str) -> bool:
    return contains_any(q, ("service desk", "service-desk", "access request",
                            "laptop", "support ticket", "raise a ticket",
                            "open a ticket", "request access"))


def channel_slack(q: str) -> bool:
    return "slack" in q


def channel_teams(q: str) -> bool:
    return "teams" in q


def channel_sms(q: str) -> bool:
    return contains_any(q, ("sms", "text message", "text her", "text him", "text them"))


def wants_excel(q: str) -> bool:
    return contains_any(q, ("excel", "xlsx", ".xls", "workbook"))


def wants_csv(q: str) -> bool:
    return "csv" in q


def wants_spreadsheet(q: str) -> bool:
    return contains_any(q, ("spreadsheet", "sheet"))


def wants_dms(q: str) -> bool:
    return contains_any(q, ("document system", "document management", "dms",
                            "so people can search", "searchable", "share it with",
                            "documents system"))


def wants_object_storage(q: str) -> bool:
    return contains_any(q, ("bucket", "s3", "blob", "object storage", "raw log",
                            " key ", "under key", "archive bucket"))


def wants_dashboard_tile(q: str) -> bool:
    return contains_any(q, ("dashboard tile", "interactive", "bi workspace",
                            "workspace tile", "dashboard visualization"))


def wants_chart_image(q: str) -> bool:
    return contains_any(q, ("chart", "bar chart", "line chart", "pie chart", "graph",
                            "plot", "image"))


def has_recipient_list(q: str) -> Optional[int]:
    """Count enumerated recipients/targets like 'Dana, Omar, and Lin'."""
    # capture "to X, Y, and Z" or "X, Y and Z services"
    m = re.search(r"\bto\s+([A-Za-z0-9@._#\- ,]+?)(?:\s+[—-]|$|\.)", q)
    span = m.group(1) if m else q
    return _enum_count(span)


def _enum_count(span: str) -> Optional[int]:
    # normalise "a, b, and c" / "a, b and c" / "a and b"
    span = span.strip()
    parts = re.split(r",\s*|\s+and\s+", span)
    parts = [p.strip() for p in parts if p.strip()]
    # only meaningful if 2+ short tokens (names / service names)
    if len(parts) >= 2 and all(len(p.split()) <= 3 for p in parts):
        return len(parts)
    return None


def enum_between(q: str, start_words: Iterable[str], end_words: Iterable[str]) -> Optional[int]:
    """Count an enumeration between an action word and a trailing noun,
    e.g. restart [the] auth, billing, and gateway [services]."""
    start = first_pos(q, *start_words)
    if start >= 10_000:
        return None
    end = min([q.find(w, start) for w in end_words if q.find(w, start) >= 0] or [len(q)])
    span = q[start:end]
    # drop the leading verb tokens
    span = re.sub(r"^\s*\w+\s+(the\s+)?", "", span)
    return _enum_count(span)


VAGUE_RECIPIENTS = ("the team", "everyone", "them", "the group", "the channel", "folks")
PRONOUN_OBJECTS = ("send it", "send this", "send that", "post it", "share it")

AMBIGUOUS_VERSION = ("same way we always", "the usual way", "like before", "as usual",
                     "the way we always", "how we always")

# Pure trivia with no enterprise tool. NOTE: weather/price/etc. are deliberately
# excluded — in catalogs that contain weather/finance tools those ARE routable.
GENERAL_KNOWLEDGE = ("capital of", "who is", "who was", "population of",
                     "meaning of life", "how many continents")


# --------------------------------------------------------------------------- #
# Capability-based tool finder (mutation resilient)
# --------------------------------------------------------------------------- #
def _param_names(tool) -> str:
    return " ".join(p.get("name", "") for p in tool.get("parameters", [])).lower()


def find_tool(
    catalog,
    contains_all: Optional[List[str]] = None,
    contains_any_of: Optional[List[str]] = None,
    cluster: Optional[str] = None,
    clusters: Optional[List[str]] = None,
    exclude_terms: Optional[List[str]] = None,
    exclude_ids: Optional[List[str]] = None,
    side_effect: Optional[str] = None,
    name_all: Optional[List[str]] = None,
    name_none: Optional[List[str]] = None,
    require_param: Optional[str] = None,
    exclude_param: Optional[str] = None,
    prefer_current: bool = True,
) -> Optional[str]:
    """Return the id of the best catalog tool matching capability constraints.

    Matches primarily against each tool's NAME and PARAMETERS (clean semantic
    signals), with description text as a secondary boost. This resolves
    capabilities dynamically — a replaced/renamed tool is still found by what it
    *does* — while avoiding false hits from words that only appear in a
    description (e.g. ``send_email`` saying it does NOT support attachments).
    """
    contains_all = [c.lower() for c in (contains_all or [])]
    contains_any_of = [c.lower() for c in (contains_any_of or [])]
    exclude_terms = [c.lower() for c in (exclude_terms or [])]
    name_all = [c.lower() for c in (name_all or [])]
    name_none = [c.lower() for c in (name_none or [])]
    exclude_ids = set(exclude_ids or [])
    allowed = set(clusters or ([cluster] if cluster else []))

    best_id, best_score = None, -1.0
    for tool in catalog.tools:
        if tool["id"] in exclude_ids:
            continue
        if allowed and tool.get("cluster") not in allowed:
            continue
        if side_effect and tool.get("side_effects") != side_effect:
            continue
        name = tool.get("name", "").lower()
        params = _param_names(tool)
        text = catalog.embedding_text(tool).lower()

        if name_all and not all(t in name for t in name_all):
            continue
        if name_none and any(t in name for t in name_none):
            continue
        if require_param and require_param.lower() not in params:
            continue
        if exclude_param and exclude_param.lower() in params:
            continue
        if any(term in text for term in exclude_terms):
            continue
        if not all(term in text for term in contains_all):
            continue

        score = 0.0
        score += sum(2.0 for term in contains_all if term in text)
        score += sum(1.0 for term in contains_any_of if term in text)
        score += sum(2.5 for term in contains_all + contains_any_of if term in name)
        score += sum(2.0 for term in name_all)
        if prefer_current and tool.get("deprecated"):
            score -= 1.0
        if score > best_score:
            best_id, best_score = tool["id"], score
    return best_id
