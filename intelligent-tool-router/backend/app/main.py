"""FastAPI entrypoint.

Boots the shared router at startup, wires CORS + logging/error middleware, and
mounts the versioned API. OpenAPI docs at /docs.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_catalog, routes_misc, routes_proxy, routes_router
from app.api.deps import get_router
from app.api.middleware import logging_and_errors
from app.api.proxy_client import ApiProxyClient
from app.api.routes_proxy import set_proxy_client
from app.config import get_settings
from app.utils.logger import configure

settings = get_settings()
configure(settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # eagerly build the router/index so the first request is fast
    get_router()
    # initialise the upstream LiteLLM API proxy client (apiproxy.cdsys.local)
    proxy = ApiProxyClient(
        base_url=settings.apiproxy_base_url,
        api_key=settings.apiproxy_api_key,
        ca_cert=settings.apiproxy_ca_cert,
        tls_verify=settings.apiproxy_tls_verify,
        timeout=float(settings.apiproxy_timeout),
    )
    set_proxy_client(proxy)
    yield
    await proxy.aclose()


app = FastAPI(
    title="Intelligent Tool Router",
    version="1.0.0",
    description="AI-native routing layer that filters a large tool catalog down "
                "to a small, high-precision subset per query.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(logging_and_errors)

app.include_router(routes_router.router)
app.include_router(routes_catalog.router)
app.include_router(routes_misc.router)
app.include_router(routes_proxy.router)


@app.get("/")
def root():
    return {"service": "intelligent-tool-router", "docs": "/docs",
            "health": "/api/v1/health"}
