"""Phase 9 — production hardening: logger, cache key, profile auto-select, caps."""
from __future__ import annotations

import logging
import os

from app.api.middleware import _log
from app.catalog.loader import Catalog, load_catalog
from app.router.core import ToolRouter

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "tools_catalog.json")


def test_stdlib_logger_no_crash():
    """The stdlib fallback logger must not raise on structured kwargs."""
    import app.api.middleware as mw

    orig = mw.log
    mw.log = logging.getLogger("test-fallback")  # stdlib logger (rejects kwargs)
    try:
        _log("error", "unhandled_error", error="boom", correlation_id="abcd1234")
        _log("info", "request", path="/x", status=200, latency_ms=1.2)
    finally:
        mw.log = orig


def test_cache_key_is_order_independent():
    k1 = ToolRouter._cache_key("q", {"a": 1, "b": 2})
    k2 = ToolRouter._cache_key("q", {"b": 2, "a": 1})
    assert k1 == k2
    assert ToolRouter._cache_key("q", None) != ToolRouter._cache_key("other", None)


def test_enterprise_catalog_keeps_rules_profile():
    cat = load_catalog(DATA)
    assert cat.raw["routing_profile"] == "enterprise_rules"


def test_unknown_catalog_defaults_to_generic():
    raw = {"tools": [
        {"id": "acme.do_thing", "name": "do_thing", "description": "does a thing",
         "cluster": "acme"},
    ]}
    cat = Catalog(raw)
    assert cat.raw["routing_profile"] == "generic_semantic"


def test_explicit_profile_respected():
    raw = {"routing_profile": "generic_semantic", "tools": [
        {"id": "fin.get_revenue_report", "name": "x", "description": "d", "cluster": "finance"},
    ]}
    cat = Catalog(raw)
    # explicit setting wins even though the fingerprint tool is present
    assert cat.raw["routing_profile"] == "generic_semantic"
