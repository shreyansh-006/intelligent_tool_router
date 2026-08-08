"""Retrieval layer — all local, $0 cost, no LLM.

Vector search + BM25 keyword search + RRF fusion + cross-encoder re-rank.
Pure-Python by default; transparently upgrades to sentence-transformers /
rank-bm25 if those packages are installed.
"""
from app.router.retrieval.hybrid import HybridRetriever  # noqa: F401
