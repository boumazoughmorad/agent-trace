"""Tests for the tolerant Google Antigravity JSONL parser."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_trace.adapters.antigravity.parser import parse_session

FIXTURES = Path(__file__).parent / "fixtures" / "antigravity"


def _warning_codes(warnings: list[object]) -> list[str]:
    return [getattr(w, "code") for w in warnings]  # noqa: B009


def test_parse_jul_style_bare_folder() -> None:
    session = parse_session(FIXTURES / "jul-style")
    assert session.harness == "antigravity"
    assert session.started_at == "2026-07-11T10:00:00Z"
    assert session.ended_at == "2026-07-11T10:00:10Z"
    assert [s.seq for s in session.steps] == [0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11]
    assert "STEP_INDEX_GAP" in _warning_codes(session.warnings)

    # KNOWLEDGE_ARTIFACTS has no content field
    ka = next(s for s in session.steps if s.raw_type == "KNOWLEDGE_ARTIFACTS")
    assert ka.kind == "system"
    assert ka.text is None

    # EPHEMERAL_MESSAGE preserved
    ep = next(s for s in session.steps if s.raw_type == "EPHEMERAL_MESSAGE")
    assert ep.kind == "system"

    # list_dir -> LIST_DIRECTORY paired with FileChange(action="list")
    ld = next(s for s in session.steps if s.raw_type == "LIST_DIRECTORY")
    assert ld.tool_result is not None
    assert ld.tool_result.category == "dir_list"
    assert ld.tool_result.file_changes[0].action == "list"

    # view_file -> VIEW_FILE paired with FileChange(action="read", line_range)
    vf = next(s for s in session.steps if s.raw_type == "VIEW_FILE")
    assert vf.tool_result is not None
    assert vf.tool_result.file_changes[0].action == "read"
    assert vf.tool_result.file_changes[0].line_range is not None
    assert vf.tool_result.file_changes[0].line_range.start == 1
    assert vf.tool_result.file_changes[0].line_range.end == 20

    # schedule -> GENERIC with status RUNNING
    gen = next(s for s in session.steps if s.raw_type == "GENERIC")
    assert gen.tool_result is not None
    assert gen.tool_result.is_async is True


def test_parse_aug26_style_checkpoint_and_error() -> None:
    session = parse_session(FIXTURES / "aug26-style")
    assert any(s.kind == "checkpoint" for s in session.steps)

    gs = next(s for s in session.steps if s.raw_type == "GREP_SEARCH")
    assert gs.tool_result is not None
    assert gs.tool_result.category == "search"
    assert gs.tool_result.file_changes[0].action == "search"

    ca = next(s for s in session.steps if s.raw_type == "CODE_ACTION")
    assert ca.tool_result is not None
    assert ca.tool_result.file_changes[0].action == "write"

    err = next(s for s in session.steps if s.kind == "error")
    assert err.error is not None
    assert err.error.code == 2
    assert err.error.message == "rate limit exceeded"


def test_parse_aug27_style_brain_folder_with_aux() -> None:
    session = parse_session(FIXTURES / "aug27-style")
    assert session.source_path.endswith("transcript_full.jsonl")

    rc_done = next(s for s in session.steps if s.seq == 3)
    assert rc_done.tool_result is not None
    assert rc_done.tool_result.category == "command"
    assert rc_done.tool_result.exit_code == 0
    assert rc_done.tool_result.is_async is False

    rc_run = next(s for s in session.steps if s.seq == 5)
    assert rc_run.tool_result is not None
    assert rc_run.tool_result.is_async is True
    assert rc_run.tool_result.exit_code is None
    assert rc_run.tool_result.task_log_ref is not None
    assert rc_run.tool_result.task_log_ref.endswith("task-5.log")

    ca = next(s for s in session.steps if s.seq == 8)
    assert ca.tool_result is not None
    assert ca.tool_result.file_changes[0].action == "edit"

    assert len(session.background_tasks) == 1
    task = session.background_tasks[0]
    assert task.step_seq == 5
    assert task.message_id == "msg-demo-0001"
    assert task.message_title == "Background pytest completed"
    assert task.completed_at == "2026-08-27T08:00:20.123456Z"
    assert task.log_path is not None and task.log_path.endswith("task-5.log")
    assert task.result_step_seq == 6

    artifacts = {a.filename: a for a in session.artifacts}
    assert "implementation_plan.md" in artifacts
    assert artifacts["implementation_plan.md"].request_feedback is True
    assert "walkthrough.md" in artifacts
    assert artifacts["walkthrough.md"].request_feedback is None


def test_parse_out_of_order_sorts_before_pairing() -> None:
    session = parse_session(FIXTURES / "out-of-order")
    assert [s.seq for s in session.steps] == [0, 1, 2, 3]
    assert "OUT_OF_ORDER_STEP" in _warning_codes(session.warnings)

    assistant = session.steps[1]
    assert assistant.tool_calls[0].paired_step_seq == 2
    result = session.steps[2]
    assert result.tool_result is not None
    assert result.tool_result.paired_call_index == 0
    assert result.tool_result.file_changes[0].path.endswith("hello.py")


def test_parse_short_transcript_only_normalizes_and_flags_truncation() -> None:
    session = parse_session(FIXTURES / "short-transcript-only")
    codes = set(_warning_codes(session.warnings))
    assert "FALLBACK_SHORT_TRANSCRIPT" in codes
    assert "STRINGIFIED_ARGS_NORMALIZED" in codes
    assert "TRUNCATED_CONTENT" in codes

    user = session.steps[0]
    assert "content" in user.truncated_fields

    assistant = session.steps[1]
    args = assistant.tool_calls[0].args
    assert args["Overwrite"] is True
    assert args["ArtifactMetadata"] == {"userFacing": True}
    assert args["TargetFile"] == r"C:\Users\demo\project\out.txt"
    assert "tool_calls" in assistant.truncated_fields


def test_parse_malformed_and_unknown_resilient() -> None:
    session = parse_session(FIXTURES / "malformed-and-unknown")
    codes = set(_warning_codes(session.warnings))
    assert "BAD_JSON_LINE" in codes
    assert "UNKNOWN_TYPE" in codes
    assert "UNPAIRED_TOOL_CALL" in codes

    unk = next(s for s in session.steps if s.raw_type == "FUTURE_EVENT")
    assert unk.kind == "unknown"
    assert unk.extra["custom_flag"] is True
    assert unk.extra["nested"] == {"a": 1}

    # Missing optional created_at is allowed
    missing_ts = next(s for s in session.steps if s.seq == 2)
    assert missing_ts.created_at is None
    assert missing_ts.text is None


def test_parse_handles_utf8_bom_and_multi_call_mismatch(tmp_path: Path) -> None:
    lines = [
        json.dumps(
            {
                "step_index": 0,
                "type": "PLANNER_RESPONSE",
                "source": "MODEL",
                "status": "DONE",
                "created_at": "2026-08-27T09:00:00Z",
                "tool_calls": [
                    {"name": "view_file", "args": {"AbsolutePath": r"C:\Users\demo\a.py"}},
                    {"name": "view_file", "args": {"AbsolutePath": r"C:\Users\demo\b.py"}},
                ],
            }
        ),
        json.dumps(
            {
                "step_index": 1,
                "type": "VIEW_FILE",
                "source": "MODEL",
                "status": "DONE",
                "created_at": "2026-08-27T09:00:01Z",
                "content": "a",
            }
        ),
    ]
    tf = tmp_path / "transcript_full.jsonl"
    tf.write_bytes(b"\xef\xbb\xbf" + "\n".join(lines).encode("utf-8"))

    session = parse_session(tmp_path)
    assert len(session.steps) == 2
    assert session.steps[0].tool_calls[0].paired_step_seq == 1
    assert session.steps[0].tool_calls[1].paired_step_seq is None
    assert "UNPAIRED_TOOL_CALL" in _warning_codes(session.warnings)


def test_parse_missing_transcript_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        parse_session(tmp_path)


def test_parse_dec_style_multi_call_and_token_extras() -> None:
    session = parse_session(FIXTURES / "dec-style")
    assert session.format_version_hint == "dec-style"
    assert session.warnings == []
    assert len(session.steps) == 8

    first_assistant = next(s for s in session.steps if s.seq == 1)
    assert first_assistant.model == "demo-model"
    assert first_assistant.usage is not None
    assert first_assistant.usage.input_tokens == 1200
    assert first_assistant.usage.output_tokens == 80
    assert first_assistant.usage.cache_read_tokens == 400
    assert "model" not in first_assistant.extra
    assert "input_tokens" not in first_assistant.extra
    assert [c.paired_step_seq for c in first_assistant.tool_calls] == [2, 3]

    read_res = next(s for s in session.steps if s.seq == 2)
    assert read_res.tool_result is not None
    assert read_res.tool_result.file_changes[0].action == "read"
    assert read_res.tool_result.file_changes[0].path.endswith("config.py")

    write_res = next(s for s in session.steps if s.seq == 3)
    assert write_res.tool_result is not None
    assert write_res.tool_result.file_changes[0].action == "write"
    assert write_res.tool_result.file_changes[0].path.endswith("helper.py")

    edit_res = next(s for s in session.steps if s.seq == 5)
    assert edit_res.tool_result is not None
    assert edit_res.tool_result.file_changes[0].action == "edit"

    cmd_res = next(s for s in session.steps if s.seq == 6)
    assert cmd_res.tool_result is not None
    assert cmd_res.tool_result.exit_code == 0


def test_parse_loads_untruncated_output_from_steps_and_tasks(tmp_path: Path) -> None:
    logs_dir = tmp_path / ".system_generated" / "logs"
    steps_dir = tmp_path / ".system_generated" / "steps" / "1"
    tasks_dir = tmp_path / ".system_generated" / "tasks"
    logs_dir.mkdir(parents=True)
    steps_dir.mkdir(parents=True)
    tasks_dir.mkdir(parents=True)

    (steps_dir / "output.txt").write_text("FULL_STEP_OUTPUT", encoding="utf-8")
    (tasks_dir / "task-2.log").write_text("FULL_TASK_LOG", encoding="utf-8")

    records = [
        {
            "step_index": 0,
            "type": "PLANNER_RESPONSE",
            "source": "MODEL",
            "status": "DONE",
            "created_at": "2026-12-19T12:00:00Z",
            "tool_calls": [
                {"name": "run_command", "args": {"CommandLine": "echo hi"}},
                {"name": "run_command", "args": {"CommandLine": "echo bg"}},
            ],
        },
        {
            "step_index": 1,
            "type": "GENERIC",
            "source": "MODEL",
            "status": "DONE",
            "created_at": "2026-12-19T12:00:01Z",
            "content": "head\n<truncated 100 bytes>\ntail",
            "truncated_fields": ["content"],
        },
        {
            "step_index": 2,
            "type": "RUN_COMMAND",
            "source": "MODEL",
            "status": "RUNNING",
            "created_at": "2026-12-19T12:00:02Z",
            "content": "head\n<truncated 200 bytes>\ntail",
            "truncated_fields": ["content", "other"],
        },
    ]
    (logs_dir / "transcript_full.jsonl").write_text(
        "\n".join(json.dumps(r) for r in records),
        encoding="utf-8",
    )

    session = parse_session(tmp_path)
    step1 = next(s for s in session.steps if s.seq == 1)
    assert step1.tool_result is not None
    assert step1.tool_result.output == "FULL_STEP_OUTPUT"
    assert step1.tool_result.full_output_from == "steps/1/output.txt"
    assert "content" not in step1.truncated_fields

    step2 = next(s for s in session.steps if s.seq == 2)
    assert step2.tool_result is not None
    assert step2.tool_result.output == "FULL_TASK_LOG"
    assert step2.tool_result.full_output_from == "tasks/task-2.log"
    assert "content" not in step2.truncated_fields
    assert "other" in step2.truncated_fields


def test_parse_duplicate_step_index_warns_keeps_both_and_unique_ids() -> None:
    session = parse_session(FIXTURES / "duplicate-step-index")
    assert len(session.steps) == 4
    # Second seq=1 has a newer created_at (12:00:10Z > 12:00:01Z) -> treated as a restart!
    assert [s.segment for s in session.steps] == [0, 0, 1, 1]
    assert [s.seq for s in session.steps] == [0, 1, 1, 2]
    ids = [s.id for s in session.steps]
    assert len(set(ids)) == 4
    assert "STEP_INDEX_RESTART" in _warning_codes(session.warnings)
    assert "DUPLICATE_STEP_INDEX" not in _warning_codes(session.warnings)

    # Negative case: normal fixture has no STEP_INDEX_RESTART or DUPLICATE_STEP_INDEX
    clean = parse_session(FIXTURES / "dec-style")
    assert "STEP_INDEX_RESTART" not in _warning_codes(clean.warnings)
    assert "DUPLICATE_STEP_INDEX" not in _warning_codes(clean.warnings)


def test_parse_restart_keeps_segments_ordered_and_pairs_within_segment(tmp_path: Path) -> None:
    records = [
        {
            "step_index": 0,
            "type": "USER_INPUT",
            "source": "USER_EXPLICIT",
            "status": "DONE",
            "created_at": "2026-12-19T12:00:00Z",
            "content": "Start",
        },
        {
            "step_index": 1,
            "type": "PLANNER_RESPONSE",
            "source": "MODEL",
            "status": "DONE",
            "created_at": "2026-12-19T12:00:01Z",
            "tool_calls": [{"name": "read_file", "args": {"Path": r"C:\Users\demo\a.py"}}],
        },
        {
            "step_index": 2,
            "type": "GENERIC",
            "source": "MODEL",
            "status": "DONE",
            "created_at": "2026-12-19T12:00:02Z",
            "content": "ok-seg0",
        },
        # Restart: lower step_index with NEWER timestamp
        {
            "step_index": 1,
            "type": "PLANNER_RESPONSE",
            "source": "MODEL",
            "status": "DONE",
            "created_at": "2026-12-19T12:01:00Z",
            "tool_calls": [{"name": "read_file", "args": {"Path": r"C:\Users\demo\b.py"}}],
        },
        {
            "step_index": 2,
            "type": "GENERIC",
            "source": "MODEL",
            "status": "DONE",
            "created_at": "2026-12-19T12:01:01Z",
            "content": "ok-seg1",
        },
    ]
    tf = tmp_path / "transcript_full.jsonl"
    tf.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")

    session = parse_session(tmp_path)
    assert [s.segment for s in session.steps] == [0, 0, 0, 1, 1]
    assert [s.seq for s in session.steps] == [0, 1, 2, 1, 2]
    assert "STEP_INDEX_RESTART" in _warning_codes(session.warnings)
    assert "UNPAIRED_TOOL_CALL" not in _warning_codes(session.warnings)
    # Pairing must stay inside each segment
    seg0_res = session.steps[2].tool_result
    seg1_res = session.steps[4].tool_result
    assert seg0_res is not None and seg0_res.file_changes[0].path.endswith("a.py")
    assert seg1_res is not None and seg1_res.file_changes[0].path.endswith("b.py")


def test_parse_true_duplicate_within_same_segment_warns(tmp_path: Path) -> None:
    records = [
        {
            "step_index": 0,
            "type": "USER_INPUT",
            "source": "USER_EXPLICIT",
            "status": "DONE",
            "created_at": "2026-12-19T12:00:00Z",
            "content": "a",
        },
        {
            "step_index": 0,
            "type": "USER_INPUT",
            "source": "USER_EXPLICIT",
            "status": "DONE",
            "created_at": "2026-12-19T12:00:00Z",
            "content": "a-dup",
        },
    ]
    tf = tmp_path / "transcript_full.jsonl"
    tf.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")

    session = parse_session(tmp_path)
    assert [s.segment for s in session.steps] == [0, 0]
    assert "DUPLICATE_STEP_INDEX" in _warning_codes(session.warnings)
    assert "STEP_INDEX_RESTART" not in _warning_codes(session.warnings)
