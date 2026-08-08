"""Request-logging + error-handling middleware.

Never leaks tracebacks: known ``RouterError`` subclasses map to their status
code + error code; anything else becomes a generic 500 with a correlation id.
"""
from __future__ import annotations

import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse

from app.exceptions import RouterError
from app.utils.logger import get_logger

log = get_logger("api")


def _log(level: str, event: str, **fields) -> None:
    """Logger-agnostic emit: works with both structlog (kwargs) and the stdlib
    fallback logger (which rejects arbitrary kwargs). Formats a single line."""
    fn = getattr(log, level, None)
    if fn is None:
        return
    try:  # structlog path — accepts keyword fields
        fn(event, **fields)
    except TypeError:  # stdlib logging.Logger — format into the message
        extra = " ".join(f"{k}={v}" for k, v in fields.items())
        fn(f"{event} {extra}".strip())


async def logging_and_errors(request: Request, call_next):
    correlation_id = request.headers.get("x-correlation-id", str(uuid.uuid4())[:8])
    start = time.time()
    try:
        response = await call_next(request)
    except RouterError as exc:
        _log("warning", "router_error", code=exc.code, correlation_id=correlation_id)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.code, "message": str(exc), "correlation_id": correlation_id},
        )
    except Exception as exc:  # pragma: no cover - safety net
        _log("error", "unhandled_error", error=str(exc), correlation_id=correlation_id)
        return JSONResponse(
            status_code=500,
            content={"error": "internal_error", "message": "unexpected error",
                     "correlation_id": correlation_id},
        )
    latency_ms = round((time.time() - start) * 1000, 1)
    _log("info", "request", path=request.url.path, status=response.status_code,
         latency_ms=latency_ms, correlation_id=correlation_id)
    response.headers["x-correlation-id"] = correlation_id
    response.headers["x-latency-ms"] = str(latency_ms)
    return response
