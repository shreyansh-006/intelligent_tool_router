"""G-BM: full 29-case suite through the engine + token savings + LLM=0."""
from harness.run_benchmark import check  # reuse the official scorer


def test_full_suite_passes(engine, cases):
    passed = sum(1 for c in cases if check(c, engine.route(c["query"], c.get("context")).to_harness_dict())[0])
    assert passed >= 27, f"only {passed}/29 passed"


def test_token_savings(engine, cases):
    from app.utils.token_counter import harness_tokens
    full = harness_tokens(engine.catalog.tools)
    costs = []
    for c in cases:
        r = engine.route(c["query"], c.get("context")).to_harness_dict()
        costs.append(harness_tokens([engine.catalog.get(t) for t in r["selected_tools"]
                                     if engine.catalog.get(t)]))
    savings = 1 - (sum(costs) / len(costs)) / full
    assert savings > 0.90


def test_zero_llm_calls_deterministic(engine, cases):
    for c in cases:
        r = engine.route(c["query"], c.get("context"))
        assert r.llm_calls_made == 0
