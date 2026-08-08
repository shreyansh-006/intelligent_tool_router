"""Provider-agnostic LLM layer — select a backend by config.

    LLM_PROVIDER=null      # deterministic-only (default behavior when disabled)
    LLM_PROVIDER=bedrock   # AWS Bedrock (the hackathon $15 key)
    LLM_PROVIDER=anthropic # Claude Messages API (direct)
    LLM_PROVIDER=openai    # OpenAI GPT
    LLM_PROVIDER=gemini    # Google Gemini
    LLM_PROVIDER=gateway   # generic OpenAI-compatible proxy (internal gateway)

Any provider degrades gracefully: on missing SDK/creds/network it raises
``LLMUnavailableError`` and the deterministic router result stands.
"""
from __future__ import annotations

from app.router.agents.providers.base import LLMProvider, LLMResponse

_REGISTRY = {}


def _registry():
    if _REGISTRY:
        return _REGISTRY
    from app.router.agents.providers.anthropic_api import AnthropicProvider
    from app.router.agents.providers.bedrock import BedrockProvider
    from app.router.agents.providers.gateway import GatewayProvider
    from app.router.agents.providers.gemini import GeminiProvider
    from app.router.agents.providers.null import NullProvider
    from app.router.agents.providers.openai_api import OpenAIProvider

    _REGISTRY.update({
        "null": NullProvider,
        "bedrock": BedrockProvider,
        "anthropic": AnthropicProvider,
        "openai": OpenAIProvider,
        "gemini": GeminiProvider,
        "gateway": GatewayProvider,
    })
    return _REGISTRY


def get_provider(settings) -> LLMProvider:
    """Factory: return the configured provider. Falls back to Null when the LLM
    is disabled or the provider name is unknown."""
    if not getattr(settings, "enable_llm", False):
        return _registry()["null"](settings)
    name = (getattr(settings, "llm_provider", "null") or "null").lower()
    cls = _registry().get(name, _registry()["null"])
    return cls(settings)


__all__ = ["get_provider", "LLMProvider", "LLMResponse"]
