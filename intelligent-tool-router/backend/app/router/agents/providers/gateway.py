"""GatewayProvider — a generic OpenAI-compatible proxy in front of any model.

For internal LLM gateways (e.g. a corporate proxy fronting Bedrock/Claude
behind an OpenAI-style Chat Completions API). Configure with:

    LLM_PROVIDER=gateway
    GATEWAY_BASE_URL=https://your-gateway.example         # required
    GATEWAY_API_KEY=sk-...                                # required
    GATEWAY_MODEL=anthropic.claude-3-haiku-20240307-v1:0   # whatever the gateway expects
    GATEWAY_CA_CERT=/path/to/ca-bundle.crt                # optional, for private CAs
    GATEWAY_TLS_VERIFY=false        # explicit opt-out ONLY — defaults to true (verified)

``GATEWAY_CA_CERT`` must be an actual CA/issuer certificate (or a full
chain), not just the gateway's own leaf/server certificate — a leaf alone
can't be used to build a trust chain. If you only have the leaf and TLS
verification fails with "unable to get local issuer certificate", get the
real CA cert from whoever runs the gateway rather than reaching for
``GATEWAY_TLS_VERIFY=false`` — that flag exists for cases where you've
explicitly decided to accept the risk (e.g. short-lived local testing),
never as a silent default.

Degrades like every other provider: any connection/auth/SDK failure raises
``LLMUnavailableError`` so the deterministic router result stands.
"""
from __future__ import annotations

from typing import List, Tuple

from app.exceptions import LLMUnavailableError
from app.router.agents.providers.base import LLMProvider, Message


class GatewayProvider(LLMProvider):
    name = "gateway"

    def __init__(self, settings) -> None:
        super().__init__(settings)
        self.model = getattr(settings, "gateway_model", "") or settings.llm_model
        self._client = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        base_url = getattr(self.settings, "gateway_base_url", "")
        api_key = getattr(self.settings, "gateway_api_key", "")
        if not base_url or not api_key:
            raise LLMUnavailableError(
                "gateway: GATEWAY_BASE_URL / GATEWAY_API_KEY not configured"
            )
        try:
            import httpx  # type: ignore
            import openai  # type: ignore

            if not getattr(self.settings, "gateway_tls_verify", True):
                verify = False
            else:
                ca_cert = getattr(self.settings, "gateway_ca_cert", "")
                verify = ca_cert or True
            http_client = httpx.Client(verify=verify, timeout=30.0)
            self._client = openai.OpenAI(
                api_key=api_key, base_url=base_url, http_client=http_client
            )
            return self._client
        except Exception as exc:
            raise LLMUnavailableError(f"gateway: {exc}")

    def _raw_complete(self, messages: List[Message], max_tokens: int) -> Tuple[str, int, int]:
        client = self._ensure_client()
        try:
            resp = client.chat.completions.create(
                model=self.model,
                max_tokens=max_tokens,
                messages=[{"role": m["role"], "content": m["content"]} for m in messages],
            )
        except Exception as exc:
            raise LLMUnavailableError(f"gateway: {exc}")
        text = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)
        pt = getattr(usage, "prompt_tokens", 0) if usage else 0
        ct = getattr(usage, "completion_tokens", 0) if usage else 0
        return text, pt, ct
