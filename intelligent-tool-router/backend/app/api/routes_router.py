"""POST /api/v1/route (+ /route/batch) — the main routing endpoints."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends

from app.api.deps import get_router
from app.api.schemas import BatchRouteRequest, RouteRequest

router = APIRouter(prefix="/api/v1", tags=["routing"])


def _route_one(
    engine,
    query: str,
    context: Optional[Dict[str, Any]],
    fmt: str,
    execute: bool,
) -> Dict[str, Any]:
    """Route a single query and shape the API response.

    Shared by ``/route`` and ``/route/batch`` so both paths behave identically.
    ``fmt`` is already validated/normalised by the request schema.
    """
    resp = engine.route(query, context)
    out = resp.to_api_dict()
    if fmt != "native":
        from app.adapters import exporters

        tool_ids = [t["tool_id"] for t in out["selected_tools"]]
        out["tools"] = exporters.export(tool_ids, engine.catalog, fmt)
        out["format"] = fmt
    if execute:
        from app.router.execution import execute_plan

        out["execution"] = execute_plan(engine.catalog, resp)
    return out


@router.post("/route")
def route(req: RouteRequest, execute: bool = False, engine=Depends(get_router)):
    """Route a query. With ``?execute=true``, also run the plan and return step
    outputs + a final natural-language response (execution is simulated —
    see the README). ``execute=false`` (default) preserves the routing-only
    response exactly."""
    return _route_one(engine, req.query, req.context, req.format, execute)


@router.post("/route/batch")
def route_batch(req: BatchRouteRequest, execute: bool = False, engine=Depends(get_router)):
    """Route many queries in one request. Returns ``{count, results: [...]}``
    where each result is the same shape as ``/route``. Useful for evals and
    regression tests: one round-trip, one loaded catalog, N decisions."""
    results = [
        _route_one(engine, q, req.context, req.format, execute) for q in req.queries
    ]
    return {"count": len(results), "results": results}
