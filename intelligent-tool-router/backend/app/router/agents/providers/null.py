"""NullProvider — the deterministic-only default. Never calls any LLM."""
from __future__ import annotations

from typing import List, Tuple

from app.exceptions import LLMUnavailableError
from app.router.agents.providers.base import LLMProvider, Message


class NullProvider(LLMProvider):
    name = "null"

    def _raw_complete(self, messages: List[Message], max_tokens: int) -> Tuple[str, int, int]:
        raise LLMUnavailableError("null provider: LLM disabled")
