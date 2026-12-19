"""Unified versioned analytics report combining all analytics modules."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from agent_trace.analytics.files import FileStats, compute_file_stats
from agent_trace.analytics.loops import LoopFinding, detect_loops
from agent_trace.analytics.timeline import TimelineStats, compute_timeline
from agent_trace.analytics.tokens import ModelPricing, TokenStats, compute_token_stats
from agent_trace.analytics.tools import ToolStats, compute_tool_stats
from agent_trace.schema import Session


class SessionReport(BaseModel):
    """Versioned JSON output contract for ``agent-trace analyze --json``."""

    schemaVersion: Literal[1] = 1
    session_id: str
    harness: str
    format_version_hint: str | None = None
    timeline: TimelineStats
    tools: ToolStats
    files: FileStats
    loops: list[LoopFinding] = Field(default_factory=list)
    tokens: TokenStats
    warnings_by_code: dict[str, int] = Field(default_factory=dict)


def analyze_session(
    session: Session,
    *,
    idle_threshold_seconds: int = 300,
    pricing: dict[str, ModelPricing] | None = None,
    redact_home: bool = True,
    repeat_threshold: int = 3,
    repeat_window_steps: int = 10,
    edit_threshold: int = 3,
    error_threshold: int = 3,
    error_window_steps: int = 10,
) -> SessionReport:
    """Run all v1 analytics modules over a parsed ``Session``."""
    timeline = compute_timeline(session, idle_threshold_seconds=idle_threshold_seconds)
    tools = compute_tool_stats(session, timeline)
    files = compute_file_stats(session, redact_home=redact_home)
    loops = detect_loops(
        session,
        repeat_threshold=repeat_threshold,
        repeat_window_steps=repeat_window_steps,
        edit_threshold=edit_threshold,
        error_threshold=error_threshold,
        error_window_steps=error_window_steps,
    )
    tokens = compute_token_stats(session, pricing=pricing)

    warnings_by_code: dict[str, int] = {}
    for w in session.warnings:
        warnings_by_code[w.code] = warnings_by_code.get(w.code, 0) + 1

    return SessionReport(
        session_id=session.id,
        harness=session.harness,
        format_version_hint=session.format_version_hint,
        timeline=timeline,
        tools=tools,
        files=files,
        loops=loops,
        tokens=tokens,
        warnings_by_code=dict(sorted(warnings_by_code.items())),
    )
