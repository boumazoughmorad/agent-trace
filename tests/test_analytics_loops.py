"""Tests for [ESTIMATE] loop and error burst detectors (positive and negative cases)."""

from __future__ import annotations

from agent_trace.analytics.loops import detect_loops
from agent_trace.schema import ErrorInfo, FileChange, Session, Step, ToolCall, ToolResult


def test_repeated_tool_call_positive_and_paginated_read_negative() -> None:
    session = Session(
        id="s",
        harness="antigravity",
        source_path="fake",
        steps=[
            # Paginated reads with DIFFERENT StartLine/EndLine -> must NOT trigger
            Step(
                id="s:0",
                seq=0,
                raw_line=1,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[
                    ToolCall(
                        name="view_file",
                        args={
                            "AbsolutePath": r"C:\Users\demo\big.py",
                            "StartLine": 1,
                            "EndLine": 50,
                        },
                    )
                ],
            ),
            Step(
                id="s:1",
                seq=1,
                raw_line=2,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[
                    ToolCall(
                        name="view_file",
                        args={
                            "AbsolutePath": r"C:\Users\demo\big.py",
                            "StartLine": 51,
                            "EndLine": 100,
                        },
                    )
                ],
            ),
            Step(
                id="s:2",
                seq=2,
                raw_line=3,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[
                    ToolCall(
                        name="view_file",
                        args={
                            "AbsolutePath": r"C:\Users\demo\big.py",
                            "StartLine": 101,
                            "EndLine": 150,
                        },
                    )
                ],
            ),
            # Identical tool + identical args 3x within window -> MUST trigger
            Step(
                id="s:3",
                seq=3,
                raw_line=4,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[ToolCall(name="run_command", args={"CommandLine": "pytest"})],
            ),
            Step(
                id="s:4",
                seq=4,
                raw_line=5,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[ToolCall(name="run_command", args={"CommandLine": "pytest"})],
            ),
            Step(
                id="s:5",
                seq=5,
                raw_line=6,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[ToolCall(name="run_command", args={"CommandLine": "pytest"})],
            ),
        ],
    )
    findings = detect_loops(session, repeat_threshold=3, repeat_window_steps=10)
    repeated = [f for f in findings if f.detector == "repeated_tool_call"]
    assert len(repeated) == 1
    assert repeated[0].start_step == 3
    assert repeated[0].end_step == 5
    assert repeated[0].count == 3


def test_repeated_file_edit_positive_and_below_threshold_negative() -> None:
    session = Session(
        id="s",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id=f"s:{seq}",
                seq=seq,
                raw_line=seq + 1,
                kind="tool_result",
                source="model",
                status="done",
                raw_type="GENERIC",
                tool_result=ToolResult(
                    file_changes=[FileChange(path=r"C:\Users\demo\app.py", action="edit")]
                ),
            )
            for seq in (1, 3, 5)
        ]
        + [
            Step(
                id="s:6",
                seq=6,
                raw_line=7,
                kind="tool_result",
                source="model",
                status="done",
                raw_type="GENERIC",
                tool_result=ToolResult(
                    file_changes=[FileChange(path=r"C:\Users\demo\once.py", action="edit")]
                ),
            )
        ],
    )
    findings = detect_loops(session, edit_threshold=3)
    edits = [f for f in findings if f.detector == "repeated_file_edit"]
    assert len(edits) == 1
    assert edits[0].start_step == 1
    assert edits[0].end_step == 5
    assert edits[0].count == 3
    assert "demo" not in edits[0].summary


def test_error_burst_positive_and_spread_negative() -> None:
    burst = Session(
        id="s1",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id=f"s1:{seq}",
                seq=seq,
                raw_line=seq + 1,
                kind="error",
                source="system",
                status="done",
                raw_type="ERROR_MESSAGE",
                error=ErrorInfo(code=2, message="secret-error-text"),
            )
            for seq in (10, 12, 14)
        ],
    )
    findings = detect_loops(burst, error_threshold=3, error_window_steps=10)
    bursts = [f for f in findings if f.detector == "error_burst"]
    assert len(bursts) == 1
    assert bursts[0].start_step == 10
    assert bursts[0].end_step == 14
    assert "secret-error-text" not in bursts[0].summary

    spread = Session(
        id="s2",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id=f"s2:{seq}",
                seq=seq,
                raw_line=seq + 1,
                kind="error",
                source="system",
                status="done",
                raw_type="ERROR_MESSAGE",
                error=ErrorInfo(code=2, message="err"),
            )
            for seq in (0, 20, 40)
        ],
    )
    assert [
        f
        for f in detect_loops(spread, error_threshold=3, error_window_steps=10)
        if f.detector == "error_burst"
    ] == []


def test_loop_detectors_do_not_cross_segments() -> None:
    """Repeats split across segments (restart) must not aggregate into a single loop finding."""
    session = Session(
        id="seg-loop",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id="s:1",
                seq=1,
                segment=0,
                raw_line=1,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[ToolCall(name="run_command", args={"CommandLine": "pytest"})],
            ),
            Step(
                id="s:2",
                seq=2,
                segment=0,
                raw_line=2,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[ToolCall(name="run_command", args={"CommandLine": "pytest"})],
            ),
            Step(
                id="s:1#2",
                seq=1,
                segment=1,
                raw_line=3,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                tool_calls=[ToolCall(name="run_command", args={"CommandLine": "pytest"})],
            ),
        ],
    )
    assert detect_loops(session, repeat_threshold=3, repeat_window_steps=10) == []
