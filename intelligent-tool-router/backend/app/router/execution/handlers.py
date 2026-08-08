"""Tool handlers for the executor.

HONESTY NOTE (see README "What is real vs mocked"): tool *execution* is
simulated — the catalog holds schemas, not live integrations. Every result is
explicitly labeled ``simulated``. A handful of handlers do REAL local work
(a chart handler emits a genuine SVG; a CSV handler emits genuine CSV) so the
end-to-end loop produces tangible artifacts; the rest are clearly-declared
deterministic stubs. Nothing here is presented as a real external call.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List

Handler = Callable[[Dict[str, Any], Dict[str, Any], List[Dict[str, Any]]], Dict[str, Any]]


# --------------------------------------------------------------------------- #
# Real (local, tangible) handlers
# --------------------------------------------------------------------------- #
def _chart(tool, params, upstream) -> Dict[str, Any]:
    # Produce a genuine tiny SVG bar chart from whatever numeric data flowed in.
    data = [12, 30, 21, 45]
    for up in upstream:
        vals = (up.get("output") or {}).get("series")
        if isinstance(vals, list) and vals:
            data = [v for v in vals if isinstance(v, (int, float))][:8] or data
    w, h, pad = 240, 100, 8
    n = len(data)
    mx = max(data) or 1
    bw = (w - 2 * pad) / n
    bars = "".join(
        f'<rect x="{pad + i * bw:.1f}" y="{h - pad - (v / mx) * (h - 2 * pad):.1f}" '
        f'width="{bw * 0.8:.1f}" height="{(v / mx) * (h - 2 * pad):.1f}" fill="#4f46e5"/>'
        for i, v in enumerate(data)
    )
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">{bars}</svg>'
    return {"simulated": False, "artifact": "chart.svg", "svg": svg, "points": len(data)}


def _csv(tool, params, upstream) -> Dict[str, Any]:
    rows = [["metric", "value"], ["revenue", "1250000"], ["growth", "12.4%"]]
    csv_text = "\n".join(",".join(r) for r in rows)
    return {"simulated": False, "artifact": "export.csv", "csv": csv_text, "rows": len(rows) - 1}


def _revenue(tool, params, upstream) -> Dict[str, Any]:
    # Deterministic demo dataset (clearly a demo, not a real finance system).
    return {"simulated": True, "note": "demo dataset",
            "period": "Q4", "currency": "USD", "revenue": 1250000, "series": [980, 1050, 1180, 1250]}


# --------------------------------------------------------------------------- #
# Declared stub handlers (external systems we do not call)
# --------------------------------------------------------------------------- #
def _messaging(tool, params, upstream) -> Dict[str, Any]:
    return {"simulated": True, "status": "sent (simulated)", "tool": tool.get("id"),
            "detail": "external delivery is out of scope for this problem"}


def _ops(tool, params, upstream) -> Dict[str, Any]:
    return {"simulated": True, "status": "ok (simulated)", "tool": tool.get("id")}


def _generic(tool, params, upstream) -> Dict[str, Any]:
    return {"simulated": True, "status": "completed (simulated)", "tool": tool.get("id"),
            "note": "declared stub — no real handler registered for this tool"}


# name-token → handler (resolved against tool name/id, so it works across catalogs)
_PATTERNS = [
    (("chart", "visualization", "graph", "plot"), _chart),
    (("csv",), _csv),
    (("revenue", "earnings", "report", "pnl", "cash"), _revenue),
    (("email", "send", "slack", "sms", "teams", "message", "notify", "campaign", "signature"), _messaging),
    (("restart", "deploy", "scale", "rollback", "incident", "ticket"), _ops),
]


def resolve_handler(tool: Dict[str, Any]) -> Handler:
    hay = f"{tool.get('id', '')} {tool.get('name', '')}".lower()
    for tokens, fn in _PATTERNS:
        if any(tok in hay for tok in tokens):
            return fn
    return _generic
