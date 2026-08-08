"""HybridRetriever — the local, $0 retrieval pipeline.

Vector search + BM25 + RRF fusion + cross-encoder re-rank, optionally scoped to
the clusters chosen by the intent classifier. Rebuilds incrementally on catalog
mutations.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from app.models import ToolCandidate
from app.router.retrieval.bm25_index import BM25Index
from app.router.retrieval.cluster_classifier import ClusterClassifier
from app.router.retrieval.cross_encoder import build_cross_encoder
from app.router.retrieval.embedder import TfidfEmbedder, build_embedder
from app.router.retrieval.fusion import rrf_fuse


class HybridRetriever:
    # Final blend of cross-encoder score and RRF rank. The cross-encoder is the
    # purpose-built near-duplicate disambiguator, so it leads; RRF is a gentler
    # tiebreaker (its raw 1/(1+rank) curve is too steep to hand it the majority).
    # Generic path uses 0.85 (resolves create-vs-merge / create-vs-search on the
    # 150-tool catalog, verified bidirectional); the tuned enterprise catalog
    # keeps its original 0.6 so its retrieval-precision guards are unchanged.
    CE_WEIGHT = 0.85
    CE_WEIGHT_ENTERPRISE = 0.6

    def __init__(self, catalog) -> None:
        self.catalog = catalog
        # Field-weighted index text (name/tags boosted) is a generic-path recall
        # feature. The enterprise catalog is tuned against its exact retrieval
        # scores (precision guards in _fill_intent_gaps), so it keeps the
        # un-weighted embedding_text — its retrieval stays byte-identical.
        self._weighted = catalog.raw.get("routing_profile") == "generic_semantic"
        self.embedder = build_embedder()
        self.bm25 = BM25Index()
        self.cross_encoder = build_cross_encoder()
        self.cluster_classifier: Optional[ClusterClassifier] = None
        self._tool_vectors: Dict[str, Dict[str, float]] = {}
        self.build()

    # ------------------------------------------------------------------ #
    def _doc(self, tool) -> str:
        """Indexing text for a tool — field-weighted on the generic path,
        un-weighted (baseline) on the enterprise path."""
        return self.catalog.index_text(tool) if self._weighted else self.catalog.embedding_text(tool)

    def build(self) -> None:
        docs = [self._doc(t) for t in self.catalog.tools]
        if hasattr(self.embedder, "fit"):
            self.embedder.fit(docs)
        pairs = [(t["id"], self._doc(t)) for t in self.catalog.tools]
        self.bm25.build(pairs)
        # Precompute + cache every tool's vector ONCE here (batched when the
        # backend supports it) — never re-embed the catalog inside retrieve().
        # This matters most for the dense backend: a naive per-call re-encode
        # of every tool via the transformer would make each retrieve() cost
        # O(catalog size) model forward passes instead of O(1) cached lookups.
        self._tool_vectors = {}
        ids = [t["id"] for t in self.catalog.tools]
        if hasattr(self.embedder, "vectors"):
            for tid, vec in zip(ids, self.embedder.vectors(docs)):
                self._tool_vectors[tid] = vec
        else:
            for t in self.catalog.tools:
                self._tool_vectors[t["id"]] = self.embedder.vector(self._doc(t))
        # cluster classifier only meaningful for the tf-idf centroid path
        if isinstance(self.embedder, TfidfEmbedder):
            self.cluster_classifier = ClusterClassifier(self.catalog, self.embedder)

    def rebuild(self) -> None:
        """Called after a catalog mutation — cheap full rebuild."""
        self.build()

    # ------------------------------------------------------------------ #
    def classify_clusters(self, query: str) -> List[str]:
        if self.cluster_classifier is None:
            return self.catalog.clusters
        return self.cluster_classifier.classify(query)

    def _vector_search(
        self, query: str, allowed: Optional[set], top_n: int
    ) -> List[Tuple[str, float]]:
        # Every tool vector is precomputed once in build() (batched for the
        # dense backend) — this only ever encodes the query itself.
        qv = self.embedder.vector(query)
        scored = []
        for tid, tv in self._tool_vectors.items():
            tool = self.catalog.by_id[tid]
            if allowed and tool["cluster"] not in allowed:
                continue
            scored.append((tid, self.embedder.cosine(qv, tv)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return [s for s in scored[:top_n] if s[1] > 0]

    def retrieve(
        self,
        query: str,
        clusters: Optional[List[str]] = None,
        top_n: int = 15,
        scope_to_clusters: bool = True,
    ) -> List[ToolCandidate]:
        allowed = set(clusters) if (clusters and scope_to_clusters) else None

        vector_hits = self._vector_search(query, allowed, top_n)
        bm25_hits = [
            (tid, s)
            for tid, s in self.bm25.search(query, top_n=top_n)
            if not allowed or self.catalog.by_id[tid]["cluster"] in allowed
        ]

        fused = rrf_fuse(vector_hits, bm25_hits)
        if not fused:
            # fall back to unscoped search so we never return nothing prematurely
            vector_hits = self._vector_search(query, None, top_n)
            bm25_hits = self.bm25.search(query, top_n=top_n)
            fused = rrf_fuse(vector_hits, bm25_hits)

        # cross-encoder re-rank of the top fused candidates
        top_ids = [tid for tid, _ in fused[:12]]
        pairs = [(tid, self._doc(self.catalog.by_id[tid])) for tid in top_ids]
        reranked = self.cross_encoder.rerank(query, pairs)

        # blend RRF rank position with cross-encoder score for a stable final score
        rrf_rank = {tid: i for i, (tid, _) in enumerate(fused)}
        candidates: List[ToolCandidate] = []
        for tid, ce_score in reranked:
            tool = self.catalog.by_id[tid]
            rrf_component = 1.0 / (1 + rrf_rank.get(tid, 99))
            w = self.CE_WEIGHT if self._weighted else self.CE_WEIGHT_ENTERPRISE
            score = w * ce_score + (1 - w) * rrf_component
            candidates.append(
                ToolCandidate(
                    tool_id=tid,
                    score=score,
                    cluster=tool.get("cluster", ""),
                    side_effects=tool.get("side_effects", "read"),
                    source="hybrid",
                )
            )
        candidates.sort(key=lambda c: c.score, reverse=True)
        return candidates
