"""Intent → cluster classification via centroid similarity + keyword boost.

Cluster centroids are the mean TF-IDF vector of the tools in each cluster,
computed at index time from whatever catalog is loaded. No cluster names are
hardcoded — they are discovered from ``tool.cluster``.
"""
from __future__ import annotations

from typing import Dict, List

from app.router.retrieval.embedder import TfidfEmbedder
from app.router.retrieval.text import expand, tokenize

# Generic domain keyword hints per cluster — a soft boost, not the whole signal.
_CLUSTER_KEYWORDS: Dict[str, List[str]] = {
    "finance": ["revenue", "invoice", "earnings", "pnl", "profit", "expense",
                "payment", "budget", "cash", "tax", "financial", "billing"],
    "communication": ["email", "slack", "sms", "teams", "message", "notify",
                       "send", "post", "channel", "mail"],
    "analytics": ["chart", "sql", "query", "dashboard", "metric", "visualiz",
                  "graph", "warehouse", "timeseries", "plot"],
    "hr": ["employee", "payroll", "pto", "reimburse", "org", "ssn", "salary",
           "directory", "staff"],
    "identity": ["user", "profile", "member", "account", "login"],
    "it_devops": ["service", "deploy", "incident", "ticket", "rollback", "scale",
                  "health", "outage", "server", "restart", "prod"],
    "crm": ["customer", "lead", "opportunity", "pipeline", "account", "arr", "deal"],
    "calendar": ["meeting", "calendar", "event", "slot", "schedule", "availab", "invite"],
    "documents": ["document", "file", "upload", "share", "convert", "dms", "pdf"],
    "cloud_storage": ["s3", "bucket", "blob", "object", "key", "archive"],
    "marketing": ["campaign", "segment", "blast", "audience", "marketing"],
    "legal": ["contract", "signature", "sign", "compliance", "legal", "esign"],
    "data_export": ["export", "csv", "excel", "xlsx", "spreadsheet"],
}


class ClusterClassifier:
    def __init__(self, catalog, embedder: TfidfEmbedder) -> None:
        self.catalog = catalog
        self.embedder = embedder
        self.centroids: Dict[str, Dict[str, float]] = {}
        self._build_centroids()

    def _build_centroids(self) -> None:
        self.centroids = {}
        for cluster, tools in self.catalog.by_cluster.items():
            acc: Dict[str, float] = {}
            for tool in tools:
                vec = self.embedder.vector(self.catalog.embedding_text(tool))
                for term, weight in vec.items():
                    acc[term] = acc.get(term, 0.0) + weight
            n = max(1, len(tools))
            self.centroids[cluster] = {t: w / n for t, w in acc.items()}

    def classify(self, query: str, top_n: int = 4, threshold: float = 0.02) -> List[str]:
        qvec = self.embedder.vector(query)
        q_terms = set(expand(tokenize(query)))
        scored: List[tuple] = []
        for cluster, centroid in self.centroids.items():
            cos = TfidfEmbedder.cosine(qvec, centroid)
            kw = sum(
                1
                for kw in _CLUSTER_KEYWORDS.get(cluster, [])
                if any(kw in t for t in q_terms)
            )
            score = cos + 0.05 * kw
            if score > threshold:
                scored.append((cluster, score))
        scored.sort(key=lambda x: x[1], reverse=True)
        return [c for c, _ in scored[:top_n]]
