"""Custom exception hierarchy — never leak raw tracebacks to the API."""
from __future__ import annotations


class RouterError(Exception):
    """Base class for all router errors."""

    status_code = 500
    code = "router_error"


class CatalogError(RouterError):
    status_code = 400
    code = "catalog_error"


class ToolNotFoundError(CatalogError):
    status_code = 404
    code = "tool_not_found"


class DuplicateToolError(CatalogError):
    status_code = 409
    code = "duplicate_tool"


class ValidationError(RouterError):
    status_code = 422
    code = "validation_error"


class LLMUnavailableError(RouterError):
    """Raised internally when Bedrock is unreachable — always caught and the
    engine degrades to deterministic routing."""

    status_code = 503
    code = "llm_unavailable"
