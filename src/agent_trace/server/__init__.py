"""Read-only local FastAPI server for agent-trace."""

from agent_trace.server.app import create_app

__all__ = ["create_app"]
