"""Agentic layer: analyzer, reasoner, validator, planner + optional LLM client.

The engine is deterministic-first. Each "agent" is a reasoning stage that runs
locally at $0. The optional Bedrock LLM client (``llm_client``) can enhance the
analyzer/reasoner when enabled, but the system routes fully without it.
"""
