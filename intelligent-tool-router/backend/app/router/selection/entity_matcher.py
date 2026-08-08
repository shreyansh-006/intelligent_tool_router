"""Regex entity extraction — zero-cost structured signal for parameter-aware
tool selection (e.g. an email in the query steers identity lookup to
``get_user_by_email``).
"""
from __future__ import annotations

import re

from app.models import Entities

_PATTERNS = {
    "emails": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "user_ids": re.compile(r"\bU-\d{2,}\b", re.IGNORECASE),
    "member_ids": re.compile(r"\bM-\d{2,}\b", re.IGNORECASE),
    "employee_ids": re.compile(r"\bE-\d{2,}\b", re.IGNORECASE),
    "customer_ids": re.compile(r"\bCUST-\d+\b", re.IGNORECASE),
    "contract_ids": re.compile(r"\b(?:CTR|CON|CONTRACT)-\d+\b", re.IGNORECASE),
    "versions": re.compile(r"\bv\d+(?:\.\d+)*\b|\blegacy\b|\bdeprecated\b|\bold format\b", re.IGNORECASE),
    "amounts": re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?"),
}

# bucket/key style object-storage references, e.g. "'ops-archive' bucket under key logs/2025.gz"
_BUCKET = re.compile(r"bucket|/[\w./-]+\.(?:gz|log|csv|json|parquet|zip|bin)\b", re.IGNORECASE)


def extract(query: str) -> Entities:
    e = Entities()
    for field, pat in _PATTERNS.items():
        matches = pat.findall(query)
        if matches:
            # dedupe preserving order, normalise case for id-like fields
            seen = []
            for m in matches:
                m = m.strip()
                if field in ("user_ids", "member_ids", "employee_ids", "customer_ids", "contract_ids"):
                    m = m.upper()
                if m not in seen:
                    seen.append(m)
            setattr(e, field, seen)
    if _BUCKET.search(query):
        e.buckets = ["object_store_ref"]
    return e
