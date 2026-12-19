"""Google Antigravity JSONL transcript adapter."""

from agent_trace.adapters.antigravity.discovery import (
    DEFAULT_ROOTS,
    SessionRef,
    discover_sessions,
)
from agent_trace.adapters.antigravity.parser import parse_session

__all__ = ["DEFAULT_ROOTS", "SessionRef", "discover_sessions", "parse_session"]
