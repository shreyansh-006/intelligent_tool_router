"""Optional Bedrock LLM layer: engages only when enabled + uncertain, and
always degrades gracefully to the deterministic result."""


def test_llm_off_by_default_zero_calls(engine):
    assert engine.settings.enable_llm is False
    r = engine.route("What was our total revenue last quarter?")
    assert r.llm_calls_made == 0
    assert [t.tool_id for t in r.selected_tools] == ["fin.get_revenue_report"]


def test_llm_not_called_for_confident_queries(engine, monkeypatch):
    """Even with the LLM enabled, a query that fires a capability rule must
    NOT trigger an LLM call (keeps the whole benchmark at 0 calls)."""
    engine.settings.enable_llm = True
    called = {"n": 0}

    def fake(_prompt):
        called["n"] += 1
        return {"selected_tool_ids": ["it.restart_service"]}

    monkeypatch.setattr(engine.llm, "try_json", fake)
    r = engine.route("What was our total revenue last quarter?")
    assert called["n"] == 0  # deterministic rule fired → no LLM
    assert [t.tool_id for t in r.selected_tools] == ["fin.get_revenue_report"]


def test_llm_refines_uncertain_query(engine, monkeypatch):
    """A query that retrieves candidates but fires no capability rule → the LLM
    selection from the local shortlist is used."""
    engine.settings.enable_llm = True
    monkeypatch.setattr(
        engine.llm, "try_json",
        lambda _p: {"selected_tool_ids": ["fin.get_expense_summary"],
                    "order": ["fin.get_expense_summary"]},
    )
    r = engine.route("show me the expenses")
    assert "fin.get_expense_summary" in [t.tool_id for t in r.selected_tools]


def test_llm_unavailable_degrades_gracefully(engine, monkeypatch):
    """If Bedrock is unreachable, routing still returns a deterministic result."""
    engine.settings.enable_llm = True

    def boom(_p):
        return None  # mimics try_json swallowing LLMUnavailableError

    monkeypatch.setattr(engine.llm, "try_json", boom)
    r = engine.route("What was our total revenue last quarter?")
    assert len(r.selected_tools) >= 1  # no crash, deterministic answer stands
