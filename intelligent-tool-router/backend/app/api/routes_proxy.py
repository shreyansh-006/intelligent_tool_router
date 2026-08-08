"""Proxy routes — expose the upstream LiteLLM API (apiproxy.cdsys.local) through
the Intelligent Tool Router middleware.

Every major LiteLLM endpoint category gets a dedicated sub-group so the
``/docs`` page stays navigable.  The generic ``/proxy/{path:path}`` catch-all
lets callers reach *any* upstream endpoint that isn't explicitly wrapped.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.api.proxy_client import ApiProxyClient, ApiProxyError
from app.utils.logger import get_logger

log = get_logger("routes_proxy")

router = APIRouter(prefix="/proxy", tags=["apiproxy"])

# ── singleton client (injected via lifespan) ─────────────────────────── #

_client: Optional[ApiProxyClient] = None


def set_proxy_client(client: ApiProxyClient) -> None:
    global _client
    _client = client


def get_proxy_client() -> ApiProxyClient:
    if _client is None:
        raise HTTPException(503, "API proxy client not initialised")
    return _client


# ── helper ────────────────────────────────────────────────────────────── #

def _raise(exc: ApiProxyError):
    raise HTTPException(status_code=exc.status_code, detail=exc.detail)


# ══════════════════════════════════════════════════════════════════════════
#  REQUEST / RESPONSE SCHEMAS
# ══════════════════════════════════════════════════════════════════════════

class ChatCompletionRequest(BaseModel):
    model: str
    messages: List[Dict[str, Any]]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    stream: bool = False
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Any] = None

    model_config = ConfigDict(extra="allow")


class CompletionRequest(BaseModel):
    model: str
    prompt: str
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None

    model_config = ConfigDict(extra="allow")


class EmbeddingRequest(BaseModel):
    model: str
    input: Any

    model_config = ConfigDict(extra="allow")


class RerankRequest(BaseModel):
    model: str
    query: str
    documents: List[str]

    model_config = ConfigDict(extra="allow")


# ══════════════════════════════════════════════════════════════════════════
#  CHAT COMPLETIONS
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/chat/completions", tags=["chat"])
async def chat_completions(
    req: ChatCompletionRequest,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    """Proxy to LiteLLM ``POST /v1/chat/completions``."""
    try:
        extra = req.model_extra or {}
        return await client.chat_completions(
            messages=req.messages,
            model=req.model,
            temperature=req.temperature,
            max_tokens=req.max_tokens,
            stream=req.stream,
            tools=req.tools,
            tool_choice=req.tool_choice,
            **extra,
        )
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  COMPLETIONS
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/completions", tags=["completions"])
async def completions(
    req: CompletionRequest,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    """Proxy to LiteLLM ``POST /v1/completions``."""
    try:
        extra = req.model_extra or {}
        return await client.completions(
            model=req.model,
            prompt=req.prompt,
            max_tokens=req.max_tokens,
            temperature=req.temperature,
            **extra,
        )
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  EMBEDDINGS
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/embeddings", tags=["embeddings"])
async def embeddings(
    req: EmbeddingRequest,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    """Proxy to LiteLLM ``POST /v1/embeddings``."""
    try:
        extra = req.model_extra or {}
        return await client.embeddings(model=req.model, input=req.input, **extra)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  MODELS
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/models", tags=["models"])
async def list_models(client: ApiProxyClient = Depends(get_proxy_client)):
    """Proxy to LiteLLM ``GET /v1/models``."""
    try:
        return await client.list_models()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/model/info", tags=["models"])
async def model_info(client: ApiProxyClient = Depends(get_proxy_client)):
    """Proxy to LiteLLM ``GET /v1/model/info``."""
    try:
        return await client.model_info()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/models/{model_id}", tags=["models"])
async def model_detail(
    model_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    """Proxy to LiteLLM ``GET /v1/models/{model_id}``."""
    try:
        return await client.model_info(model_id)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  MODERATIONS
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/moderations", tags=["moderations"])
async def moderations(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    """Proxy to LiteLLM ``POST /v1/moderations``."""
    try:
        body = await request.json()
        return await client.moderations(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  RERANK
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/rerank", tags=["rerank"])
async def rerank(
    req: RerankRequest,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    """Proxy to LiteLLM ``POST /v1/rerank``."""
    try:
        extra = req.model_extra or {}
        return await client.rerank(
            model=req.model, query=req.query, documents=req.documents, **extra,
        )
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  IMAGES
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/images/generations", tags=["images"])
async def images_generate(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    """Proxy to LiteLLM ``POST /v1/images/generations``."""
    try:
        body = await request.json()
        return await client.images_generate(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  AUDIO
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/audio/transcriptions", tags=["audio"])
async def audio_transcriptions(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.audio_transcriptions(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/audio/speech", tags=["audio"])
async def audio_speech(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.audio_speech(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  RESPONSES (OpenAI Responses API)
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/responses", tags=["responses"])
async def responses_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.responses_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/responses/{response_id}", tags=["responses"])
async def responses_get(
    response_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.responses_get(response_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.delete("/v1/responses/{response_id}", tags=["responses"])
async def responses_delete(
    response_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.responses_delete(response_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/responses/{response_id}/cancel", tags=["responses"])
async def responses_cancel(
    response_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.responses_cancel(response_id)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  FILES
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/files", tags=["files"])
async def list_files(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.list_files()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/files/{file_id}", tags=["files"])
async def get_file(
    file_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.get_file(file_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.delete("/v1/files/{file_id}", tags=["files"])
async def delete_file(
    file_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.delete_file(file_id)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  RAG
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/rag/ingest", tags=["rag"])
async def rag_ingest(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.rag_ingest(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/rag/query", tags=["rag"])
async def rag_query(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.rag_query(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  MEMORY
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/memory", tags=["memory"])
async def memory_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.memory_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/memory", tags=["memory"])
async def memory_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.memory_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/memory/{key}", tags=["memory"])
async def memory_get(
    key: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.memory_get(key)
    except ApiProxyError as exc:
        _raise(exc)


@router.put("/v1/memory/{key}", tags=["memory"])
async def memory_upsert(
    key: str,
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.memory_upsert(key, **body)
    except ApiProxyError as exc:
        _raise(exc)


@router.delete("/v1/memory/{key}", tags=["memory"])
async def memory_delete(
    key: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.memory_delete(key)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  SEARCH
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/search", tags=["search"])
async def search(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.search(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/search/tools", tags=["search"])
async def search_tools_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.search_tools_list()
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  MCP (Model Context Protocol)
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/mcp/tools", tags=["mcp"])
async def mcp_list_tools(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.mcp_list_tools()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/mcp/server", tags=["mcp"])
async def mcp_list_servers(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.mcp_list_servers()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/mcp/server", tags=["mcp"])
async def mcp_add_server(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.mcp_add_server(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/mcp/server/health", tags=["mcp"])
async def mcp_server_health(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.mcp_server_health()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/mcp/server/{server_id}", tags=["mcp"])
async def mcp_get_server(
    server_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.mcp_get_server(server_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.delete("/v1/mcp/server/{server_id}", tags=["mcp"])
async def mcp_delete_server(
    server_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.mcp_delete_server(server_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/mcp/registry.json", tags=["mcp"])
async def mcp_registry(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.mcp_registry()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/mcp/discover", tags=["mcp"])
async def mcp_discover(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.mcp_discover()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/mcp/toolset", tags=["mcp"])
async def mcp_list_toolsets(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.mcp_list_toolsets()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/mcp/toolset", tags=["mcp"])
async def mcp_add_toolset(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.mcp_add_toolset(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/mcp-rest/tools/list", tags=["mcp"])
async def mcp_rest_tools_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.mcp_rest_tools_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/mcp-rest/tools/call", tags=["mcp"])
async def mcp_rest_tools_call(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.mcp_rest_tools_call(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  VECTOR STORES
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/vector_stores", tags=["vector_stores"])
async def vector_stores_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.vector_stores_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/vector_stores", tags=["vector_stores"])
async def vector_stores_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.vector_stores_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/vector_stores/{store_id}", tags=["vector_stores"])
async def vector_stores_get(
    store_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.vector_stores_get(store_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.delete("/v1/vector_stores/{store_id}", tags=["vector_stores"])
async def vector_stores_delete(
    store_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.vector_stores_delete(store_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/vector_stores/{store_id}/search", tags=["vector_stores"])
async def vector_stores_search(
    store_id: str,
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.vector_stores_search(store_id, **body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  THREADS / ASSISTANTS
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/threads", tags=["threads"])
async def threads_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.threads_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/threads/{thread_id}", tags=["threads"])
async def threads_get(
    thread_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.threads_get(thread_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/threads/{thread_id}/messages", tags=["threads"])
async def threads_add_message(
    thread_id: str,
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.threads_add_message(thread_id, **body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/threads/{thread_id}/messages", tags=["threads"])
async def threads_list_messages(
    thread_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.threads_list_messages(thread_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/threads/{thread_id}/runs", tags=["threads"])
async def threads_run(
    thread_id: str,
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.threads_run(thread_id, **body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  SKILLS
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/skills", tags=["skills"])
async def skills_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.skills_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/skills", tags=["skills"])
async def skills_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.skills_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/skills/{skill_id}", tags=["skills"])
async def skills_get(
    skill_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.skills_get(skill_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.delete("/v1/skills/{skill_id}", tags=["skills"])
async def skills_delete(
    skill_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.skills_delete(skill_id)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  EVALS
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/evals", tags=["evals"])
async def evals_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.evals_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/evals", tags=["evals"])
async def evals_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.evals_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/evals/{eval_id}", tags=["evals"])
async def evals_get(
    eval_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.evals_get(eval_id)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  GUARDRAILS
# ══════════════════════════════════════════════════════════════════════════

@router.get("/guardrails/list", tags=["guardrails"])
async def guardrails_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.guardrails_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/guardrails", tags=["guardrails"])
async def guardrails_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.guardrails_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/guardrails/{guardrail_id}", tags=["guardrails"])
async def guardrails_get(
    guardrail_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.guardrails_get(guardrail_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/apply_guardrail", tags=["guardrails"])
async def guardrails_apply(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.guardrails_apply(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  TOOL MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/tool/list", tags=["tool_management"])
async def tool_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.tool_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/tool/{tool_name}", tags=["tool_management"])
async def tool_get(
    tool_name: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.tool_get(tool_name)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/tool/policy", tags=["tool_management"])
async def tool_policy_update(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.tool_policy_update(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  OCR
# ══════════════════════════════════════════════════════════════════════════

@router.post("/v1/ocr", tags=["ocr"])
async def ocr(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.ocr(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  HEALTH (upstream)
# ══════════════════════════════════════════════════════════════════════════

@router.get("/health", tags=["apiproxy_health"])
async def proxy_health(client: ApiProxyClient = Depends(get_proxy_client)):
    """Health check against the upstream LiteLLM proxy."""
    try:
        return await client.health()
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/health/services", tags=["apiproxy_health"])
async def proxy_health_services(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.health_services()
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  KEY MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════

@router.get("/key/info", tags=["keys"])
async def key_info(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.key_info()
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  COMPLIANCE
# ══════════════════════════════════════════════════════════════════════════

@router.post("/compliance/eu-ai-act", tags=["compliance"])
async def compliance_eu_ai_act(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.compliance_eu_ai_act(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/compliance/gdpr", tags=["compliance"])
async def compliance_gdpr(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.compliance_gdpr(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  BATCHES
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/batches", tags=["batches"])
async def batches_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.batches_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/batches", tags=["batches"])
async def batches_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.batches_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/batches/{batch_id}", tags=["batches"])
async def batches_get(
    batch_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.batches_get(batch_id)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  FINE-TUNING
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/fine_tuning/jobs", tags=["fine_tuning"])
async def fine_tuning_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.fine_tuning_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/fine_tuning/jobs", tags=["fine_tuning"])
async def fine_tuning_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.fine_tuning_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  ASSISTANTS
# ══════════════════════════════════════════════════════════════════════════

@router.get("/v1/assistants", tags=["assistants"])
async def assistants_list(client: ApiProxyClient = Depends(get_proxy_client)):
    try:
        return await client.assistants_list()
    except ApiProxyError as exc:
        _raise(exc)


@router.post("/v1/assistants", tags=["assistants"])
async def assistants_create(
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        body = await request.json()
        return await client.assistants_create(**body)
    except ApiProxyError as exc:
        _raise(exc)


@router.get("/v1/assistants/{assistant_id}", tags=["assistants"])
async def assistants_get(
    assistant_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.assistants_get(assistant_id)
    except ApiProxyError as exc:
        _raise(exc)


@router.delete("/v1/assistants/{assistant_id}", tags=["assistants"])
async def assistants_delete(
    assistant_id: str,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    try:
        return await client.assistants_delete(assistant_id)
    except ApiProxyError as exc:
        _raise(exc)


# ══════════════════════════════════════════════════════════════════════════
#  GENERIC CATCH-ALL PASS-THROUGH
# ══════════════════════════════════════════════════════════════════════════

@router.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    tags=["passthrough"],
    summary="Generic pass-through to upstream LiteLLM proxy",
)
async def passthrough(
    path: str,
    request: Request,
    client: ApiProxyClient = Depends(get_proxy_client),
):
    """Catch-all: forwards any request not matched by the typed routes above
    directly to the upstream LiteLLM proxy at ``apiproxy.cdsys.local``."""
    method = request.method
    body = None
    if method in ("POST", "PUT", "PATCH"):
        try:
            body = await request.json()
        except Exception:
            body = None
    params = dict(request.query_params)
    try:
        return await client.passthrough(method, f"/{path}", body=body, params=params)
    except ApiProxyError as exc:
        _raise(exc)
