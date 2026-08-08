"""Console entry points declared in pyproject [project.scripts].

Each lazily imports its heavier dependency so the core install stays light and a
missing extra produces a clear, actionable message instead of an import crash.
"""
from __future__ import annotations

import sys
from pathlib import Path

_HARNESS = Path(__file__).resolve().parent.parent / "harness"


def serve() -> None:
    """tool-router-serve — run the FastAPI HTTP gateway (needs the [api] extra)."""
    try:
        import uvicorn
    except ImportError:
        sys.exit("tool-router-serve needs the API extra:  pip install 'intelligent-tool-router[api]'")
    host = "0.0.0.0"
    port = 8000
    uvicorn.run("app.main:app", host=host, port=port)


def bench() -> None:
    """tool-router-bench — run the scored benchmark (passes through argv)."""
    sys.path.insert(0, str(_HARNESS))
    import run_benchmark  # type: ignore

    run_benchmark.main()


def evaluate() -> None:
    """tool-router-eval — generalized harness over any catalog + queries (Phase 8)."""
    sys.path.insert(0, str(_HARNESS))
    try:
        import evaluate as _evaluate  # type: ignore
    except ImportError:
        sys.exit("The generalized evaluator (harness/evaluate.py) is not available in this build.")
    _evaluate.main()


def mcp() -> None:
    """tool-router-mcp — expose the router over MCP stdio (needs the [mcp] extra, Phase 3)."""
    try:
        from app.mcp_server import run_stdio
    except ImportError:
        sys.exit("tool-router-mcp needs the MCP extra:  pip install 'intelligent-tool-router[mcp]'")
    run_stdio()
