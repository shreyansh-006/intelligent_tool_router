"""AnthropicProvider — the Claude Messages API (direct, not via Bedrock).

Uses the official ``anthropic`` SDK: system + user split, prompt-caching on the
stable system prefix, usage-based token accounting.
"""
from __future__ import annotations

from typing import List, Tuple

from app.exceptions import LLMUnavailableError
from app.router.agents.providers.base import LLMProvider, Message


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self.model = settings.anthropic_model  # e.g. claude-haiku-4-5
        self._client = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        try:
            import anthropic  # type: ignore

            self._client = anthropic.Anthropic(
                api_key=self.settings.anthropic_api_key or None
            )
            return self._client
        except Exception as exc:
            raise LLMUnavailableError(str(exc))

    def _raw_complete(self, messages: List[Message], max_tokens: int) -> Tuple[str, int, int]:
        client = self._ensure_client()
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        convo = [{"role": m["role"], "content": m["content"]}
                 for m in messages if m["role"] in ("user", "assistant")]
        kwargs = {"model": self.model, "max_tokens": max_tokens, "messages": convo}
        if system:
            # cache the stable system prefix across repeated routing prompts
            kwargs["system"] = [{"type": "text", "text": system,
                                 "cache_control": {"type": "ephemeral"}}]
        resp = client.messages.create(**kwargs)
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        usage = getattr(resp, "usage", None)
        pt = getattr(usage, "input_tokens", 0) if usage else 0
        ct = getattr(usage, "output_tokens", 0) if usage else 0
        return text, pt, ct
