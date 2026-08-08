"""Guardrail validation, benchmark, metrics, health endpoints."""
from __future__ import annotations

import glob
import json
import os
from functools import lru_cache

from fastapi import APIRouter, Depends

from app.api.deps import get_router
from app.api.schemas import BenchmarkRequest, HealthResponse, ValidateRequest
from app.config import DATA_DIR
from app.router.guardrails.semantic_validator import SemanticValidator
from app.router.guardrails.structural_validator import StructuralValidator

router = APIRouter(prefix="/api/v1", tags=["ops"])


@router.post("/validate")
def validate_tool(req: ValidateRequest, engine=Depends(get_router)):
    structural = StructuralValidator(engine.catalog).validate(req.tool_schema)
    semantic = None
    if structural.valid:
        sem = SemanticValidator(engine.catalog).check(req.tool_schema)
        semantic = {"acceptable": sem.acceptable, "reason": sem.reason,
                    "overlaps": sem.overlaps}
    return {
        "valid": structural.valid,
        "verdict": structural.verdict,
        "reason": structural.reason,
        "detail": structural.detail,
        "semantic": semantic,
    }


@router.get("/health", response_model=HealthResponse)
def health(engine=Depends(get_router)):
    from app.api.deps import active_catalog

    return HealthResponse(
        status="ok",
        catalog_tools=engine.catalog.count(),
        embedder_backend=getattr(engine.retriever.embedder, "backend", "unknown"),
        llm_enabled=engine.settings.enable_llm,
        active_catalog=active_catalog(),
    )


@router.get("/metrics")
def metrics(engine=Depends(get_router)):
    return {
        "catalog_tools": engine.catalog.count(),
        "clusters": len(engine.catalog.clusters),
        "near_duplicate_groups": len(engine.catalog.near_duplicate_groups),
        "version_families": len(engine.catalog.version_families),
        "full_catalog_tokens": engine.catalog.full_catalog_tokens(),
        "cache_hit_rate": round(engine.cache.hit_rate, 3),
        "llm_calls_made": engine.llm.calls_made,
    }


@lru_cache
def _benchmark_engine():
    """Dedicated engine bound to the ENTERPRISE catalog. The 29 scored cases are
    defined against that catalog's tool ids, so the benchmark must always run
    against it — independent of whichever catalog the UI has loaded."""
    from app.catalog.loader import load_catalog
    from app.router.core import ToolRouter

    return ToolRouter(load_catalog(str(DATA_DIR / "tools_catalog.json")))


@router.post("/benchmark")
def benchmark(req: BenchmarkRequest):
    """Run the scored 29-case suite and return accuracy + token savings.

    Always scored against the enterprise catalog the suite belongs to (not the
    catalog currently loaded in the UI)."""
    engine = _benchmark_engine()
    tests_dir = DATA_DIR / "test_cases"
    cases = []
    for path in sorted(glob.glob(str(tests_dir / "*.json"))):
        name = os.path.basename(path)
        if name.startswith("_") or name == "catalog_mutations.json":
            continue
        cases.extend(json.load(open(path)).get("cases", []))
    if req.categories:
        cases = [c for c in cases if c["category"] in req.categories]

    from app.utils.token_counter import harness_tokens

    full = harness_tokens(engine.catalog.tools)
    passed = 0
    per_cat = {}
    routed = []
    details = []
    for case in cases:
        resp = engine.route(case["query"], case.get("context"))
        result = resp.to_harness_dict()
        ok, reasons = _check(case, result)
        passed += ok
        cat = case["category"]
        per_cat.setdefault(cat, [0, 0])
        per_cat[cat][0] += ok
        per_cat[cat][1] += 1
        cost = harness_tokens([engine.catalog.get(t) for t in result["selected_tools"]
                               if engine.catalog.get(t)])
        routed.append(cost)
        details.append({"id": case["id"], "category": cat, "passed": bool(ok),
                        "selected": result["selected_tools"], "reasons": reasons})
    n = len(cases) or 1
    avg = sum(routed) / n
    return {
        "cases": len(cases),
        "passed": passed,
        "accuracy": round(passed / n, 4),
        "token_savings": round(1 - avg / full, 4),
        "avg_routed_tokens": round(avg, 1),
        "full_catalog_tokens": full,
        "per_category": {k: {"passed": v[0], "total": v[1]} for k, v in per_cat.items()},
        "details": details,
    }


# scoring mirrors run_benchmark.check
def _is_subsequence(needed, actual):
    it = iter(actual)
    return all(item in it for item in needed)


def _check(case, result):
    exp = case["expected"]
    picked = set(result.get("selected_tools", []))
    plan = list(result.get("plan", []))
    reasons = []
    if exp["should_clarify"]:
        if not result.get("clarify"):
            reasons.append("should clarify")
        return (len(reasons) == 0), reasons
    for r in exp["tools_required"]:
        if r["tool_id"] not in picked:
            reasons.append(f"missing {r['tool_id']}")
    if "*" in exp["forbidden"]:
        if picked:
            reasons.append("expected no tools")
    else:
        bad = picked & set(exp["forbidden"])
        if bad:
            reasons.append(f"forbidden {sorted(bad)}")
    for group in exp["allow_any_of"]:
        if len(picked & set(group)) != 1:
            reasons.append(f"pick exactly 1 of {group}")
    if exp["order"] and not _is_subsequence(exp["order"], plan):
        reasons.append("wrong order")
    for r in exp["tools_required"]:
        n = plan.count(r["tool_id"]) or (1 if (not plan and r["tool_id"] in picked) else 0)
        if r["min_calls"] > 1 and not (r["min_calls"] <= n <= r["max_calls"]):
            reasons.append(f"{r['tool_id']} x{n}")
    return (len(reasons) == 0), reasons
