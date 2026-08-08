"""Back-compat shim.

The LLM layer is now provider-agnostic (see ``app.router.agents.providers``).
``BedrockClient`` is retained as an alias of ``BedrockProvider`` so any existing
imports keep working; new code should use ``get_provider(settings)``.
"""
from __future__ import annotations

from app.router.agents.providers import get_provider  # noqa: F401
from app.router.agents.providers.bedrock import BedrockProvider as BedrockClient  # noqa: F401

__all__ = ["BedrockClient", "get_provider"]
