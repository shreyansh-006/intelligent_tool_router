"""Pydantic request/response schemas for the API boundary."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

# The tool-schema formats the router can serialize its selected subset into.
ALLOWED_FORMATS = {"native", "openai", "anthropic", "mcp", "langchain"}


class RouteRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=8000,
                       description="Natural-language user request")
    context: Optional[Dict[str, Any]] = None
    format: str = Field(
        "native",
        description="native | openai | anthropic | mcp | langchain — when not "
        "native, the response includes the selected tools serialized in that "
        "format under `tools`, ready to pass to a downstream LLM/agent.",
    )

    @field_validator("format")
    @classmethod
    def _known_format(cls, v: str) -> str:
        v = (v or "native").lower()
        if v not in ALLOWED_FORMATS:
            raise ValueError(
                f"unknown format {v!r}; expected one of {sorted(ALLOWED_FORMATS)}"
            )
        return v


class BatchRouteRequest(BaseModel):
    """Route many queries in one call — handy for test suites and evals."""

    queries: List[str] = Field(..., min_length=1, max_length=256,
                               description="1–256 natural-language queries")
    context: Optional[Dict[str, Any]] = None
    format: str = Field("native", description="see RouteRequest.format")

    @field_validator("format")
    @classmethod
    def _known_format(cls, v: str) -> str:
        return RouteRequest._known_format(v)

    @field_validator("queries")
    @classmethod
    def _non_empty(cls, v: List[str]) -> List[str]:
        cleaned = [q.strip() for q in v if q and q.strip()]
        if not cleaned:
            raise ValueError("queries must contain at least one non-empty string")
        return cleaned


class ValidateRequest(BaseModel):
    tool_schema: Dict[str, Any]


class ToolCreateRequest(BaseModel):
    tool: Dict[str, Any]


class BenchmarkRequest(BaseModel):
    categories: Optional[List[str]] = None


class HealthResponse(BaseModel):
    status: str
    catalog_tools: int
    embedder_backend: str
    llm_enabled: bool
    active_catalog: str = "enterprise"
