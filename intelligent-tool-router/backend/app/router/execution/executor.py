"""Executor — runs an ExecutionPlan (Retrieve → Plan → EXECUTE → Final Response).

Completes the workflow the problem describes. Respects the plan's causal phases
(``parallel_groups``), runs independent steps within a phase concurrently, wires
each step's upstream outputs via ``depends_on``, honours repeat counts (already
expanded into steps by the planner), and retries a failing step before falling
back. Execution is simulated and every result is labeled (see handlers.py).
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

from app.router.execution.handlers import Handler, resolve_handler
from app.router.execution.response_generator import ResponseGenerator


def _run_step(catalog, step, upstream_outputs: List[Dict[str, Any]],
              context: Dict[str, Any], max_retries: int,
              handlers: Optional[Dict[str, Handler]]) -> Dict[str, Any]:
    tool = catalog.get(step.tool_id) or {"id": step.tool_id, "name": step.tool_id}
    handler = (handlers or {}).get(step.tool_id) or resolve_handler(tool)
    force_fail = set(context.get("_force_fail", []))
    attempts = 0
    last_error = None
    while attempts <= max_retries:
        attempts += 1
        try:
            if step.tool_id in force_fail:
                raise RuntimeError("forced failure (test)")
            output = handler(tool, context.get("params", {}), upstream_outputs)
            return {
                "step_number": step.step_number,
                "tool_id": step.tool_id,
                "status": "ok",
                "attempts": attempts,
                "simulated": bool(output.get("simulated", True)),
                "output": output,
            }
        except Exception as exc:  # retry, then fall back gracefully
            last_error = str(exc)
            time.sleep(0)  # yield; keeps deterministic ordering in tests
    return {
        "step_number": step.step_number,
        "tool_id": step.tool_id,
        "status": "failed",
        "attempts": attempts,
        "fallback": True,
        "simulated": True,
        "error": last_error,
        "output": {"simulated": True, "status": "fallback after retries", "error": last_error},
    }


def execute_plan(catalog, response, context: Optional[Dict[str, Any]] = None,
                 max_retries: int = 2, handlers: Optional[Dict[str, Handler]] = None
                 ) -> Dict[str, Any]:
    """Execute the plan on a RouteResponse. Returns step outputs + a final response."""
    context = dict(context or {})
    plan = response.plan
    rg = ResponseGenerator()

    if response.clarify:
        return {"executed": 0, "steps": [], "final_response": response.clarify_question
                or "Could you clarify your request?", "clarify": True}
    if response.out_of_scope or not plan.steps:
        return {"executed": 0, "steps": [], "final_response": rg.empty(response), "clarify": False}

    outputs_by_step: Dict[int, Dict[str, Any]] = {}
    results: List[Dict[str, Any]] = []
    groups = plan.parallel_groups or [[s.step_number for s in plan.steps]]
    step_by_num = {s.step_number: s for s in plan.steps}
    t0 = time.time()

    for group in groups:
        group_steps = [step_by_num[sn] for sn in group if sn in step_by_num]
        def _do(step):
            upstream = [outputs_by_step[d] for d in step.depends_on if d in outputs_by_step]
            return _run_step(catalog, step, upstream, context, max_retries, handlers)
        if len(group_steps) > 1:
            with ThreadPoolExecutor(max_workers=len(group_steps)) as pool:
                group_results = list(pool.map(_do, group_steps))
        else:
            group_results = [_do(s) for s in group_steps]
        for r in sorted(group_results, key=lambda x: x["step_number"]):
            outputs_by_step[r["step_number"]] = r
            results.append(r)

    elapsed = round((time.time() - t0) * 1000, 1)
    simulated_count = sum(1 for r in results if r.get("simulated"))
    return {
        "executed": len(results),
        "simulated_count": simulated_count,
        "all_simulated": simulated_count == len(results),
        "latency_ms": elapsed,
        "steps": results,
        "final_response": rg.summarize(response, results),
        "clarify": False,
    }
