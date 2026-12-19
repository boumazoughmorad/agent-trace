"""Tests for the harness-agnostic internal Pydantic schema."""

from __future__ import annotations

from agent_trace.schema import (
    ArtifactRef,
    BackgroundTask,
    ErrorInfo,
    FileChange,
    LineRange,
    ParseWarning,
    Session,
    Step,
    ThinkingBlock,
    TokenUsage,
    ToolCall,
    ToolResult,
)


def test_minimal_step_defaults() -> None:
    step = Step(
        id="sess-1:0",
        seq=0,
        raw_line=1,
        kind="user",
        source="user",
        status="done",
        raw_type="USER_INPUT",
    )
    assert step.text is None
    assert step.thinking is None
    assert step.model is None
    assert step.usage is None
    assert step.tool_calls == []
    assert step.tool_result is None
    assert step.error is None
    assert step.truncated_fields == []
    assert step.extra == {}


def test_step_model_and_token_usage_round_trip() -> None:
    step = Step(
        id="sess-1:1",
        seq=1,
        raw_line=2,
        kind="assistant",
        source="model",
        status="done",
        raw_type="PLANNER_RESPONSE",
        model="demo-model",
        usage=TokenUsage(input_tokens=100, output_tokens=20, cache_read_tokens=50),
    )
    restored = Step.model_validate_json(step.model_dump_json())
    assert restored.model == "demo-model"
    assert restored.usage is not None
    assert restored.usage.input_tokens == 100
    assert restored.usage.output_tokens == 20
    assert restored.usage.cache_read_tokens == 50


def test_step_preserves_extra_losslessly() -> None:
    payload = {"nested": {"flag": True, "items": [1, 2, 3]}, "unknown_field": "hello"}
    step = Step(
        id="sess-1:5",
        seq=5,
        raw_line=6,
        kind="unknown",
        source="system",
        status="unknown",
        raw_type="FUTURE_EVENT",
        extra=payload,
    )
    raw_json = step.model_dump_json()
    restored = Step.model_validate_json(raw_json)
    assert restored.extra == payload
    assert restored.raw_type == "FUTURE_EVENT"
    assert restored.kind == "unknown"


def test_full_session_json_round_trip() -> None:
    session = Session(
        id="demo-session-1",
        harness="antigravity",
        data_variant="antigravity-ide",
        source_path="C:\\Users\\demo\\project\\.system_generated\\logs\\transcript_full.jsonl",
        started_at="2026-08-27T08:00:00Z",
        ended_at="2026-08-27T08:05:10Z",
        inferred_workspace="C:\\Users\\demo\\project",
        format_version_hint="aug27-style",
        artifacts=[
            ArtifactRef(
                filename="implementation_plan.md",
                summary="Plan summary",
                updated_at="2026-08-27T08:04:00Z",
                user_facing=True,
                request_feedback=True,
            )
        ],
        background_tasks=[
            BackgroundTask(
                step_seq=3,
                log_path="tasks/task-3.log",
                message_id="msg-1",
                message_title="Task completed",
                completed_at="2026-08-27T08:02:15.123456Z",
                result_step_seq=4,
            )
        ],
        warnings=[
            ParseWarning(
                code="OUT_OF_ORDER_STEP",
                message="step_index moved backward",
                raw_line=4,
                step_seq=2,
            )
        ],
        steps=[
            Step(
                id="demo-session-1:0",
                seq=0,
                raw_line=1,
                kind="user",
                source="user",
                status="done",
                created_at="2026-08-27T08:00:00Z",
                raw_type="USER_INPUT",
                text="Hello",
            ),
            Step(
                id="demo-session-1:1",
                seq=1,
                raw_line=2,
                kind="assistant",
                source="model",
                status="done",
                created_at="2026-08-27T08:00:05Z",
                raw_type="PLANNER_RESPONSE",
                thinking=ThinkingBlock(text="Let's read the file.", truncated=False),
                tool_calls=[
                    ToolCall(
                        name="view_file",
                        args={"AbsolutePath": "C:\\Users\\demo\\project\\app.py"},
                        paired_step_seq=2,
                    )
                ],
            ),
            Step(
                id="demo-session-1:2",
                seq=2,
                raw_line=3,
                kind="tool_result",
                source="model",
                status="done",
                created_at="2026-08-27T08:00:06Z",
                raw_type="VIEW_FILE",
                tool_result=ToolResult(
                    paired_call_index=0,
                    category="file_read",
                    output="print('ok')",
                    is_async=False,
                    file_changes=[
                        FileChange(
                            path="C:\\Users\\demo\\project\\app.py",
                            action="read",
                            line_range=LineRange(start=1, end=10),
                        )
                    ],
                ),
            ),
            Step(
                id="demo-session-1:3",
                seq=3,
                raw_line=4,
                kind="error",
                source="system",
                status="done",
                created_at="2026-08-27T08:00:10Z",
                raw_type="ERROR_MESSAGE",
                text="Error: something failed",
                error=ErrorInfo(code=2, message="something failed"),
            ),
        ],
    )

    encoded = session.model_dump_json()
    decoded = Session.model_validate_json(encoded)
    assert decoded == session
    assert decoded.steps[2].tool_result is not None
    assert decoded.steps[2].tool_result.file_changes[0].action == "read"
    assert decoded.steps[3].error is not None
    assert decoded.steps[3].error.code == 2
