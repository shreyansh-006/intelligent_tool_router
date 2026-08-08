"""Execution layer — turns a routing plan into executed steps + a final response.

Execution is simulated and clearly labeled; see ``handlers.py`` and the README
"What is real vs mocked" section.
"""
from app.router.execution.executor import execute_plan

__all__ = ["execute_plan"]
