"""HTTP gateway client — route over the wire, get tools in your LLM's format.

Start the server first:  tool-router-serve   (or: uvicorn app.main:app)
Then:                    python examples/http_client.py
"""
import json
import urllib.request

URL = "http://localhost:8000/api/v1/route"


def route(query, fmt="anthropic"):
    body = json.dumps({"query": query, "format": fmt}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


if __name__ == "__main__":
    out = route("email last quarter's revenue chart to finance@corp.com", fmt="anthropic")
    print("selected:", [t["tool_id"] for t in out["selected_tools"]])
    print("tools[]  :", json.dumps(out.get("tools", []), indent=2)[:400])
