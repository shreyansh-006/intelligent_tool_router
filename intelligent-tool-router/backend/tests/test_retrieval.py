"""G-1a/1b/1c/1d: embedder, cluster classifier, hybrid retriever, re-ranker."""
from app.router.retrieval.bm25_index import BM25Index
from app.router.retrieval.cross_encoder import LexicalCrossEncoder
from app.router.retrieval.fusion import rrf_fuse


def test_cluster_classification(engine):
    clusters = engine.retriever.classify_clusters(
        "Pull last quarter's revenue and email the chart to finance"
    )
    assert "finance" in clusters
    assert "communication" in clusters


def test_hr_query_not_finance(engine):
    clusters = engine.retriever.classify_clusters("look up the employee directory")
    assert "finance" not in clusters


def test_hybrid_retrieval_surfaces_identity(engine):
    results = engine.retriever.retrieve("Get profile for user U-1002", clusters=["identity"])
    ids = [r.tool_id for r in results[:5]]
    assert any(t.startswith("user.") for t in ids)


def test_bm25_ranks_exact_terms(catalog):
    idx = BM25Index()
    idx.build([(t["id"], catalog.embedding_text(t)) for t in catalog.tools])
    hits = idx.search("restart service", top_n=5)
    assert hits and hits[0][0] == "it.restart_service"


def test_cross_encoder_prefers_chart_file():
    ce = LexicalCrossEncoder()
    ranked = ce.rerank(
        "bar chart image of sales data",
        [("bi.generate_chart", "Render a chart image PNG downloadable asset"),
         ("bi.create_visualization", "Build an interactive dashboard tile visualization")],
    )
    assert ranked[0][0] == "bi.generate_chart"


def test_rrf_fusion_merges():
    a = [("t1", 1.0), ("t2", 0.5)]
    b = [("t2", 1.0), ("t3", 0.5)]
    fused = dict(rrf_fuse(a, b))
    assert fused["t2"] > fused["t1"]  # appears high in both
