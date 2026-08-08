"""Shared fixtures — catalog, cases, guardrail fixtures, router engine."""
from __future__ import annotations

import copy
import glob
import json
import os
import sys

import pytest

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

DATA = os.path.join(BACKEND, "data")


@pytest.fixture(scope="session")
def catalog_raw():
    with open(os.path.join(DATA, "tools_catalog.json")) as f:
        data = json.load(f)
    assert len(data["tools"]) > 0
    return data


@pytest.fixture()
def catalog(catalog_raw):
    from app.catalog.loader import Catalog
    return Catalog(copy.deepcopy(catalog_raw))


@pytest.fixture()
def engine(catalog):
    from app.router.core import ToolRouter
    return ToolRouter(catalog)


@pytest.fixture(scope="session")
def cases():
    out = []
    for path in sorted(glob.glob(os.path.join(DATA, "test_cases", "*.json"))):
        name = os.path.basename(path)
        if name.startswith("_") or name == "catalog_mutations.json":
            continue
        out.extend(json.load(open(path)).get("cases", []))
    return out


@pytest.fixture(scope="session")
def guardrail_fixtures():
    with open(os.path.join(DATA, "submissions.json")) as f:
        return json.load(f)


@pytest.fixture()
def route(engine):
    def _route(query, context=None):
        return engine.route(query, context)
    return _route
