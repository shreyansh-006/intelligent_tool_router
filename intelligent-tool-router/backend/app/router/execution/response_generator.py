"""ResponseGenerator — aggregate step outputs into a final natural-language reply.

Turns the executed plan into the spec's final response ("Sales report generated
and emailed successfully"). Deterministic, template-based (no LLM needed); an
LLM provider can be plugged in later for richer phrasing.
"""
from __future__ import annotations

from typing import Any, Dict, List


class ResponseGenerator:
    def empty(self, response) -> str:
        if response.out_of_scope:
            return ("No enterprise tool applies to this request — it looks like "
                    "general knowledge, so no tool was invoked.")
        return "No tools were selected for this request."

    def summarize(self, response, results: List[Dict[str, Any]]) -> str:
        if not results:
            return "No tools were executed."
        parts = []
        for r in results:
            verb = self._verb(r["tool_id"])
            if r["status"] == "failed":
                parts.append(f"{verb} failed after {r['attempts']} attempt(s) (fell back)")
            else:
                parts.append(verb)
        ok = sum(1 for r in results if r["status"] == "ok")
        sim = sum(1 for r in results if r.get("simulated"))
        summary = "; ".join(parts)
        tail = " [execution simulated]" if sim else ""
        return f"Completed {ok}/{len(results)} step(s): {summary}.{tail}"

    @staticmethod
    def _verb(tool_id: str) -> str:
        t = tool_id.lower()
        if any(k in t for k in ("email", "send", "slack", "sms", "teams", "message")):
            return "sent the message"
        if any(k in t for k in ("chart", "visualization", "graph")):
            return "generated the chart"
        if any(k in t for k in ("revenue", "report", "earnings")):
            return "pulled the report"
        if any(k in t for k in ("csv", "excel", "export")):
            return "exported the data"
        if "restart" in t:
            return "restarted the service"
        return f"ran {tool_id}"
