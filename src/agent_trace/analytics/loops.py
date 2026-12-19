"""Heuristic [ESTIMATE] loop and error-burst detectors.

All detectors are configurable and never include raw message content in findings.
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel

from agent_trace.redaction import redact_home_paths
from agent_trace.schema import Session

LoopDetectorName = Literal[
    "repeated_tool_call",
    "repeated_file_edit",
    "error_burst",
]


class LoopFinding(BaseModel):
    """Single [ESTIMATE] loop or error-burst finding (no raw message content)."""

    detector: LoopDetectorName
    start_step: int
    end_step: int
    count: int
    summary: str


def _normalize_call_signature(name: str, args: dict[str, object]) -> str:
    canonical_args = json.dumps(args, sort_keys=True, ensure_ascii=True, default=str)
    return f"{name}:{canonical_args}"


def _detect_repeated_tool_calls(
    session: Session,
    *,
    repeat_threshold: int,
    repeat_window_steps: int,
) -> list[LoopFinding]:
    """Flag identical ``(tool_name, sorted_args)`` repeated ``>= N`` times within a step window.

    Because full normalized arguments (including ``StartLine``/``EndLine``) are part
    of the signature, paginated reads of the same file are NOT flagged as loops.
    """
    occurrences: dict[str, tuple[str, list[int]]] = {}
    for step in session.steps:
        if step.kind != "assistant":
            continue
        for call in step.tool_calls:
            sig = _normalize_call_signature(call.name, call.args)
            if sig not in occurrences:
                occurrences[sig] = (call.name, [])
            occurrences[sig][1].append(step.seq)

    findings: list[LoopFinding] = []
    for tool_name, seqs in occurrences.values():
        seqs.sort()
        if len(seqs) < repeat_threshold:
            continue
        i = 0
        while i < len(seqs):
            window_end = i
            while (
                window_end + 1 < len(seqs) and seqs[window_end + 1] - seqs[i] <= repeat_window_steps
            ):
                window_end += 1
            count = window_end - i + 1
            if count >= repeat_threshold:
                findings.append(
                    LoopFinding(
                        detector="repeated_tool_call",
                        start_step=seqs[i],
                        end_step=seqs[window_end],
                        count=count,
                        summary=f"Tool '{tool_name}' called {count}x with identical args",
                    )
                )
                i = window_end + 1
            else:
                i += 1
    return findings


def _detect_repeated_file_edits(
    session: Session,
    *,
    edit_threshold: int,
) -> list[LoopFinding]:
    """Flag any file edited or written ``>= edit_threshold`` times in the session."""
    edits: dict[str, list[int]] = defaultdict(list)
    for step in session.steps:
        if step.tool_result is None:
            continue
        for fc in step.tool_result.file_changes:
            if fc.action in ("edit", "write"):
                edits[redact_home_paths(fc.path)].append(step.seq)

    findings: list[LoopFinding] = []
    for path, seqs in sorted(edits.items()):
        if len(seqs) >= edit_threshold:
            findings.append(
                LoopFinding(
                    detector="repeated_file_edit",
                    start_step=min(seqs),
                    end_step=max(seqs),
                    count=len(seqs),
                    summary=f"File '{path}' edited/written {len(seqs)}x",
                )
            )
    return findings


def _detect_error_bursts(
    session: Session,
    *,
    error_threshold: int,
    error_window_steps: int,
) -> list[LoopFinding]:
    """Flag ``>= error_threshold`` failures within ``error_window_steps``.

    Failure = ``kind == "error"``, ``status == "failed"``, or ``exit_code != 0``.
    """
    failure_seqs: list[int] = []
    for step in session.steps:
        is_failure = (
            step.kind == "error"
            or step.status == "failed"
            or (
                step.tool_result is not None
                and step.tool_result.exit_code is not None
                and step.tool_result.exit_code != 0
            )
        )
        if is_failure:
            failure_seqs.append(step.seq)

    failure_seqs.sort()
    findings: list[LoopFinding] = []
    i = 0
    while i < len(failure_seqs):
        window_end = i
        while (
            window_end + 1 < len(failure_seqs)
            and failure_seqs[window_end + 1] - failure_seqs[i] <= error_window_steps
        ):
            window_end += 1
        count = window_end - i + 1
        if count >= error_threshold:
            findings.append(
                LoopFinding(
                    detector="error_burst",
                    start_step=failure_seqs[i],
                    end_step=failure_seqs[window_end],
                    count=count,
                    summary=f"{count} errors/failed commands within {error_window_steps} steps",
                )
            )
            i = window_end + 1
        else:
            i += 1
    return findings


def detect_loops(
    session: Session,
    *,
    repeat_threshold: int = 3,
    repeat_window_steps: int = 10,
    edit_threshold: int = 3,
    error_threshold: int = 3,
    error_window_steps: int = 10,
) -> list[LoopFinding]:
    """Run all three [ESTIMATE] loop and error-burst detectors per segment (never crossing restarts)."""
    by_segment: dict[int, list[int]] = defaultdict(list)
    for idx, step in enumerate(session.steps):
        by_segment[step.segment].append(idx)

    findings: list[LoopFinding] = []
    for seg_id in sorted(by_segment):
        seg_steps = [session.steps[i] for i in by_segment[seg_id]]
        seg_session = session.model_copy(update={"steps": seg_steps})
        findings.extend(
            _detect_repeated_tool_calls(
                seg_session,
                repeat_threshold=repeat_threshold,
                repeat_window_steps=repeat_window_steps,
            )
        )
        findings.extend(_detect_repeated_file_edits(seg_session, edit_threshold=edit_threshold))
        findings.extend(
            _detect_error_bursts(
                seg_session,
                error_threshold=error_threshold,
                error_window_steps=error_window_steps,
            )
        )
    findings.sort(key=lambda f: (f.start_step, f.detector))
    return findings
