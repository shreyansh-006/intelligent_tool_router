"""Shared text processing: tokenization, stemming-lite, synonym expansion."""
from __future__ import annotations

import re
from typing import Dict, List, Set

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS: Set[str] = {
    "the", "a", "an", "to", "of", "for", "and", "or", "in", "on", "at", "by",
    "with", "from", "this", "that", "these", "those", "it", "its", "is", "are",
    "was", "were", "be", "been", "please", "can", "you", "i", "we", "our", "me",
    "my", "us", "then", "so", "as", "into", "up", "out", "them", "their", "he",
    "she", "they", "will", "would", "should", "need", "want", "get", "got",
}

# Light synonym map — expands query terms toward tool vocabulary. Generalizable
# (domain vocabulary), NOT query-string matching.
_SYNONYMS: Dict[str, List[str]] = {
    "spreadsheet": ["excel", "csv", "xlsx", "export"],
    "sheet": ["excel", "spreadsheet"],
    "picture": ["chart", "image"],
    "graph": ["chart", "visualization"],
    "pnl": ["profit", "loss", "statement"],
    "p&l": ["pnl", "profit", "loss"],
    "earnings": ["revenue", "financials"],
    "signups": ["metric", "timeseries"],
    "blob": ["object", "s3", "storage", "bucket"],
    "outage": ["incident", "oncall", "down"],
    "500s": ["error", "incident", "outage"],
    "handoff": ["note", "message"],
    "sync": ["meeting", "slot"],
    "ssn": ["pii", "employee", "record"],
    "e-signature": ["signature", "sign", "esign"],
    "esignature": ["signature", "sign"],
    # domain synonyms that bridge natural language to tool vocabulary
    "freezing": ["weather", "temperature", "cold", "climate"],
    "cold": ["weather", "temperature", "climate"],
    "hot": ["weather", "temperature", "climate"],
    "raining": ["weather", "forecast", "precipitation"],
    "bitcoin": ["crypto", "btc", "cryptocurrency", "token"],
    "ethereum": ["crypto", "eth", "cryptocurrency", "token"],
    "crypto": ["cryptocurrency", "token"],
    "stock": ["equity", "ticker", "market"],
    "invoice": ["billing", "payment"],
    "bill": ["invoice", "billing"],
    "bills": ["invoice", "billing"],
    "billed": ["invoice", "billing"],
    "refund": ["chargeback", "reverse", "payment"],
    "meetings": ["calendar", "availability", "schedule"],
    "transcribe": ["speech", "audio", "text"],
    "screenshot": ["image", "vision"],
    "aqi": ["air", "quality", "pollution"],
    # action-verb bridges: natural-language verbs → tool-name action tokens.
    # "open a PR / raise an issue" all mean *create*. NOTE: deliberately omit
    # polysemous words like "file" ("on file", "the file") and "log" ("log
    # lines") — as verbs they mean create, but as nouns they wreck retrieval.
    "open": ["create", "new"],
    "raise": ["create", "open"],
    "launch": ["create", "start"],
    "kick": ["trigger", "start", "run"],
    "provision": ["create", "setup"],
    "deactivate": ["disable", "remove"],
    "offboard": ["deactivate", "remove", "disable"],
    "cancel": ["delete", "remove"],
    "ping": ["message", "notify", "send"],
    "dm": ["direct", "message", "send"],
}


def tokenize(text: str, drop_stop: bool = True) -> List[str]:
    toks = _TOKEN_RE.findall(text.lower())
    if drop_stop:
        toks = [t for t in toks if t not in _STOPWORDS]
    return toks


def expand(tokens: List[str]) -> List[str]:
    out = list(tokens)
    for t in tokens:
        out.extend(_SYNONYMS.get(t, []))
    return out


def term_freqs(tokens: List[str]) -> Dict[str, int]:
    tf: Dict[str, int] = {}
    for t in tokens:
        tf[t] = tf.get(t, 0) + 1
    return tf
