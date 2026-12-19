"""Tolerant read-only JSONL parser for Google Antigravity sessions."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from agent_trace.schema import (
    ArtifactRef,
    BackgroundTask,
    ErrorInfo,
    FileChange,
    LineRange,
    ParseWarning,
    Session,
    Step,
    StepKind,
    StepSource,
    StepStatus,
    ThinkingBlock,
    TokenUsage,
    ToolCall,
    ToolCategory,
    ToolResult,
)

_TRUNCATION_MARKER_RE = re.compile(r"<truncated \d+ bytes>")

_ENVELOPE_KEYS = frozenset(
    {
        "step_index",
        "type",
        "source",
        "status",
        "created_at",
        "content",
        "thinking",
        "tool_calls",
        "truncated_fields",
        "error",
        "error_code",
        "exit_code",
        "model",
        "input_tokens",
        "output_tokens",
        "cache_read_tokens",
    }
)

_TYPE_MAP: dict[str, tuple[StepKind, ToolCategory | None]] = {
    "USER_INPUT": ("user", None),
    "PLANNER_RESPONSE": ("assistant", None),
    "VIEW_FILE": ("tool_result", "file_read"),
    "CODE_ACTION": ("tool_result", "file_write"),
    "LIST_DIRECTORY": ("tool_result", "dir_list"),
    "GREP_SEARCH": ("tool_result", "search"),
    "RUN_COMMAND": ("tool_result", "command"),
    "GENERIC": ("tool_result", "generic"),
    "SYSTEM_MESSAGE": ("system", None),
    "EPHEMERAL_MESSAGE": ("system", None),
    "CONVERSATION_HISTORY": ("system", None),
    "KNOWLEDGE_ARTIFACTS": ("system", None),
    "CHECKPOINT": ("checkpoint", None),
    "ERROR_MESSAGE": ("error", None),
}

_SOURCE_MAP: dict[str, StepSource] = {
    "USER_EXPLICIT": "user",
    "MODEL": "model",
    "SYSTEM": "system",
}

_STATUS_MAP: dict[str, StepStatus] = {
    "DONE": "done",
    "RUNNING": "running",
    "FAILED": "failed",
}

_SYSTEM_NON_RESULT_TYPES = frozenset(
    {
        "SYSTEM_MESSAGE",
        "EPHEMERAL_MESSAGE",
        "CONVERSATION_HISTORY",
        "KNOWLEDGE_ARTIFACTS",
        "CHECKPOINT",
        "ERROR_MESSAGE",
    }
)


def _locate_transcript(session_path: Path) -> tuple[Path, Path | None, bool]:
    """Locate transcript file, optional brain root, and whether fallback short file was used."""
    if session_path.is_file():
        is_short = session_path.name == "transcript.jsonl"
        logs_dir = session_path.parent
        brain_root = (
            logs_dir.parent.parent
            if logs_dir.name == "logs" and logs_dir.parent.name == ".system_generated"
            else None
        )
        return session_path, brain_root, is_short

    # Brain folder layout: <brain>/<uuid>/.system_generated/logs/transcript*.jsonl
    brain_logs = session_path / ".system_generated" / "logs"
    if brain_logs.is_dir():
        full = brain_logs / "transcript_full.jsonl"
        short = brain_logs / "transcript.jsonl"
        if full.is_file():
            return full, session_path, False
        if short.is_file():
            return short, session_path, True

    # Bare folder layout: <dir>/transcript*.jsonl
    full = session_path / "transcript_full.jsonl"
    short = session_path / "transcript.jsonl"
    if full.is_file():
        return full, None, False
    if short.is_file():
        return short, None, True

    msg = f"No transcript_full.jsonl or transcript.jsonl found under: {session_path}"
    raise FileNotFoundError(msg)


def _maybe_unstringify_arg(value: Any) -> tuple[Any, bool]:
    """Attempt to decode JSON-stringified tool arg values from short transcript.jsonl."""
    if not isinstance(value, str):
        return value, False
    stripped = value.strip()
    if not stripped:
        return value, False
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        return value, False
    return parsed, True


def _contains_truncation_marker(obj: Any) -> bool:
    if isinstance(obj, str):
        return bool(_TRUNCATION_MARKER_RE.search(obj))
    if isinstance(obj, list):
        return any(_contains_truncation_marker(item) for item in obj)
    if isinstance(obj, dict):
        return any(_contains_truncation_marker(v) for v in obj.values())
    return False


def _extract_int(val: Any) -> int | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    return None


def _extract_file_changes(tool_call: ToolCall) -> list[FileChange]:
    """Extract FileChange records ONLY from documented Antigravity tool arg names."""
    name = tool_call.name
    args = tool_call.args
    changes: list[FileChange] = []

    if name == "view_file":
        path = args.get("AbsolutePath")
        if isinstance(path, str) and path:
            start = _extract_int(args.get("StartLine"))
            end = _extract_int(args.get("EndLine"))
            lr = LineRange(start=start, end=end) if (start is not None or end is not None) else None
            changes.append(FileChange(path=path, action="read", line_range=lr))
    elif name == "read_file":
        path = args.get("Path")
        if isinstance(path, str) and path:
            start = _extract_int(args.get("StartLine"))
            end = _extract_int(args.get("EndLine"))
            lr = LineRange(start=start, end=end) if (start is not None or end is not None) else None
            changes.append(FileChange(path=path, action="read", line_range=lr))
    elif name == "write_to_file":
        path = args.get("TargetFile")
        if isinstance(path, str) and path:
            changes.append(FileChange(path=path, action="write"))
    elif name == "write_file":
        path = args.get("Path")
        if isinstance(path, str) and path:
            changes.append(FileChange(path=path, action="write"))
    elif name in ("replace_file_content", "multi_replace_file_content"):
        path = args.get("TargetFile")
        if isinstance(path, str) and path:
            start = _extract_int(args.get("StartLine"))
            end = _extract_int(args.get("EndLine"))
            lr = LineRange(start=start, end=end) if (start is not None or end is not None) else None
            changes.append(FileChange(path=path, action="edit", line_range=lr))
    elif name == "edit_file":
        path = args.get("Path")
        if isinstance(path, str) and path:
            changes.append(FileChange(path=path, action="edit"))
    elif name == "list_dir":
        path = args.get("DirectoryPath")
        if isinstance(path, str) and path:
            changes.append(FileChange(path=path, action="list"))
    elif name == "grep_search":
        path = args.get("SearchPath")
        if isinstance(path, str) and path:
            changes.append(FileChange(path=path, action="search"))

    return changes


def _parse_tool_calls(
    raw_calls: Any,
    *,
    normalize_args: bool,
    raw_line: int,
    step_seq: int,
    warnings: list[ParseWarning],
) -> tuple[list[ToolCall], bool]:
    if not isinstance(raw_calls, list):
        return [], False

    calls: list[ToolCall] = []
    any_truncated = False
    for entry in raw_calls:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name")
        if not isinstance(name, str) or not name:
            continue
        raw_args = entry.get("args")
        args: dict[str, Any] = {}
        normalized_any = False
        if isinstance(raw_args, dict):
            for key, val in raw_args.items():
                if not isinstance(key, str):
                    continue
                if normalize_args:
                    new_val, changed = _maybe_unstringify_arg(val)
                    args[key] = new_val
                    normalized_any = normalized_any or changed
                else:
                    args[key] = val
        if normalized_any:
            warnings.append(
                ParseWarning(
                    code="STRINGIFIED_ARGS_NORMALIZED",
                    message="Normalized JSON-stringified tool_calls[].args values",
                    raw_line=raw_line,
                    step_seq=step_seq,
                )
            )
        if _contains_truncation_marker(args):
            any_truncated = True
        calls.append(ToolCall(name=name, args=args))
    return calls, any_truncated


def _load_artifacts(brain_root: Path) -> list[ArtifactRef]:
    artifacts: list[ArtifactRef] = []
    for meta_path in sorted(brain_root.glob("*.metadata.json")):
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        filename = meta_path.name.removesuffix(".metadata.json")
        artifacts.append(
            ArtifactRef(
                filename=filename,
                summary=data.get("summary") if isinstance(data.get("summary"), str) else None,
                updated_at=data.get("updatedAt")
                if isinstance(data.get("updatedAt"), str)
                else None,
                user_facing=data.get("userFacing")
                if isinstance(data.get("userFacing"), bool)
                else None,
                request_feedback=data.get("requestFeedback")
                if isinstance(data.get("requestFeedback"), bool)
                else None,
            )
        )
    return artifacts


def _load_background_tasks(brain_root: Path, steps: list[Step]) -> list[BackgroundTask]:
    tasks_dir = brain_root / ".system_generated" / "tasks"
    messages_dir = brain_root / ".system_generated" / "messages"

    by_seq: dict[int, BackgroundTask] = {}
    task_logs: dict[int, str] = {}

    if tasks_dir.is_dir():
        for log_file in sorted(tasks_dir.glob("task-*.log")):
            match = re.fullmatch(r"task-(\d+)\.log", log_file.name)
            if not match:
                continue
            seq = int(match.group(1))
            log_path_str = str(log_file)
            task_logs[seq] = log_path_str
            by_seq[seq] = BackgroundTask(step_seq=seq, log_path=log_path_str)

    # Attach task log references onto matching RUNNING tool_result steps
    for step in steps:
        if (
            step.kind == "tool_result"
            and step.tool_result is not None
            and step.seq in task_logs
            and step.tool_result.task_log_ref is None
        ):
            step.tool_result.task_log_ref = task_logs[step.seq]

    # Map SYSTEM_MESSAGE timestamps (1s precision) for linking message completions
    sys_msg_by_sec: dict[str, int] = {}
    for step in steps:
        if step.raw_type == "SYSTEM_MESSAGE" and step.created_at:
            sec = step.created_at[:19]
            sys_msg_by_sec.setdefault(sec, step.seq)

    if messages_dir.is_dir():
        for msg_file in sorted(messages_dir.glob("*.json")):
            if msg_file.name == "read.json":
                continue
            try:
                data = json.loads(msg_file.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(data, dict):
                continue

            step_seq: int | None = None
            source_meta = data.get("sourceMetadata")
            if isinstance(source_meta, dict):
                tool_meta = source_meta.get("tool")
                if isinstance(tool_meta, dict):
                    step_seq = _extract_int(tool_meta.get("stepIndex"))
            if step_seq is None:
                sender = data.get("sender")
                if isinstance(sender, str):
                    m = re.search(r"/task-(\d+)$", sender)
                    if m:
                        step_seq = int(m.group(1))
            if step_seq is None:
                continue

            task = by_seq.get(step_seq) or BackgroundTask(step_seq=step_seq)
            if isinstance(data.get("id"), str):
                task.message_id = data["id"]
            ts = data.get("timestamp")
            if isinstance(ts, str):
                task.completed_at = ts
                sec = ts[:19]
                if sec in sys_msg_by_sec:
                    task.result_step_seq = sys_msg_by_sec[sec]
            render_details = data.get("renderDetails")
            if isinstance(render_details, dict) and isinstance(
                render_details.get("messageTitle"), str
            ):
                task.message_title = render_details["messageTitle"]
            by_seq[step_seq] = task

    return [by_seq[seq] for seq in sorted(by_seq)]


def _load_untruncated_outputs(brain_root: Path, steps: list[Step]) -> None:
    """Replace truncated tool_result outputs with full aux files when available."""
    sys_gen = brain_root / ".system_generated"
    for step in steps:
        if step.kind != "tool_result" or step.tool_result is None:
            continue
        is_content_truncated = "content" in step.truncated_fields or _contains_truncation_marker(
            step.tool_result.output
        )
        if not is_content_truncated:
            continue

        step_out = sys_gen / "steps" / str(step.seq) / "output.txt"
        task_log = sys_gen / "tasks" / f"task-{step.seq}.log"
        candidates: list[tuple[Path, str]] = [
            (step_out, f"steps/{step.seq}/output.txt"),
            (task_log, f"tasks/task-{step.seq}.log"),
        ]
        for candidate_path, rel_label in candidates:
            if not candidate_path.is_file():
                continue
            try:
                full_text = candidate_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            step.tool_result.output = full_text
            step.tool_result.full_output_from = rel_label
            step.truncated_fields = [f for f in step.truncated_fields if f != "content"]
            break


def _pair_tool_calls(steps: list[Step], warnings: list[ParseWarning]) -> None:
    """Positionally pair assistant tool_calls with subsequent tool_result steps."""
    i = 0
    n = len(steps)
    while i < n:
        step = steps[i]
        if step.kind != "assistant" or not step.tool_calls:
            i += 1
            continue

        j = i + 1
        call_idx = 0
        while j < n and call_idx < len(step.tool_calls):
            candidate = steps[j]
            if candidate.segment != step.segment:
                break
            if candidate.raw_type in _SYSTEM_NON_RESULT_TYPES or candidate.kind in (
                "system",
                "checkpoint",
                "error",
            ):
                j += 1
                continue
            if candidate.kind in ("assistant", "user"):
                break
            if candidate.kind == "tool_result" and candidate.tool_result is not None:
                call = step.tool_calls[call_idx]
                call.paired_step_seq = candidate.seq
                candidate.tool_result.paired_call_index = call_idx
                file_changes = _extract_file_changes(call)
                if file_changes:
                    candidate.tool_result.file_changes.extend(file_changes)
                call_idx += 1
            j += 1

        if call_idx < len(step.tool_calls):
            unpaired_count = len(step.tool_calls) - call_idx
            warnings.append(
                ParseWarning(
                    code="UNPAIRED_TOOL_CALL",
                    message=(
                        f"{unpaired_count} tool call(s) on step {step.seq} had no paired result"
                    ),
                    raw_line=step.raw_line,
                    step_seq=step.seq,
                )
            )
        i += 1


def _detect_variant(path: Path) -> str | None:
    parts = {p.lower() for p in path.parts}
    if "antigravity-ide" in parts:
        return "antigravity-ide"
    if "antigravity-cli" in parts:
        return "antigravity-cli"
    if "antigravity" in parts:
        return "antigravity"
    return None


def _derive_session_id(path: Path, brain_root: Path | None) -> str:
    if brain_root is not None:
        return brain_root.name
    if path.is_file():
        return path.parent.name
    return path.name


def _infer_format_hint(steps: list[Step]) -> str | None:
    raw_types = {s.raw_type for s in steps}
    if any(s.model is not None or s.usage is not None for s in steps):
        return "dec-style"
    has_exit_code = any(
        s.tool_result is not None and s.tool_result.exit_code is not None for s in steps
    )
    if has_exit_code:
        return "aug27-style"
    if "CHECKPOINT" in raw_types or "ERROR_MESSAGE" in raw_types or "GREP_SEARCH" in raw_types:
        return "aug26-style"
    if "EPHEMERAL_MESSAGE" in raw_types:
        return "jul-style"
    return None


def parse_session(path: str | Path) -> Session:
    """Parse an Antigravity session folder (brain/<uuid> or bare transcript dir)."""
    target = Path(path)
    transcript_path, brain_root, is_short = _locate_transcript(target)
    session_id = _derive_session_id(target, brain_root)
    warnings: list[ParseWarning] = []

    if is_short:
        warnings.append(
            ParseWarning(
                code="FALLBACK_SHORT_TRANSCRIPT",
                message="transcript_full.jsonl not found; fell back to transcript.jsonl",
            )
        )

    steps: list[Step] = []
    seen_seqs: list[int] = []
    seq_counts: dict[int, int] = {}
    current_segment = 0
    seg_max_seq: int | None = None
    seg_max_ts: str | None = None
    seg_seqs_seen: dict[int, int] = {}
    seg_start_line: int | None = None
    seg_last_line = 0
    seg_step_count = 0
    restart_events: list[tuple[int, int, int, int]] = []

    with transcript_path.open("r", encoding="utf-8-sig") as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
            except json.JSONDecodeError as exc:
                warnings.append(
                    ParseWarning(
                        code="BAD_JSON_LINE",
                        message=f"Invalid JSON on line {line_no}: {exc.msg}",
                        raw_line=line_no,
                    )
                )
                continue

            if not isinstance(record, dict):
                warnings.append(
                    ParseWarning(
                        code="BAD_JSON_LINE",
                        message=f"Expected JSON object on line {line_no}",
                        raw_line=line_no,
                    )
                )
                continue

            raw_type = record.get("type")
            if not isinstance(raw_type, str) or not raw_type:
                raw_type = "<MISSING_TYPE>"

            seq_val = _extract_int(record.get("step_index"))
            seq = seq_val if seq_val is not None else len(steps)
            seen_seqs.append(seq)

            created_at = record.get("created_at")
            if not isinstance(created_at, str):
                created_at = None

            # Detect a restart: lower step_index than the current segment's max
            # while created_at is strictly newer (or timestamps are absent).
            is_restart = False
            if seg_max_seq is not None and seq < seg_max_seq:
                if created_at is not None and seg_max_ts is not None:
                    is_restart = created_at > seg_max_ts
                else:
                    is_restart = seq in seg_seqs_seen
            elif (
                seg_max_seq is not None
                and seq == seg_max_seq
                and created_at is not None
                and seg_max_ts is not None
                and created_at > seg_max_ts
            ):
                is_restart = True

            if is_restart:
                restart_events.append(
                    (current_segment + 1, line_no, seg_last_line, seg_step_count)
                )
                current_segment += 1
                seg_max_seq = seq
                seg_max_ts = created_at
                seg_seqs_seen = {}
                seg_start_line = line_no
                seg_step_count = 0
            else:
                if seg_start_line is None:
                    seg_start_line = line_no
                if seg_max_seq is None or seq > seg_max_seq:
                    seg_max_seq = seq
                if created_at is not None and (seg_max_ts is None or created_at > seg_max_ts):
                    seg_max_ts = created_at

            seg_last_line = line_no
            seg_step_count += 1

            occ = seq_counts.get(seq, 0) + 1
            seq_counts[seq] = occ
            step_id = f"{session_id}:{seq}" if occ == 1 else f"{session_id}:{seq}#{occ}"

            seg_occ = seg_seqs_seen.get(seq, 0) + 1
            seg_seqs_seen[seq] = seg_occ
            if seg_occ > 1:
                warnings.append(
                    ParseWarning(
                        code="DUPLICATE_STEP_INDEX",
                        message=(
                            f"Duplicate step_index {seq} in segment {current_segment} "
                            f"(occurrence #{seg_occ})"
                        ),
                        raw_line=line_no,
                        step_seq=seq,
                    )
                )

            raw_source = record.get("source")
            source: StepSource = (
                _SOURCE_MAP.get(raw_source, "unknown") if isinstance(raw_source, str) else "unknown"
            )
            raw_status = record.get("status")
            status: StepStatus = (
                _STATUS_MAP.get(raw_status, "unknown") if isinstance(raw_status, str) else "unknown"
            )

            mapping = _TYPE_MAP.get(raw_type)
            if mapping is None:
                kind: StepKind = "unknown"
                category: ToolCategory | None = None
                warnings.append(
                    ParseWarning(
                        code="UNKNOWN_TYPE",
                        message=f"Unknown Antigravity event type: {raw_type}",
                        raw_line=line_no,
                        step_seq=seq,
                    )
                )
            else:
                kind, category = mapping

            raw_trunc = record.get("truncated_fields")
            truncated_fields: list[str] = (
                [str(item) for item in raw_trunc] if isinstance(raw_trunc, list) else []
            )

            content = record.get("content")
            content_str = content if isinstance(content, str) else None
            if (
                content_str is not None
                and _contains_truncation_marker(content_str)
                and "content" not in truncated_fields
            ):
                truncated_fields.append("content")

            thinking_block: ThinkingBlock | None = None
            raw_thinking = record.get("thinking")
            if isinstance(raw_thinking, str):
                is_thinking_trunc = "thinking" in truncated_fields or _contains_truncation_marker(
                    raw_thinking
                )
                if is_thinking_trunc and "thinking" not in truncated_fields:
                    truncated_fields.append("thinking")
                thinking_block = ThinkingBlock(text=raw_thinking, truncated=is_thinking_trunc)

            tool_calls, tc_truncated = _parse_tool_calls(
                record.get("tool_calls"),
                normalize_args=is_short,
                raw_line=line_no,
                step_seq=seq,
                warnings=warnings,
            )
            if tc_truncated and "tool_calls" not in truncated_fields:
                truncated_fields.append("tool_calls")

            if truncated_fields:
                warnings.append(
                    ParseWarning(
                        code="TRUNCATED_CONTENT",
                        message=f"Truncated fields: {', '.join(truncated_fields)}",
                        raw_line=line_no,
                        step_seq=seq,
                    )
                )

            tool_result: ToolResult | None = None
            if kind == "tool_result":
                exit_code = _extract_int(record.get("exit_code"))
                tool_result = ToolResult(
                    category=category or "generic",
                    output=content_str or "",
                    exit_code=exit_code,
                    is_async=(status == "running"),
                )

            error_info: ErrorInfo | None = None
            if kind == "error":
                raw_err = record.get("error")
                err_msg = raw_err if isinstance(raw_err, str) else (content_str or "")
                raw_code = record.get("error_code")
                err_code: int | str | None = (
                    raw_code
                    if isinstance(raw_code, (int, str)) and not isinstance(raw_code, bool)
                    else None
                )
                error_info = ErrorInfo(code=err_code, message=err_msg)

            extra = {k: v for k, v in record.items() if k not in _ENVELOPE_KEYS}

            raw_model = record.get("model")
            model_name = raw_model if isinstance(raw_model, str) and raw_model else None
            in_tok = _extract_int(record.get("input_tokens"))
            out_tok = _extract_int(record.get("output_tokens"))
            cache_tok = _extract_int(record.get("cache_read_tokens"))
            usage = (
                TokenUsage(
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cache_read_tokens=cache_tok,
                )
                if (in_tok is not None or out_tok is not None or cache_tok is not None)
                else None
            )

            steps.append(
                Step(
                    id=step_id,
                    seq=seq,
                    segment=current_segment,
                    raw_line=line_no,
                    kind=kind,
                    source=source,
                    status=status,
                    created_at=created_at,
                    raw_type=raw_type,
                    text=content_str if kind != "tool_result" else None,
                    thinking=thinking_block,
                    model=model_name,
                    usage=usage,
                    tool_calls=tool_calls,
                    tool_result=tool_result,
                    error=error_info,
                    truncated_fields=truncated_fields,
                    extra=extra,
                )
            )

    # Emit STEP_INDEX_RESTART warnings (one per segment restart)
    total_segments = current_segment + 1
    for new_seg, start_ln, prev_end_ln, prev_count in restart_events:
        warnings.append(
            ParseWarning(
                code="STEP_INDEX_RESTART",
                message=(
                    f"step_index restarted at line {start_ln} (segment {new_seg}/{total_segments}; "
                    f"previous segment ended at line {prev_end_ln} with {prev_count} step(s))"
                ),
                raw_line=start_ln,
                step_seq=None,
            )
        )

    # Detect out-of-order flush within each segment before sorting
    prev_by_seg: dict[int, int] = {}
    for step in steps:
        prev_seq = prev_by_seg.get(step.segment)
        if prev_seq is not None and step.seq < prev_seq:
            warnings.append(
                ParseWarning(
                    code="OUT_OF_ORDER_STEP",
                    message=(
                        f"step_index moved backward from {prev_seq} to {step.seq} "
                        f"in segment {step.segment}"
                    ),
                    step_seq=step.seq,
                )
            )
        prev_by_seg[step.segment] = step.seq

    # Canonical sort: segment order preserved, step_index sorted ONLY inside each segment
    steps.sort(
        key=lambda s: (s.segment, s.seq, s.created_at is None, s.created_at or "", s.raw_line)
    )

    # Detect gaps inside each segment only
    for prev_s, curr_s in zip(steps, steps[1:], strict=False):
        if curr_s.segment == prev_s.segment and curr_s.seq > prev_s.seq + 1:
            warnings.append(
                ParseWarning(
                    code="STEP_INDEX_GAP",
                    message=f"Missing step_index between {prev_s.seq} and {curr_s.seq}",
                    step_seq=curr_s.seq,
                )
            )

    _pair_tool_calls(steps, warnings)

    artifacts = _load_artifacts(brain_root) if brain_root is not None else []
    background_tasks = _load_background_tasks(brain_root, steps) if brain_root is not None else []
    if brain_root is not None:
        _load_untruncated_outputs(brain_root, steps)

    timestamps = [s.created_at for s in steps if s.created_at]
    started_at = min(timestamps) if timestamps else None
    ended_at = max(timestamps) if timestamps else None

    return Session(
        id=session_id,
        harness="antigravity",
        data_variant=_detect_variant(transcript_path),
        source_path=str(transcript_path),
        started_at=started_at,
        ended_at=ended_at,
        format_version_hint=_infer_format_hint(steps),
        artifacts=artifacts,
        steps=steps,
        background_tasks=background_tasks,
        warnings=warnings,
    )
