"""BedrockProvider — AWS Bedrock (Claude) via the Messages-style invoke_model API.

Moved from the original BedrockClient. Keeps the $15-credit-friendly posture:
the client is built lazily and any failure degrades to deterministic routing.
"""
from __future__ import annotations

import json
from typing import List, Tuple

from app.exceptions import LLMUnavailableError
from app.router.agents.providers.base import LLMProvider, Message


class BedrockProvider(LLMProvider):
    name = "bedrock"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self.model = settings.llm_model  # e.g. anthropic.claude-3-haiku-...
        self._client = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        try:
            import boto3  # type: ignore

            self._client = boto3.client(
                "bedrock-runtime",
                region_name=self.settings.aws_bedrock_region,
                aws_access_key_id=self.settings.aws_bedrock_access_key_id or None,
                aws_secret_access_key=self.settings.aws_bedrock_secret_access_key or None,
            )
            return self._client
        except Exception as exc:
            raise LLMUnavailableError(str(exc))

    def _raw_complete(self, messages: List[Message], max_tokens: int) -> Tuple[str, int, int]:
        client = self._ensure_client()
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        convo = [{"role": m["role"], "content": m["content"]}
                 for m in messages if m["role"] in ("user", "assistant")]
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": max_tokens,
            "messages": convo,
        }
        if system:
            body["system"] = system
        resp = client.invoke_model(modelId=self.model, body=json.dumps(body))
        payload = json.loads(resp["body"].read())
        text = payload["content"][0]["text"]
        usage = payload.get("usage", {})
        return text, usage.get("input_tokens", 0), usage.get("output_tokens", 0)
