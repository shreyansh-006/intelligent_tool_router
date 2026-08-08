"""baseline_router.py — a deliberately simple reference router.

Participants should REPLACE `Router.route(...)` with their own implementation
(embeddings, intent clustering, LLM re-ranking, dynamic-K gating, etc.). This
naive keyword+cluster version exists only so the harness runs end-to-end out of
the box and gives you a score to beat.

Contract the harness depends on:

    router = Router(catalog_dict)
    result = router.route(query, context=None)

`result` must be a dict:
    {
      "selected_tools": [tool_id, ...],        # the K schemas you'd inject
      "plan": [tool_id, tool_id, ...],         # ordered call plan (may repeat ids)
      "clarify": bool,                          # True => you asked instead of acting
      "clarify_question": str | None
    }
"""
import re
from collections import defaultdict


CLUSTER_KEYWORDS = {
    "finance": ["revenue", "invoice", "earnings", "pnl", "p&l", "expense", "payment", "budget", "cash", "tax"],
    "communication": ["email", "slack", "sms", "teams", "message", "notify", "send"],
    "analytics": ["chart", "sql", "query", "dashboard", "metric", "visualiz", "graph"],
    "hr": ["employee", "payroll", "pto", "time off", "reimburse", "org chart", "ssn"],
    "identity": ["user", "profile", "member", "account"],
    "it_devops": ["service", "deploy", "incident", "ticket", "rollback", "scale", "health", "500", "outage"],
    "crm": ["customer", "lead", "opportunity", "pipeline", "sales call"],
    "calendar": ["meeting", "calendar", "event", "slot", "schedule", "availab"],
    "documents": ["document", "file", "upload", "share", "convert", "dms"],
    "cloud_storage": ["s3", "bucket", "blob", "object", "key"],
    "marketing": ["campaign", "segment", "blast", "audience"],
    "legal": ["contract", "signature", "sign", "compliance"],
    "data_export": ["export", "csv", "excel", "xlsx", "spreadsheet", "report"],
}


class Router:
    def __init__(self, catalog):
        self.catalog = catalog
        self.tools = catalog["tools"]
        self.by_cluster = defaultdict(list)
        for t in self.tools:
            self.by_cluster[t["cluster"]].append(t)

    def _score_clusters(self, q):
        q = q.lower()
        scores = {}
        for cluster, kws in CLUSTER_KEYWORDS.items():
            s = sum(1 for kw in kws if kw in q)
            if s:
                scores[cluster] = s
        return scores

    def _score_tool(self, tool, q):
        q = q.lower()
        toks = set(re.findall(r"[a-z0-9]+", tool["name"] + " " + tool["description"]))
        overlap = sum(1 for w in re.findall(r"[a-z0-9]+", q) if w in toks)
        # prefer current over deprecated as a tie-break
        if tool.get("deprecated"):
            overlap -= 1
        return overlap

    def route(self, query, context=None):
        clusters = self._score_clusters(query)
        if not clusters:
            return {"selected_tools": [], "plan": [], "clarify": False,
                    "clarify_question": None}

        # keep the top clusters, then rank tools within them
        top = sorted(clusters, key=clusters.get, reverse=True)[:3]
        candidates = [t for c in top for t in self.by_cluster[c]]
        ranked = sorted(candidates, key=lambda t: self._score_tool(t, query), reverse=True)

        # naive dynamic-K: keep tools within 1 point of the best score, cap at 6
        if not ranked:
            return {"selected_tools": [], "plan": [], "clarify": True,
                    "clarify_question": "Could you clarify what you'd like me to do?"}
        best = self._score_tool(ranked[0], query)
        selected = [t["id"] for t in ranked if self._score_tool(t, query) >= best - 1][:6]
        return {"selected_tools": selected, "plan": selected[:1], "clarify": False,
                "clarify_question": None}
