"""Tests for tool statistics analytics."""

from __future__ import annotations

from agent_trace.analytics.timeline import compute_timeline
from agent_trace.analytics.tools import compute_tool_stats
from agent_trace.schema import ErrorInfo, Session, Step, ToolCall, ToolResult


def test_tool_stats_counts_failures_parallel_and_slowest() -> None:
    session = Session(
        id="s",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id="s:0",
                seq=0,
                raw_line=1,
                kind="assistant",
                source="model",
                status="done",
                created_at="2026-12-19T10:00:00Z",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[
                    ToolCall(name="run_command", args={}, paired_step_seq=1),
                    ToolCall(name="run_command", args={}, paired_step_seq=2),
                ],
            ),
            Step(
                id="s:1",
                seq=1,
                raw_line=2,
                kind="tool_result",
                source="model",
                status="done",
                created_at="2026-12-19T10:00:05Z",
                raw_type="GENERIC",
                tool_result=ToolResult(category="command", exit_code=0),
            ),
            Step(
                id="s:2",
                seq=2,
                raw_line=3,
                kind="tool_result",
                source="model",
                status="done",
                created_at="2026-12-19T10:00:35Z",
                raw_type="GENERIC",
                tool_result=ToolResult(category="command", exit_code=1),
            ),
            Step(
                id="s:3",
                seq=3,
                raw_line=4,
                kind="assistant",
                source="model",
                status="done",
                created_at="2026-12-19T10:00:36Z",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[ToolCall(name="read_file", args={}, paired_step_seq=4)],
            ),
            Step(
                id="s:4",
                seq=4,
                raw_line=5,
                kind="tool_result",
                source="model",
                status="done",
                created_at="2026-12-19T10:00:37Z",
                raw_type="GENERIC",
                tool_result=ToolResult(category="file_read"),
            ),
            Step(
                id="s:5",
                seq=5,
                raw_line=6,
                kind="error",
                source="system",
                status="done",
                created_at="2026-12-19T10:00:38Z",
                raw_type="ERROR_MESSAGE",
                error=ErrorInfo(code=2, message="boom"),
            ),
        ],
    )
    tl = compute_timeline(session)
    stats = compute_tool_stats(session, tl, slowest_n=2)

    assert stats.total_calls == 3
    assert stats.error_step_count == 1
    assert stats.multi_call_turn_count == 1
    assert stats.max_calls_per_turn == 2
    assert stats.calls_per_turn_distribution == {"1": 1, "2": 1}

    by_name = {t.name: t for t in stats.by_tool}
    assert by_name["run_command"].calls == 2
    assert by_name["run_command"].successes == 1
    assert by_name["run_command"].failures == 1
    assert by_name["read_file"].calls == 1
    assert by_name["read_file"].successes == 1
    assert by_name["read_file"].failures == 0

    assert len(stats.slowest_steps) == 2
    assert stats.slowest_steps[0].seq == 2
    assert stats.slowest_steps[0].delta_seconds == 30
