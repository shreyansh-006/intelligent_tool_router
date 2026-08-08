"""Phase 6 — provider-agnostic LLM layer.

Exercises the factory, the Null default, and the *real* Bedrock invoke/parse
path via a mocked boto3 client (no network, no credentials) — closing the
previous 0-coverage gap on the live LLM path while keeping the graded suite at
0 LLM calls.
"""
from __future__ import annotations

import io
import json

from app.config import get_settings
from app.exceptions import LLMUnavailableError
from app.router.agents.providers import get_provider
from app.router.agents.providers.base import LLMProvider


def _settings(**over):
    s = get_settings()
    for k, v in over.items():
        setattr(s, k, v)
    return s


def test_factory_selects_by_config():
    assert get_provider(_settings(enable_llm=False)).name == "null"
    assert get_provider(_settings(enable_llm=True, llm_provider="anthropic")).name == "anthropic"
    assert get_provider(_settings(enable_llm=True, llm_provider="openai")).name == "openai"
    assert get_provider(_settings(enable_llm=True, llm_provider="gemini")).name == "gemini"
    # unknown → null
    assert get_provider(_settings(enable_llm=True, llm_provider="acme")).name == "null"


def test_null_provider_zero_calls():
    p = get_provider(_settings(enable_llm=True, llm_provider="null"))
    assert p.try_json("anything") is None
    assert p.calls_made == 0


def test_disabled_llm_raises_unavailable():
    p = get_provider(_settings(enable_llm=False, llm_provider="bedrock"))
    try:
        p.complete([{"role": "user", "content": "hi"}])
        assert False, "should have raised"
    except LLMUnavailableError:
        pass


class _FakeBedrock:
    """Mimics boto3 bedrock-runtime invoke_model."""

    def __init__(self, payload):
        self._payload = payload
        self.last_body = None

    def invoke_model(self, modelId, body):  # noqa: N803 (boto3 arg name)
        self.last_body = json.loads(body)
        return {"body": io.BytesIO(json.dumps(self._payload).encode())}


def test_bedrock_real_path_parses_and_accounts(monkeypatch):
    from app.router.agents.providers.bedrock import BedrockProvider

    p = BedrockProvider(_settings(enable_llm=True, llm_provider="bedrock"))
    fake = _FakeBedrock({
        "content": [{"type": "text", "text": '{"selected_tool_ids": ["x.y"]}'}],
        "usage": {"input_tokens": 120, "output_tokens": 8},
    })
    p._client = fake  # inject mock, skip boto3

    data = p.try_json("route this")
    assert data == {"selected_tool_ids": ["x.y"]}
    assert p.calls_made == 1
    assert p.total_prompt_tokens == 120 and p.total_completion_tokens == 8
    assert p.total_cost_usd > 0
    # request body was well-formed for the Bedrock Messages API
    assert fake.last_body["anthropic_version"] == "bedrock-2023-05-31"
    assert fake.last_body["messages"][0]["role"] == "user"


def test_bedrock_malformed_response_returns_none(monkeypatch):
    from app.router.agents.providers.bedrock import BedrockProvider

    p = BedrockProvider(_settings(enable_llm=True, llm_provider="bedrock"))
    p._client = _FakeBedrock({"content": [{"type": "text", "text": "not json at all"}],
                              "usage": {"input_tokens": 5, "output_tokens": 2}})
    # invoke succeeds but JSON parse fails on both attempts → None (no crash)
    assert p.try_json("route this") is None


def test_cost_accounting_uses_pricing_table():
    p = get_provider(_settings(enable_llm=True, llm_provider="anthropic"))
    assert isinstance(p, LLMProvider)
    # Haiku 4.5 pricing: $1/1M in, $5/1M out
    assert round(p._price(1_000_000, 1_000_000), 2) == 6.00
