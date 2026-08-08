"""Agent 4: VALIDATOR — self-check + fallback trigger.

After selection, verify the chosen tools can actually satisfy the query. The
canonical catch: the query says "attach ... to an email" but the selected tool
is plain ``send_email`` (no attachment param). The validator flags the missing
capability and tells the resilience layer which cluster to widen into.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from app.router.agents import signals as S


@dataclass
class Validation:
    needs_retry: bool = False
    missing_capability: Optional[str] = None
    widen_to_clusters: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.needs_retry


class Validator:
    def __init__(self, catalog) -> None:
        self.catalog = catalog

    def validate(self, query: str, selected_tool_ids: List[str]) -> Validation:
        q = query.lower()
        tools = [self.catalog.get(t) for t in selected_tool_ids if self.catalog.get(t)]

        # 1. attachment coverage — keyed on PARAM names, not descriptions
        #    (send_email's description literally says it lacks attachments)
        if S.wants_attachment(q):
            has_attach = any(
                "attach" in " ".join(p.get("name", "") for p in t.get("parameters", [])).lower()
                for t in tools
            )
            has_email = any(
                "email" in t.get("name", "").lower() or "mail" in t.get("name", "").lower()
                for t in tools
            )
            if has_email and not has_attach:
                return Validation(
                    needs_retry=True,
                    missing_capability="attachment_support",
                    widen_to_clusters=["communication"],
                    notes=["selected email tool cannot carry an attachment"],
                )

        # 2. PII coverage — a PII request served only by a non-PII identity tool
        if S.wants_pii(q):
            has_pii = any(
                "ssn" in [f.lower() for f in t.get("returns", {}).get("fields", [])]
                or "pii" in t.get("tags", [])
                for t in tools
            )
            if tools and not has_pii:
                return Validation(
                    needs_retry=True,
                    missing_capability="pii_access",
                    widen_to_clusters=["hr"],
                    notes=["selected tool lacks PII (SSN/address) fields"],
                )

        # 3. urgency coverage — routine ticket where an incident is required
        if S.is_urgent_incident(q) and not S.is_routine_ticket(q):
            picks_incident = any("incident" in t.get("description", "").lower() for t in tools)
            picks_ticket = any(
                "service-desk" in t.get("description", "").lower()
                or "service desk" in t.get("description", "").lower()
                for t in tools
            )
            if picks_ticket and not picks_incident:
                return Validation(
                    needs_retry=True,
                    missing_capability="incident_escalation",
                    widen_to_clusters=["it_devops"],
                    notes=["outage needs an incident/pager, not a service-desk ticket"],
                )

        return Validation(needs_retry=False)
