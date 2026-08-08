"""G-MEGA: 150+ tool multi-domain catalog — scale + hybrid-retrieval accuracy.

Locks in the labeled recall/precision on the large generic-semantic catalog and
the near-duplicate disambiguations the strengthened hybrid search resolves.
"""
from __future__ import annotations

import json
import os

import pytest

from tool_router import ToolRouter

DATA = os.path.join(os.path.dirname(__file__), "..", "data")


@pytest.fixture(scope="module")
def router():
    return ToolRouter.from_catalog_file(os.path.join(DATA, "mega_tools_catalog.json"))


@pytest.fixture(scope="module")
def cases():
    return json.load(open(os.path.join(DATA, "mega_test_cases.json")))["cases"]


def test_catalog_is_large(router):
    assert router.tool_count >= 150
    assert router.catalog.raw.get("routing_profile") == "generic_semantic"


def test_labeled_recall_and_precision(router, cases):
    total_req = hit = exact = 0
    for c in cases:
        ids = set(router.route(c["query"]).tool_ids)
        req = c.get("must_include", [])
        exc = c.get("must_exclude", [])
        any_of = c.get("any_of", [])
        present = [t for t in req if t in ids]
        total_req += len(req) + len(any_of)
        hit += len(present) + sum(1 for g in any_of if set(g) & ids)
        ok = (len(present) == len(req)
              and all(set(g) & ids for g in any_of)
              and not any(t in ids for t in exc))
        exact += ok
    recall = hit / total_req
    assert recall >= 0.97, f"recall regressed to {recall:.1%}"
    assert exact >= 29, f"only {exact}/{len(cases)} exact"


@pytest.mark.parametrize("query,expect,forbid", [
    ("open a GitHub PR from release into main",
     "developer.github_create_pull_request", "developer.github_merge_pull_request"),
    ("merge pull request #245 into main",
     "developer.github_merge_pull_request", "developer.github_create_pull_request"),
    ("open a Jira task to follow up",
     "project.jira_create_issue_v2", "project.jira_search_issues"),
    ("search Jira for open bugs assigned to me",
     "project.jira_search_issues", "project.jira_create_issue_v2"),
])
def test_near_duplicate_disambiguation(router, query, expect, forbid):
    ids = router.route(query).tool_ids
    assert expect in ids
    assert forbid not in ids


def test_version_family_prefers_current(router):
    # deprecated v1 must never be selected over the current v2
    ids = router.route("file a Jira bug for the checkout crash").tool_ids
    assert "project.jira_create_issue_v2" in ids
    assert "project.jira_create_issue" not in ids
