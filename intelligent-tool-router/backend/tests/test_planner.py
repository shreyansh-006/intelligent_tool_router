"""G-3b/3c/3d: chaining data-flow, repeat counts, parallel groups."""


def _plan(engine, query):
    return engine.route(query).plan


def test_chain_order_and_dataflow(engine):
    plan = _plan(engine, "Pull last quarter's revenue and email the chart to finance@corp.com")
    ids = [s.tool_id for s in plan.steps]
    assert ids == ["fin.get_revenue_report", "bi.generate_chart",
                   "comm.send_email_with_attachment"]
    # each later step depends on the earlier phase and maps its input
    assert plan.steps[1].depends_on == [0]
    assert plan.steps[2].depends_on == [0, 1]
    assert "step_" in str(plan.steps[2].input_mapping)


def test_email_first_still_ordered_last(engine):
    # 'email' appears early in the sentence but must run last (causal phase)
    plan = _plan(engine, "Email the revenue chart to finance@corp.com after pulling revenue")
    assert plan.steps[-1].tool_id == "comm.send_email_with_attachment"


def test_repeat_count_restart(engine):
    plan = _plan(engine, "Restart the auth, billing, and gateway services in staging")
    steps = [s for s in plan.steps if s.tool_id == "it.restart_service"]
    assert len(steps) == 3


def test_repeat_count_email(engine):
    plan = _plan(engine, "Send the handoff note to Dana, Omar, and Lin — separate individual emails")
    steps = [s for s in plan.steps if s.tool_id == "comm.send_email"]
    assert len(steps) == 3


def test_parallel_group_for_repeats(engine):
    plan = _plan(engine, "Restart the auth, billing, and gateway services in staging")
    # 3 independent restarts share one parallel group
    assert [0, 1, 2] in plan.parallel_groups
