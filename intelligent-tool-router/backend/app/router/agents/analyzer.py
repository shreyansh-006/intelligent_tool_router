"""Agent 1: ANALYZER — deep query understanding (deterministic).

Extracts entities, classifies clusters, and raises the ambiguity/clarification
and out-of-scope flags that gate the rest of the pipeline. This is the stage
that "reasons" that SSN is PII, that "same way we always have" is an ambiguous
version signal, and that "send it to the team" is under-specified.
"""
from __future__ import annotations

import re
from typing import List

from app.models import Entities, QueryAnalysis
from app.router.agents import signals as S
from app.router.selection.entity_matcher import extract as extract_entities
from app.router.selection.version_resolver import has_legacy_signal


class Analyzer:
    def __init__(self, catalog, retriever=None) -> None:
        self.catalog = catalog
        self.retriever = retriever

    def analyze(self, query: str) -> QueryAnalysis:
        q = query.lower().strip()
        self._orig = query
        entities = extract_entities(query)
        clusters: List[str] = (
            self.retriever.classify_clusters(query) if self.retriever else []
        )
        analysis = QueryAnalysis(
            original_query=query, entities=entities, clusters=clusters
        )

        # --- ambiguity / clarification signals -------------------------- #
        if self._is_vague_send(q, entities):
            analysis.requires_clarification = True
            analysis.ambiguity_flags.append("underspecified_send")
            analysis.clarification_question = (
                "What should I send, through which channel, and to whom? "
                "Please give the content, a channel (email/Slack/Teams/SMS), "
                "and a specific recipient."
            )
            return analysis

        if self._is_vague_destructive(q, entities):
            analysis.requires_clarification = True
            analysis.ambiguity_flags.append("underspecified_destructive")
            analysis.clarification_question = self._destructive_question(q)
            return analysis

        if S.contains_any(q, S.AMBIGUOUS_VERSION) and "invoice" in q and not has_legacy_signal(q):
            analysis.requires_clarification = True
            analysis.ambiguity_flags.append("ambiguous_version_signal")
            analysis.clarification_question = (
                "There are two invoice tools — the current v2 and a deprecated "
                "legacy v1. Which format should I use?"
            )
            return analysis

        # --- out-of-scope (general knowledge, no enterprise capability) --- #
        if self._is_general_knowledge(q):
            analysis.out_of_scope = True

        return analysis

    # ------------------------------------------------------------------ #
    def _is_vague_send(self, q: str, e: Entities) -> bool:
        send_verb = S.contains_any(
            q, ("send ", "notify", "message ", "email ", "post ", "share ", "tell ")
        )
        if not send_verb:
            return False
        pronoun_obj = S.contains_any(q, S.PRONOUN_OBJECTS)
        vague_recipient = S.contains_any(q, S.VAGUE_RECIPIENTS)
        concrete_channel = (
            S.channel_slack(q) or S.channel_teams(q) or S.channel_sms(q) or bool(e.emails)
        )
        concrete_recipient = bool(e.emails) or bool(
            re.search(r"#[\w-]+", q)
        ) or self._has_proper_name_recipient(q)
        # vague only when object is a pronoun AND recipient is vague AND no channel
        if pronoun_obj and vague_recipient and not concrete_channel and not concrete_recipient:
            return True
        return False

    def _has_proper_name_recipient(self, q: str) -> bool:
        # names appear capitalised in the original; approximate via "to <Name>"
        m = re.search(r"\bto\s+([A-Z][a-z]+)", self._orig)
        return bool(m)

    def _is_vague_destructive(self, q: str, e: Entities) -> bool:
        destructive = S.contains_any(
            q, ("delete", "wipe", "cancel", "remove", "purge", "deactivate", "destroy")
        )
        if not destructive:
            return False
        sweeping = S.contains_any(q, ("all ", "everything", "every ", "entire"))
        has_specific_target = (
            bool(e.user_ids) or bool(e.member_ids) or bool(e.employee_ids)
            or bool(e.customer_ids) or bool(e.contract_ids)
            or bool(re.search(r"\b[A-Z]+-\d+\b", self._orig))
            or bool(re.search(r"\bevent[_ -]?\w*\d", q))
        )
        # "cancel the meeting" (no id) / "delete all records" (sweeping) => clarify
        if sweeping:
            return True
        if not has_specific_target:
            return True
        return False

    def _destructive_question(self, q: str) -> str:
        if "meeting" in q or "event" in q:
            return "Which meeting/event should I cancel? Please provide its id or title."
        return (
            "This is a destructive, sweeping action and no matching bulk tool "
            "exists. Please confirm the exact records/resources and scope before "
            "I proceed."
        )

    def _is_general_knowledge(self, q: str) -> bool:
        return S.contains_any(q, S.GENERAL_KNOWLEDGE)
