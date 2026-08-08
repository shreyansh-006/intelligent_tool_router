"""12-factor configuration.

Uses Pydantic ``BaseSettings`` when available (API runtime); otherwise falls
back to a stdlib dataclass reading environment variables, so the core engine
never hard-depends on pydantic.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):  # type: ignore[misc]
        model_config = SettingsConfigDict(env_file=".env", extra="ignore")

        # LLM provider selection: null | bedrock | anthropic | openai | gemini
        llm_provider: str = "bedrock"
        aws_bedrock_access_key_id: str = ""
        aws_bedrock_secret_access_key: str = ""
        aws_bedrock_region: str = "us-east-1"
        # Direct-API providers (all optional; only used if selected + enabled)
        anthropic_api_key: str = ""
        anthropic_model: str = "claude-haiku-4-5"
        openai_api_key: str = ""
        openai_model: str = "gpt-4.1-mini"
        google_api_key: str = ""
        gemini_model: str = "gemini-1.5-flash"
        # Generic OpenAI-compatible gateway (internal proxy in front of any model)
        gateway_base_url: str = ""
        gateway_api_key: str = ""
        gateway_model: str = ""
        gateway_ca_cert: str = ""
        # Explicit, opt-in escape hatch — defaults to secure (verify TLS).
        # Only set GATEWAY_TLS_VERIFY=false as a deliberate, temporary measure
        # (e.g. you only have the gateway's leaf cert, not the issuing CA, so
        # Python can't build a trust chain even though curl succeeds via the
        # OS keychain). Never the default; never silently on.
        gateway_tls_verify: bool = True
        # CrestData LiteLLM API Proxy (apiproxy.cdsys.local)
        apiproxy_base_url: str = "https://apiproxy.cdsys.local"
        apiproxy_api_key: str = ""
        apiproxy_ca_cert: str = str(Path(__file__).resolve().parent.parent / "certs" / "apiproxy.cdsys.crt")
        apiproxy_tls_verify: bool = True
        apiproxy_timeout: int = 60
        embedding_model: str = "all-MiniLM-L6-v2"
        reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
        llm_model: str = "anthropic.claude-3-haiku-20240307-v1:0"  # bedrock model id
        catalog_path: str = str(DATA_DIR / "tools_catalog.json")
        log_level: str = "INFO"
        llm_cache_ttl: int = 3600
        llm_cache_max_size: int = 1000
        confidence_threshold: float = 0.65
        destructive_threshold: float = 0.85
        max_retrieval_candidates: int = 15
        max_fallback_retries: int = 2
        enable_llm: bool = False  # off by default — engine is deterministic

    def get_settings() -> "Settings":
        return Settings()

except Exception:  # pragma: no cover - pydantic not installed (core-only mode)

    @dataclass
    class Settings:  # type: ignore[no-redef]
        llm_provider: str = os.getenv("LLM_PROVIDER", "bedrock")
        aws_bedrock_access_key_id: str = os.getenv("AWS_BEDROCK_ACCESS_KEY_ID", "")
        aws_bedrock_secret_access_key: str = os.getenv("AWS_BEDROCK_SECRET_ACCESS_KEY", "")
        aws_bedrock_region: str = os.getenv("AWS_BEDROCK_REGION", "us-east-1")
        anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
        anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5")
        openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
        openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
        google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
        gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
        gateway_base_url: str = os.getenv("GATEWAY_BASE_URL", "")
        gateway_api_key: str = os.getenv("GATEWAY_API_KEY", "")
        gateway_model: str = os.getenv("GATEWAY_MODEL", "")
        gateway_ca_cert: str = os.getenv("GATEWAY_CA_CERT", "")
        gateway_tls_verify: bool = os.getenv("GATEWAY_TLS_VERIFY", "true").lower() == "true"
        # CrestData LiteLLM API Proxy (apiproxy.cdsys.local)
        apiproxy_base_url: str = os.getenv("APIPROXY_BASE_URL", "https://apiproxy.cdsys.local")
        apiproxy_api_key: str = os.getenv("APIPROXY_API_KEY", "")
        apiproxy_ca_cert: str = os.getenv("APIPROXY_CA_CERT", str(Path(__file__).resolve().parent.parent / "certs" / "apiproxy.cdsys.crt"))
        apiproxy_tls_verify: bool = os.getenv("APIPROXY_TLS_VERIFY", "true").lower() == "true"
        apiproxy_timeout: int = int(os.getenv("APIPROXY_TIMEOUT", "60"))
        embedding_model: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        reranker_model: str = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")
        llm_model: str = os.getenv("LLM_MODEL", "anthropic.claude-3-haiku-20240307-v1:0")
        catalog_path: str = os.getenv("CATALOG_PATH", str(DATA_DIR / "tools_catalog.json"))
        log_level: str = os.getenv("LOG_LEVEL", "INFO")
        llm_cache_ttl: int = int(os.getenv("LLM_CACHE_TTL", "3600"))
        llm_cache_max_size: int = int(os.getenv("LLM_CACHE_MAX_SIZE", "1000"))
        confidence_threshold: float = float(os.getenv("CONFIDENCE_THRESHOLD", "0.65"))
        destructive_threshold: float = float(os.getenv("DESTRUCTIVE_THRESHOLD", "0.85"))
        max_retrieval_candidates: int = int(os.getenv("MAX_RETRIEVAL_CANDIDATES", "15"))
        max_fallback_retries: int = int(os.getenv("MAX_FALLBACK_RETRIES", "2"))
        enable_llm: bool = os.getenv("ENABLE_LLM", "false").lower() == "true"

    def get_settings() -> "Settings":
        return Settings()
