"""Token counting utilities.

We mirror the benchmark harness's estimator (``len(json)//4``) so our reported
token-savings numbers line up exactly with the official scorer. If ``tiktoken``
is installed we expose a more accurate count too, but the router never requires
it.
"""
from __future__ import annotations

import json
from typing import Any

try:  # optional, more accurate
    import tiktoken

    _ENC = tiktoken.get_encoding("cl100k_base")
except Exception:  # pragma: no cover - optional dependency
    _ENC = None


def harness_tokens(obj: Any) -> int:
    """Match run_benchmark.py: ~4 characters per token on serialized JSON."""
    return max(1, len(json.dumps(obj)) // 4)


def accurate_tokens(text: str) -> int:
    if _ENC is None:
        return max(1, len(text) // 4)
    return len(_ENC.encode(text))
