"""LLMProvider — the provider-agnostic contract ("any LLM").

Every backend (Bedrock, Anthropic, OpenAI, Gemini, Null) implements one small
method — ``_raw_complete(messages, max_tokens) -> (text, in_tokens, out_tokens)``
— and inherits caching, token/cost accounting, JSON parsing with a single
repair-retry, and the graceful-degradation contract (any failure raises
``LLMUnavailableError``, which the orchestrator catches to keep the deterministic
result). Pure stdlib.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from app.exceptions import LLMUnavailableError
from app.utils.cache import TTLCache

Message = Dict[str, str]  # {"role": "system"|"user"|"assistant", "content": str}

# USD per 1M tokens (input, output). Used for cost accounting only.
PRICING: Dict[str, Tuple[float, float]] = {
    "claude-haiku-4-5": (1.0, 5.0),
    "claude-sonnet-5": (3.0, 15.0),
    "claude-opus-4-8": (5.0, 25.0),
    "anthropic.claude-3-haiku-20240307-v1:0": (0.25, 1.25),
    "anthropic.claude-haiku-4-5": (1.0, 5.0),
    "gpt-4.1-mini": (0.4, 1.6),
    "gemini-1.5-flash": (0.075, 0.30),
}


@dataclass
class LLMResponse:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    model: str = ""
    raw: object = field(default=None, repr=False)


class LLMProvider:
    """Base class. Subclasses set ``name``/``model`` and implement ``_raw_complete``."""

    name = "base"

    def __init__(self, settings) -> None:
        self.settings = settings
        self.model = getattr(settings, "llm_model", "")
        self.calls_made = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_cost_usd = 0.0
        self.cache = TTLCache(
            max_size=getattr(settings, "llm_cache_max_size", 1000),
            ttl_seconds=getattr(settings, "llm_cache_ttl", 3600),
        )

    # ------ subclass hook ------------------------------------------------ #
    def _raw_complete(self, messages: List[Message], max_tokens: int) -> Tuple[str, int, int]:
        raise NotImplementedError

    # ------ shared machinery --------------------------------------------- #
    def _price(self, prompt_tokens: int, completion_tokens: int) -> float:
        pin, pout = PRICING.get(self.model, (0.0, 0.0))
        return (prompt_tokens * pin + completion_tokens * pout) / 1_000_000.0

    def complete(self, messages: List[Message], max_tokens: int = 800) -> LLMResponse:
        if not getattr(self.settings, "enable_llm", False):
            raise LLMUnavailableError("LLM disabled (ENABLE_LLM=false)")
        key = f"{self.name}:{self.model}:{json.dumps(messages, sort_keys=True)}:{max_tokens}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        try:
            text, pt, ct = self._raw_complete(messages, max_tokens)
        except LLMUnavailableError:
            raise
        except Exception as exc:  # normalize any backend error
            raise LLMUnavailableError(f"{self.name}: {exc}")
        self.calls_made += 1
        self.total_prompt_tokens += pt
        self.total_completion_tokens += ct
        cost = self._price(pt, ct)
        self.total_cost_usd += cost
        resp = LLMResponse(text=text, prompt_tokens=pt, completion_tokens=ct,
                           cost_usd=cost, model=self.model)
        self.cache.set(key, resp)
        return resp

    def invoke(self, prompt: str, max_tokens: int = 800) -> str:
        """Single-user-message convenience wrapper."""
        return self.complete([{"role": "user", "content": prompt}], max_tokens).text

    # -- JSON helpers ----------------------------------------------------- #
    @staticmethod
    def _slice_json(raw: str) -> Optional[dict]:
        try:
            start, end = raw.find("{"), raw.rfind("}")
            if start < 0 or end < 0:
                return None
            return json.loads(raw[start:end + 1])
        except Exception:
            return None

    def complete_json(self, prompt: str, schema: Optional[dict] = None) -> Optional[dict]:
        """Return parsed JSON, with one repair-retry, then brace-slice fallback."""
        try:
            raw = self.invoke(prompt)
        except LLMUnavailableError:
            return None
        data = self._slice_json(raw)
        if data is not None:
            return data
        # one repair retry: ask for strict JSON only
        try:
            repaired = self.complete(
                [{"role": "user", "content": prompt},
                 {"role": "assistant", "content": raw[:500]},
                 {"role": "user", "content": "Return ONLY valid JSON. No prose."}],
                max_tokens=800,
            ).text
        except LLMUnavailableError:
            return None
        return self._slice_json(repaired)

    def try_json(self, prompt: str) -> Optional[dict]:
        """Back-compat name used by the orchestrator; never raises."""
        return self.complete_json(prompt)
