"""GeminiProvider — Google Gemini via google-generativeai."""
from __future__ import annotations

from typing import List, Tuple

from app.exceptions import LLMUnavailableError
from app.router.agents.providers.base import LLMProvider, Message


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self.model = settings.gemini_model
        self._model = None

    def _ensure_client(self):
        if self._model is not None:
            return self._model
        try:
            import google.generativeai as genai  # type: ignore

            genai.configure(api_key=self.settings.google_api_key or None)
            self._model = genai.GenerativeModel(self.model)
            return self._model
        except Exception as exc:
            raise LLMUnavailableError(str(exc))

    def _raw_complete(self, messages: List[Message], max_tokens: int) -> Tuple[str, int, int]:
        model = self._ensure_client()
        # Gemini has no separate system role in the simple API; prepend it.
        prompt = "\n\n".join(
            (m["content"] if m["role"] != "system" else f"System: {m['content']}")
            for m in messages
        )
        resp = model.generate_content(
            prompt, generation_config={"max_output_tokens": max_tokens}
        )
        text = getattr(resp, "text", "") or ""
        usage = getattr(resp, "usage_metadata", None)
        pt = getattr(usage, "prompt_token_count", 0) if usage else 0
        ct = getattr(usage, "candidates_token_count", 0) if usage else 0
        return text, pt, ct
