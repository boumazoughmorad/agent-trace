"""Tool call statistics, success/failure counts, parallel-turn stats, and slowest steps."""

from __future__ import annotations

from collections import Counter

from pydantic import BaseModel, Field

from agent_trace.analytics.timeline import TimelineStats
from agent_trace.schema import Session, Step


class ToolStat(BaseModel):
    """Aggregate statistics for a single tool name."""

    name: str
    calls: int = 0
    successes: int = 0
    failures: int = 0
    unpaired: int = 0


class SlowStep(BaseModel):
    """Step ranked by delta from the preceding timestamped step [ESTIMATE]."""

    seq: int
    kind: str
    raw_type: str
    delta_seconds: int


class ToolStats(BaseModel):
    """Session-level tool usage statistics.

    Success/failure rule:
    - ``failure``: paired result has ``exit_code != 0`` or ``status == "failed"``.
    - ``success``: paired result exists and is not classified as failure.
    - ``unpaired``: no paired ``tool_result`` step found.
    - ``error_step_count``: count of standalone ``ERROR_MESSAGE`` (``kind == "error"``) steps.
    """

    total_calls: int = 0
    error_step_count: int = 0
    multi_call_turn_count: int = 0
    max_calls_per_turn: int = 0
    calls_per_turn_distribution: dict[str, int] = Field(default_factory=dict)
    by_tool: list[ToolStat] = Field(default_factory=list)
    slowest_steps: list[SlowStep] = Field(default_factory=list)


def compute_tool_stats(
    session: Session,
    timeline: TimelineStats,
    *,
    slowest_n: int = 5,
) -> ToolStats:
    """Compute tool call counts, success/failure, parallel turns, and slowest steps."""
    steps_by_seq: dict[int, Step] = {s.seq: s for s in session.steps}
    acc: dict[str, ToolStat] = {}
    calls_per_turn: Counter[int] = Counter()
    total_calls = 0
    error_steps = 0
    multi_call_turns = 0
    max_calls = 0

    for step in session.steps:
        if step.kind == "error":
            error_steps += 1
        if step.kind != "assistant" or not step.tool_calls:
            continue

        count = len(step.tool_calls)
        calls_per_turn[count] += 1
        total_calls += count
        if count > 1:
            multi_call_turns += 1
        if count > max_calls:
            max_calls = count

        for call in step.tool_calls:
            stat = acc.get(call.name)
            if stat is None:
                stat = ToolStat(name=call.name)
                acc[call.name] = stat
            stat.calls += 1

            if call.paired_step_seq is None:
                stat.unpaired += 1
                continue
            res_step = steps_by_seq.get(call.paired_step_seq)
            if res_step is None or res_step.tool_result is None:
                stat.unpaired += 1
                continue
            exit_code = res_step.tool_result.exit_code
            if res_step.status == "failed" or (exit_code is not None and exit_code != 0):
                stat.failures += 1
            else:
                stat.successes += 1

    candidates = [
        SlowStep(
            seq=entry.seq,
            kind=entry.kind,
            raw_type=entry.raw_type,
            delta_seconds=entry.delta_seconds,
        )
        for entry in timeline.entries
        if entry.delta_seconds is not None and not entry.is_idle_gap
    ]
    candidates.sort(key=lambda s: (-s.delta_seconds, s.seq))

    return ToolStats(
        total_calls=total_calls,
        error_step_count=error_steps,
        multi_call_turn_count=multi_call_turns,
        max_calls_per_turn=max_calls,
        calls_per_turn_distribution={str(k): calls_per_turn[k] for k in sorted(calls_per_turn)},
        by_tool=[acc[name] for name in sorted(acc)],
        slowest_steps=candidates[:slowest_n],
    )
