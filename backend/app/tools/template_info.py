"""A deterministic tool that documents this starter template."""

from __future__ import annotations

from langchain_core.tools import tool

TEMPLATE_INFO = (
    "This template uses FastAPI for the backend, a Vite React SPA for the "
    "frontend, and LangGraph for the agent loop. Extend it by adding safe tools "
    "under app/tools, graph nodes under app/graphs, and feature UI under "
    "frontend/src/features. PostgreSQL persistence and LangGraph checkpoints are "
    "intentionally deferred from the first milestone."
)


@tool
def get_template_info() -> str:
    """Return static architecture and extension guidance for this template."""

    return TEMPLATE_INFO
