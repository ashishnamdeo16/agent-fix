"""Agent Service: the LangGraph workflow and multi-agent roles.

Roles (Planner, Debug, Patch, Critic, Retry Planner) behind uniform interfaces;
graph nodes/edges/state in ``app.agents.graph``; provider router and clients in
``app.agents.llm``; prompt templates in ``app.agents.prompts`` (Phase 4).
"""
