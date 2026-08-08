"""Async HTTP client for the CrestData LiteLLM API Proxy.

Wraps all major LiteLLM endpoints behind a single reusable ``ApiProxyClient``
with automatic TLS certificate pinning, API-key injection, and structured
error handling.

Configure via environment / Settings:

    APIPROXY_BASE_URL=https://apiproxy.cdsys.local
    APIPROXY_API_KEY=sk-...
    APIPROXY_CA_CERT=certs/apiproxy.cdsys.crt   # path to the CA/leaf cert
    APIPROXY_TLS_VERIFY=true                     # set false only for local testing
    APIPROXY_TIMEOUT=60                          # request timeout in seconds
"""
from __future__ import annotations

import ssl
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from app.utils.logger import get_logger

log = get_logger("apiproxy")


class ApiProxyError(Exception):
    """Raised when the upstream LiteLLM proxy returns an error."""

    def __init__(self, status_code: int, detail: Any = None):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"ApiProxy {status_code}: {detail}")


class ApiProxyClient:
    """Async client for ``apiproxy.cdsys.local`` (LiteLLM proxy).

    Lifecycle: create once at startup, reuse across requests, close on
    shutdown via ``await client.aclose()``.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        ca_cert: str = "",
        tls_verify: bool = True,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

        # TLS configuration
        if not tls_verify:
            verify: Any = False
        elif ca_cert and Path(ca_cert).exists():
            ssl_ctx = ssl.create_default_context()
            ssl_ctx.load_verify_locations(ca_cert)
            verify = ssl_ctx
        else:
            verify = True

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            verify=verify,
            timeout=httpx.Timeout(timeout),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            follow_redirects=True,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    # ── internal helpers ──────────────────────────────────────────────── #

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        """Fire a request and return parsed JSON (or raise ``ApiProxyError``)."""
        try:
            resp = await self._client.request(
                method, path, json=json, params=params, headers=headers,
            )
        except httpx.HTTPError as exc:
            raise ApiProxyError(502, f"connection error: {exc}")
        if resp.status_code >= 400:
            try:
                detail = resp.json()
            except Exception:
                detail = resp.text
            raise ApiProxyError(resp.status_code, detail)
        if resp.status_code == 204:
            return None
        try:
            return resp.json()
        except Exception:
            return resp.text

    async def _get(self, path: str, **kw) -> Any:
        return await self._request("GET", path, **kw)

    async def _post(self, path: str, **kw) -> Any:
        return await self._request("POST", path, **kw)

    async def _put(self, path: str, **kw) -> Any:
        return await self._request("PUT", path, **kw)

    async def _patch(self, path: str, **kw) -> Any:
        return await self._request("PATCH", path, **kw)

    async def _delete(self, path: str, **kw) -> Any:
        return await self._request("DELETE", path, **kw)

    # ── generic pass-through ──────────────────────────────────────────── #

    async def passthrough(
        self,
        method: str,
        path: str,
        body: Any = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """Proxy an arbitrary request to the upstream LiteLLM instance."""
        return await self._request(method, path, json=body, params=params)

    # ══════════════════════════════════════════════════════════════════════
    #  CHAT COMPLETIONS
    # ══════════════════════════════════════════════════════════════════════

    async def chat_completions(
        self,
        messages: List[Dict[str, Any]],
        model: str,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
        tool_choice: Optional[Any] = None,
        **extra: Any,
    ) -> Dict[str, Any]:
        """POST /v1/chat/completions"""
        payload: Dict[str, Any] = {"model": model, "messages": messages}
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if stream:
            payload["stream"] = True
        if tools:
            payload["tools"] = tools
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice
        payload.update(extra)
        return await self._post("/v1/chat/completions", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  COMPLETIONS (legacy)
    # ══════════════════════════════════════════════════════════════════════

    async def completions(
        self,
        model: str,
        prompt: str,
        *,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        **extra: Any,
    ) -> Dict[str, Any]:
        """POST /v1/completions"""
        payload: Dict[str, Any] = {"model": model, "prompt": prompt}
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if temperature is not None:
            payload["temperature"] = temperature
        payload.update(extra)
        return await self._post("/v1/completions", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  EMBEDDINGS
    # ══════════════════════════════════════════════════════════════════════

    async def embeddings(
        self,
        model: str,
        input: Any,
        **extra: Any,
    ) -> Dict[str, Any]:
        """POST /v1/embeddings"""
        return await self._post(
            "/v1/embeddings", json={"model": model, "input": input, **extra}
        )

    # ══════════════════════════════════════════════════════════════════════
    #  MODELS
    # ══════════════════════════════════════════════════════════════════════

    async def list_models(self) -> Dict[str, Any]:
        """GET /v1/models"""
        return await self._get("/v1/models")

    async def model_info(self, model_id: str = "") -> Dict[str, Any]:
        """GET /v1/model/info  or  GET /v1/models/{model_id}"""
        if model_id:
            return await self._get(f"/v1/models/{model_id}")
        return await self._get("/v1/model/info")

    # ══════════════════════════════════════════════════════════════════════
    #  MODERATIONS
    # ══════════════════════════════════════════════════════════════════════

    async def moderations(self, input: Any, model: str = "", **extra) -> Dict:
        """POST /v1/moderations"""
        payload: Dict[str, Any] = {"input": input}
        if model:
            payload["model"] = model
        payload.update(extra)
        return await self._post("/v1/moderations", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  IMAGES
    # ══════════════════════════════════════════════════════════════════════

    async def images_generate(self, prompt: str, model: str = "", **extra) -> Dict:
        """POST /v1/images/generations"""
        payload: Dict[str, Any] = {"prompt": prompt}
        if model:
            payload["model"] = model
        payload.update(extra)
        return await self._post("/v1/images/generations", json=payload)

    async def images_edit(self, **payload) -> Dict:
        """POST /v1/images/edits"""
        return await self._post("/v1/images/edits", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  AUDIO
    # ══════════════════════════════════════════════════════════════════════

    async def audio_transcriptions(self, **payload) -> Dict:
        """POST /v1/audio/transcriptions"""
        return await self._post("/v1/audio/transcriptions", json=payload)

    async def audio_speech(self, **payload) -> Dict:
        """POST /v1/audio/speech"""
        return await self._post("/v1/audio/speech", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  RERANK
    # ══════════════════════════════════════════════════════════════════════

    async def rerank(
        self,
        model: str,
        query: str,
        documents: List[str],
        **extra,
    ) -> Dict:
        """POST /v1/rerank"""
        return await self._post(
            "/v1/rerank",
            json={"model": model, "query": query, "documents": documents, **extra},
        )

    # ══════════════════════════════════════════════════════════════════════
    #  RESPONSES (OpenAI Responses API)
    # ══════════════════════════════════════════════════════════════════════

    async def responses_create(self, **payload) -> Dict:
        """POST /v1/responses"""
        return await self._post("/v1/responses", json=payload)

    async def responses_get(self, response_id: str) -> Dict:
        """GET /v1/responses/{response_id}"""
        return await self._get(f"/v1/responses/{response_id}")

    async def responses_delete(self, response_id: str) -> Dict:
        """DELETE /v1/responses/{response_id}"""
        return await self._delete(f"/v1/responses/{response_id}")

    async def responses_cancel(self, response_id: str) -> Dict:
        """POST /v1/responses/{response_id}/cancel"""
        return await self._post(f"/v1/responses/{response_id}/cancel")

    # ══════════════════════════════════════════════════════════════════════
    #  FILES
    # ══════════════════════════════════════════════════════════════════════

    async def list_files(self) -> Dict:
        """GET /v1/files"""
        return await self._get("/v1/files")

    async def get_file(self, file_id: str) -> Dict:
        """GET /v1/files/{file_id}"""
        return await self._get(f"/v1/files/{file_id}")

    async def delete_file(self, file_id: str) -> Dict:
        """DELETE /v1/files/{file_id}"""
        return await self._delete(f"/v1/files/{file_id}")

    # ══════════════════════════════════════════════════════════════════════
    #  RAG (Retrieval Augmented Generation)
    # ══════════════════════════════════════════════════════════════════════

    async def rag_ingest(self, **payload) -> Dict:
        """POST /v1/rag/ingest"""
        return await self._post("/v1/rag/ingest", json=payload)

    async def rag_query(self, **payload) -> Dict:
        """POST /v1/rag/query"""
        return await self._post("/v1/rag/query", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  MEMORY
    # ══════════════════════════════════════════════════════════════════════

    async def memory_list(self) -> Dict:
        """GET /v1/memory"""
        return await self._get("/v1/memory")

    async def memory_create(self, **payload) -> Dict:
        """POST /v1/memory"""
        return await self._post("/v1/memory", json=payload)

    async def memory_get(self, key: str) -> Dict:
        """GET /v1/memory/{key}"""
        return await self._get(f"/v1/memory/{key}")

    async def memory_upsert(self, key: str, **payload) -> Dict:
        """PUT /v1/memory/{key}"""
        return await self._put(f"/v1/memory/{key}", json=payload)

    async def memory_delete(self, key: str) -> Dict:
        """DELETE /v1/memory/{key}"""
        return await self._delete(f"/v1/memory/{key}")

    # ══════════════════════════════════════════════════════════════════════
    #  SEARCH
    # ══════════════════════════════════════════════════════════════════════

    async def search(self, **payload) -> Dict:
        """POST /v1/search"""
        return await self._post("/v1/search", json=payload)

    async def search_tools_list(self) -> Dict:
        """GET /v1/search/tools"""
        return await self._get("/v1/search/tools")

    # ══════════════════════════════════════════════════════════════════════
    #  MCP (Model Context Protocol)
    # ══════════════════════════════════════════════════════════════════════

    async def mcp_list_tools(self) -> Dict:
        """GET /v1/mcp/tools"""
        return await self._get("/v1/mcp/tools")

    async def mcp_list_servers(self) -> Dict:
        """GET /v1/mcp/server"""
        return await self._get("/v1/mcp/server")

    async def mcp_add_server(self, **payload) -> Dict:
        """POST /v1/mcp/server"""
        return await self._post("/v1/mcp/server", json=payload)

    async def mcp_edit_server(self, **payload) -> Dict:
        """PUT /v1/mcp/server"""
        return await self._put("/v1/mcp/server", json=payload)

    async def mcp_get_server(self, server_id: str) -> Dict:
        """GET /v1/mcp/server/{server_id}"""
        return await self._get(f"/v1/mcp/server/{server_id}")

    async def mcp_delete_server(self, server_id: str) -> Dict:
        """DELETE /v1/mcp/server/{server_id}"""
        return await self._delete(f"/v1/mcp/server/{server_id}")

    async def mcp_server_health(self) -> Dict:
        """GET /v1/mcp/server/health"""
        return await self._get("/v1/mcp/server/health")

    async def mcp_registry(self) -> Dict:
        """GET /v1/mcp/registry.json"""
        return await self._get("/v1/mcp/registry.json")

    async def mcp_discover(self) -> Dict:
        """GET /v1/mcp/discover"""
        return await self._get("/v1/mcp/discover")

    async def mcp_list_toolsets(self) -> Dict:
        """GET /v1/mcp/toolset"""
        return await self._get("/v1/mcp/toolset")

    async def mcp_add_toolset(self, **payload) -> Dict:
        """POST /v1/mcp/toolset"""
        return await self._post("/v1/mcp/toolset", json=payload)

    async def mcp_rest_tools_list(self) -> Dict:
        """GET /mcp-rest/tools/list"""
        return await self._get("/mcp-rest/tools/list")

    async def mcp_rest_tools_call(self, **payload) -> Dict:
        """POST /mcp-rest/tools/call"""
        return await self._post("/mcp-rest/tools/call", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  VECTOR STORES
    # ══════════════════════════════════════════════════════════════════════

    async def vector_stores_list(self) -> Dict:
        """GET /v1/vector_stores"""
        return await self._get("/v1/vector_stores")

    async def vector_stores_create(self, **payload) -> Dict:
        """POST /v1/vector_stores"""
        return await self._post("/v1/vector_stores", json=payload)

    async def vector_stores_get(self, store_id: str) -> Dict:
        """GET /v1/vector_stores/{store_id}"""
        return await self._get(f"/v1/vector_stores/{store_id}")

    async def vector_stores_delete(self, store_id: str) -> Dict:
        """DELETE /v1/vector_stores/{store_id}"""
        return await self._delete(f"/v1/vector_stores/{store_id}")

    async def vector_stores_search(self, store_id: str, **payload) -> Dict:
        """POST /v1/vector_stores/{store_id}/search"""
        return await self._post(
            f"/v1/vector_stores/{store_id}/search", json=payload
        )

    # ══════════════════════════════════════════════════════════════════════
    #  THREADS / ASSISTANTS
    # ══════════════════════════════════════════════════════════════════════

    async def threads_create(self, **payload) -> Dict:
        """POST /v1/threads"""
        return await self._post("/v1/threads", json=payload)

    async def threads_get(self, thread_id: str) -> Dict:
        """GET /v1/threads/{thread_id}"""
        return await self._get(f"/v1/threads/{thread_id}")

    async def threads_add_message(self, thread_id: str, **payload) -> Dict:
        """POST /v1/threads/{thread_id}/messages"""
        return await self._post(f"/v1/threads/{thread_id}/messages", json=payload)

    async def threads_list_messages(self, thread_id: str) -> Dict:
        """GET /v1/threads/{thread_id}/messages"""
        return await self._get(f"/v1/threads/{thread_id}/messages")

    async def threads_run(self, thread_id: str, **payload) -> Dict:
        """POST /v1/threads/{thread_id}/runs"""
        return await self._post(f"/v1/threads/{thread_id}/runs", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  HEALTH
    # ══════════════════════════════════════════════════════════════════════

    async def health(self) -> Dict:
        """GET /health"""
        return await self._get("/health")

    async def health_services(self) -> Dict:
        """GET /health/services"""
        return await self._get("/health/services")

    # ══════════════════════════════════════════════════════════════════════
    #  KEY MANAGEMENT
    # ══════════════════════════════════════════════════════════════════════

    async def key_info(self) -> Dict:
        """GET /key/info"""
        return await self._get("/key/info")

    async def key_generate(self, **payload) -> Dict:
        """POST /key/generate"""
        return await self._post("/key/generate", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  SKILLS
    # ══════════════════════════════════════════════════════════════════════

    async def skills_list(self) -> Dict:
        """GET /v1/skills"""
        return await self._get("/v1/skills")

    async def skills_create(self, **payload) -> Dict:
        """POST /v1/skills"""
        return await self._post("/v1/skills", json=payload)

    async def skills_get(self, skill_id: str) -> Dict:
        """GET /v1/skills/{skill_id}"""
        return await self._get(f"/v1/skills/{skill_id}")

    async def skills_delete(self, skill_id: str) -> Dict:
        """DELETE /v1/skills/{skill_id}"""
        return await self._delete(f"/v1/skills/{skill_id}")

    # ══════════════════════════════════════════════════════════════════════
    #  EVALS
    # ══════════════════════════════════════════════════════════════════════

    async def evals_list(self) -> Dict:
        """GET /v1/evals"""
        return await self._get("/v1/evals")

    async def evals_create(self, **payload) -> Dict:
        """POST /v1/evals"""
        return await self._post("/v1/evals", json=payload)

    async def evals_get(self, eval_id: str) -> Dict:
        """GET /v1/evals/{eval_id}"""
        return await self._get(f"/v1/evals/{eval_id}")

    # ══════════════════════════════════════════════════════════════════════
    #  BATCHES
    # ══════════════════════════════════════════════════════════════════════

    async def batches_create(self, **payload) -> Dict:
        """POST /v1/batches"""
        return await self._post("/v1/batches", json=payload)

    async def batches_list(self) -> Dict:
        """GET /v1/batches"""
        return await self._get("/v1/batches")

    async def batches_get(self, batch_id: str) -> Dict:
        """GET /v1/batches/{batch_id}"""
        return await self._get(f"/v1/batches/{batch_id}")

    # ══════════════════════════════════════════════════════════════════════
    #  FINE-TUNING
    # ══════════════════════════════════════════════════════════════════════

    async def fine_tuning_list(self) -> Dict:
        """GET /v1/fine_tuning/jobs"""
        return await self._get("/v1/fine_tuning/jobs")

    async def fine_tuning_create(self, **payload) -> Dict:
        """POST /v1/fine_tuning/jobs"""
        return await self._post("/v1/fine_tuning/jobs", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  ASSISTANTS
    # ══════════════════════════════════════════════════════════════════════

    async def assistants_list(self) -> Dict:
        """GET /v1/assistants"""
        return await self._get("/v1/assistants")

    async def assistants_create(self, **payload) -> Dict:
        """POST /v1/assistants"""
        return await self._post("/v1/assistants", json=payload)

    async def assistants_get(self, assistant_id: str) -> Dict:
        """GET /v1/assistants/{assistant_id}"""
        return await self._get(f"/v1/assistants/{assistant_id}")

    async def assistants_delete(self, assistant_id: str) -> Dict:
        """DELETE /v1/assistants/{assistant_id}"""
        return await self._delete(f"/v1/assistants/{assistant_id}")

    # ══════════════════════════════════════════════════════════════════════
    #  TOOL MANAGEMENT
    # ══════════════════════════════════════════════════════════════════════

    async def tool_list(self) -> Dict:
        """GET /v1/tool/list"""
        return await self._get("/v1/tool/list")

    async def tool_get(self, tool_name: str) -> Dict:
        """GET /v1/tool/{tool_name}"""
        return await self._get(f"/v1/tool/{tool_name}")

    async def tool_policy_update(self, **payload) -> Dict:
        """POST /v1/tool/policy"""
        return await self._post("/v1/tool/policy", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  OCR
    # ══════════════════════════════════════════════════════════════════════

    async def ocr(self, **payload) -> Dict:
        """POST /v1/ocr"""
        return await self._post("/v1/ocr", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  GUARDRAILS
    # ══════════════════════════════════════════════════════════════════════

    async def guardrails_list(self) -> Dict:
        """GET /guardrails/list"""
        return await self._get("/guardrails/list")

    async def guardrails_create(self, **payload) -> Dict:
        """POST /guardrails"""
        return await self._post("/guardrails", json=payload)

    async def guardrails_get(self, guardrail_id: str) -> Dict:
        """GET /guardrails/{guardrail_id}"""
        return await self._get(f"/guardrails/{guardrail_id}")

    async def guardrails_apply(self, **payload) -> Dict:
        """POST /apply_guardrail"""
        return await self._post("/apply_guardrail", json=payload)

    # ══════════════════════════════════════════════════════════════════════
    #  COMPLIANCE
    # ══════════════════════════════════════════════════════════════════════

    async def compliance_eu_ai_act(self, **payload) -> Dict:
        """POST /compliance/eu-ai-act"""
        return await self._post("/compliance/eu-ai-act", json=payload)

    async def compliance_gdpr(self, **payload) -> Dict:
        """POST /compliance/gdpr"""
        return await self._post("/compliance/gdpr", json=payload)
