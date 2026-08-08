"""Agent 5: PLANNER — execution ordering, repeat counts, parallel groups.

Ordering is by *causal phase* (data → transform/standalone → deliver) and then
by position in the query, so a chain like get_revenue → generate_chart →
send_email is ordered correctly even when the send verb appears early in the
sentence. Independent tools sharing a phase are grouped for parallel execution;
a step depends on every step in a strictly-earlier phase (that is the data-flow
edge output→input).
"""
from __future__ import annotations

from typing import Dict, List

from app.models import ExecutionPlan, PlanStep
from app.router.agents.reasoner import Pick

_LATENCY = {"data_source": 800, "transform": 600, "standalone": 500, "deliver": 300}


class Planner:
    def __init__(self, catalog) -> None:
        self.catalog = catalog

    def plan(self, picks: List[Pick]) -> ExecutionPlan:
        if not picks:
            return ExecutionPlan()

        # The coarse 3-phase causal bucket (data_source < transform/standalone <
        # deliver) is tuned for the short, tuned enterprise chains (e.g. a "send
        # the chart" verb mentioned early in the sentence still needs to run
        # last). It over-generalizes on long procedural workflows — any tool
        # whose name happens to start with get_/find_/lookup_ (data_source) gets
        # hoisted to the very front even when the query narrates it mid-sequence
        # (e.g. "enrich the lead, THEN score it" — score_* often reads as
        # data_source too). On the generic_semantic profile the decomposition
        # already walks the query clause-by-clause in order, so that order IS
        # the causal order — trust it verbatim instead of re-bucketing by role.
        if self.catalog.raw.get("routing_profile") == "generic_semantic":
            ordered = sorted(picks, key=lambda p: p.position)
        else:
            ordered = sorted(picks, key=lambda p: (p.phase, p.position))

        # 1. expand repeats into concrete steps, remembering each step's phase
        steps: List[PlanStep] = []
        phase_of_step: Dict[int, int] = {}
        role_of_step: Dict[int, str] = {}
        n = 0
        for pick in ordered:
            for _ in range(max(1, pick.repeat)):
                steps.append(PlanStep(step_number=n, tool_id=pick.tool_id))
                phase_of_step[n] = pick.phase
                role_of_step[n] = pick.role
                n += 1

        # 2. group steps by phase
        by_phase: Dict[int, List[int]] = {}
        for sn, ph in phase_of_step.items():
            by_phase.setdefault(ph, []).append(sn)
        phases_sorted = sorted(by_phase)

        # 3. dependencies + data-flow: each step depends on all earlier-phase steps
        data_flow: Dict[int, List[int]] = {s.step_number: [] for s in steps}
        for idx, ph in enumerate(phases_sorted):
            earlier = [sn for p in phases_sorted[:idx] for sn in by_phase[p]]
            for sn in by_phase[ph]:
                steps[sn].depends_on = list(earlier)
                if earlier:
                    steps[sn].input_mapping = {"input": f"step_{earlier[-1]}.output"}
                for e in earlier:
                    data_flow[e].append(sn)

        # 4. parallel groups: one group per phase (steps in a phase are independent)
        parallel_groups = [sorted(by_phase[ph]) for ph in phases_sorted]

        # 5. latency estimate: phases run sequentially, steps within a phase parallel
        latency = 0
        for ph in phases_sorted:
            latency += max(
                (_LATENCY.get(role_of_step[sn], 500) for sn in by_phase[ph]),
                default=0,
            )

        return ExecutionPlan(
            steps=steps,
            parallel_groups=parallel_groups,
            estimated_latency_ms=latency,
            data_flow_graph=data_flow,
        )
