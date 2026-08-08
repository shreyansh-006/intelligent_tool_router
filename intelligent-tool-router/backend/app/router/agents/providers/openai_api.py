"""OpenAIProvider — OpenAI Chat Completions (GPT family)."""
from __future__ import annotations

from typing import List, Tuple

from app.exceptions import LLMUnavailableError
from app.router.agents.providers.base import LLMProvider, Message


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self.model = settings.openai_model
        self._client = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        try:
            import openai  # type: ignore

            self._client = openai.OpenAI(api_key=self.settings.openai_api_key or None)
            return self._client
        except Exception as exc:
            raise LLMUnavailableError(str(exc))

    def _raw_complete(self, messages: List[Message], max_tokens: int) -> Tuple[str, int, int]:
        client = self._ensure_client()
        resp = client.chat.completions.create(
            model=self.model,
            max_tokens=max_tokens,
            messages=[{"role": m["role"], "content": m["content"]} for m in messages],
        )
        text = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)
        pt = getattr(usage, "prompt_tokens", 0) if usage else 0
        ct = getattr(usage, "completion_tokens", 0) if usage else 0
        return text, pt, ct
