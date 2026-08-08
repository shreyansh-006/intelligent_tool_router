"""Structured JSON logging with correlation IDs.

Uses ``structlog`` when available, otherwise falls back to stdlib logging so the
core engine keeps its zero-dependency guarantee.
"""
from __future__ import annotations

import logging
import sys

try:
    import structlog

    _HAS_STRUCTLOG = True
except Exception:  # pragma: no cover
    _HAS_STRUCTLOG = False


def configure(level: str = "INFO") -> None:
    if _HAS_STRUCTLOG:
        structlog.configure(
            processors=[
                structlog.processors.add_log_level,
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.processors.JSONRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(
                getattr(logging, level.upper(), logging.INFO)
            ),
        )
    else:
        logging.basicConfig(
            level=getattr(logging, level.upper(), logging.INFO),
            stream=sys.stdout,
            format='{"level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
        )


def get_logger(name: str = "router"):
    if _HAS_STRUCTLOG:
        return structlog.get_logger(name)
    return logging.getLogger(name)
