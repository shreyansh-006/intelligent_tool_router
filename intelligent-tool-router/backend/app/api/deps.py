"""Dependency injection — a single shared router that can hot-swap catalogs.

The router is a process-global singleton (not lru_cache) so the running server
can switch between the enterprise (64-tool) and CREST (53-tool) catalogs live
for demos, without a restart.
"""
from __future__ import annotations

import os
from functools import lru_cache

from app.catalog.loader import load_catalog
from app.config import DATA_DIR, get_settings
from app.router.core import ToolRouter

# Named catalogs available to the /catalog/load endpoint
CATALOGS = {
    "enterprise": str(DATA_DIR / "tools_catalog.json"),
    "crest": str(DATA_DIR / "crest_tool_catalog.json"),
    "productivity": str(DATA_DIR / "productivity_tools_catalog.json"),
    "mega": str(DATA_DIR / "mega_tools_catalog.json"),
}

_router: ToolRouter | None = None
_active_catalog: str = "enterprise"


@lru_cache
def get_settings_cached():
    return get_settings()


def _build(path: str) -> ToolRouter:
    return ToolRouter(load_catalog(path), get_settings_cached())


def get_router() -> ToolRouter:
    global _router
    if _router is None:
        settings = get_settings_cached()
        # honor CATALOG_PATH if it points somewhere specific, else default catalog
        path = settings.catalog_path
        _router = _build(path)
    return _router


def reload_router(name_or_path: str) -> str:
    """Swap the live catalog. Accepts a named catalog or a file path."""
    global _router, _active_catalog
    path = CATALOGS.get(name_or_path, name_or_path)
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    _router = _build(path)
    _active_catalog = name_or_path if name_or_path in CATALOGS else os.path.basename(path)
    return _active_catalog


def active_catalog() -> str:
    return _active_catalog


def get_catalog():
    return get_router().catalog
