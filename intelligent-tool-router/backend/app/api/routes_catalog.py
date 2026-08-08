"""Catalog CRUD — list / add (guardrailed) / remove / update. Hot-swap: any
mutation re-indexes the live router with no restart."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import CATALOGS, active_catalog, get_router, reload_router
from app.api.schemas import ToolCreateRequest
from app.catalog.loader import _normalise_tool
from app.exceptions import RouterError
from app.router.guardrails.structural_validator import StructuralValidator

router = APIRouter(prefix="/api/v1", tags=["catalog"])


@router.get("/catalog/available")
def available_catalogs():
    """Named catalogs that can be hot-loaded, plus the active one."""
    return {"available": list(CATALOGS.keys()), "active": active_catalog()}


@router.post("/catalog/load")
def load_named_catalog(body: dict):
    """Hot-swap the live catalog (e.g. {"name": "crest"}) — no restart."""
    name = body.get("name", "")
    try:
        active = reload_router(name)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"unknown catalog '{name}'")
    from app.api.deps import get_router as _gr
    return {"status": "loaded", "active": active, "tool_count": _gr().catalog.count()}


@router.get("/catalog")
def list_catalog(
    q: str = Query(default="", description="filter by id/name/description"),
    cluster: str = Query(default=""),
    engine=Depends(get_router),
):
    tools = engine.catalog.tools
    if cluster:
        tools = [t for t in tools if t.get("cluster") == cluster]
    if q:
        ql = q.lower()
        tools = [t for t in tools
                 if ql in t["id"].lower() or ql in t.get("name", "").lower()
                 or ql in t.get("description", "").lower()]
    return {
        "tool_count": engine.catalog.count(),
        "returned": len(tools),
        "clusters": engine.catalog.clusters,
        "tools": tools,
    }


@router.post("/catalog", status_code=201)
def add_tool(req: ToolCreateRequest, engine=Depends(get_router)):
    validator = StructuralValidator(engine.catalog)
    result = validator.validate(req.tool)
    if not result.valid:
        raise HTTPException(status_code=422, detail={"error": result.reason,
                                                     "message": result.detail})
    try:
        engine.catalog.add_tool(_normalise_tool(req.tool))
        engine.reindex()
    except RouterError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    return {"status": "added", "tool_id": req.tool["id"],
            "tool_count": engine.catalog.count()}


@router.delete("/catalog/{tool_id}")
def remove_tool(tool_id: str, engine=Depends(get_router)):
    try:
        engine.catalog.remove_tool(tool_id)
        engine.reindex()
    except RouterError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))
    return {"status": "removed", "tool_id": tool_id, "tool_count": engine.catalog.count()}
