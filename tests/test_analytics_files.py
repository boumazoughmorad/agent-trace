"""Tests for file touch analytics."""

from __future__ import annotations

from agent_trace.analytics.files import compute_file_stats
from agent_trace.schema import FileChange, Session, Step, ToolResult


def test_file_stats_aggregates_counts_and_first_last_step() -> None:
    path_a = r"C:\Users\demo\project\app.py"
    path_b = r"C:\Users\demo\project\new.py"
    session = Session(
        id="s",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id="s:1",
                seq=1,
                raw_line=1,
                kind="tool_result",
                source="model",
                status="done",
                raw_type="GENERIC",
                tool_result=ToolResult(file_changes=[FileChange(path=path_a, action="read")]),
            ),
            Step(
                id="s:3",
                seq=3,
                raw_line=2,
                kind="tool_result",
                source="model",
                status="done",
                raw_type="GENERIC",
                tool_result=ToolResult(file_changes=[FileChange(path=path_a, action="edit")]),
            ),
            Step(
                id="s:5",
                seq=5,
                raw_line=3,
                kind="tool_result",
                source="model",
                status="done",
                raw_type="GENERIC",
                tool_result=ToolResult(file_changes=[FileChange(path=path_a, action="edit")]),
            ),
            Step(
                id="s:6",
                seq=6,
                raw_line=4,
                kind="tool_result",
                source="model",
                status="done",
                raw_type="GENERIC",
                tool_result=ToolResult(file_changes=[FileChange(path=path_b, action="write")]),
            ),
        ],
    )
    stats = compute_file_stats(session, redact_home=True)
    assert stats.total_read == 1
    assert stats.total_edited == 2
    assert stats.total_written == 1
    assert len(stats.files) == 2

    by_path = {f.path: f for f in stats.files}
    fa = by_path[r"<HOME>\project\app.py"]
    assert fa.read_count == 1
    assert fa.edit_count == 2
    assert fa.write_count == 0
    assert fa.first_step == 1
    assert fa.last_step == 5

    fb = by_path[r"<HOME>\project\new.py"]
    assert fb.write_count == 1
    assert fb.first_step == 6
    assert fb.last_step == 6
