"""In-process SDK usage — the router as a library, zero network, zero deps.

    python examples/sdk_inprocess.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tool_router import ToolRouter  # noqa: E402

router = ToolRouter.from_catalog_file("data/tools_catalog.json")

result = router.route("pull last quarter's revenue and email the chart to finance@corp.com")
print("selected :", result.tool_ids)
print("plan     :", result.plan)
print("savings  :", f"{result.token_savings['savings_percent']:.1f}%")

# Hand the selected subset straight to your OpenAI client:
openai_tools = router.route("restart the payments service twice", format="openai").tools
print("openai   :", [t["function"]["name"] for t in openai_tools])
