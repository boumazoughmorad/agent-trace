"""Tests for timeline and active-time analytics."""

from __future__ import annotations

from agent_trace.analytics.timeline import compute_timeline
from agent_trace.schema import Session, Step


def _step(seq: int, ts: str | None) -> Step:
    return Step(
        id=f"s:{seq}",
        seq=seq,
        raw_line=seq + 1,
        kind="assistant",
        source="model",
        status="done",
        created_at=ts,
        raw_type="PLANNER_RESPONSE",
    )


def test_timeline_wall_and_active_time_with_idle_gap() -> None:
    session = Session(
        id="s",
        harness="antigravity",
        source_path="fake",
        steps=[
            _step(0, "2026-08-27T10:00:00Z"),
            _step(1, "2026-08-27T10:00:10Z"),  # +10s (active)
            _step(2, "2026-08-27T10:20:10Z"),  # +1200s (idle, > 300s)
            _step(3, "2026-08-27T10:20:40Z"),  # +30s (active)
        ],
    )
    tl = compute_timeline(session, idle_threshold_seconds=300)
    assert tl.wall_time_seconds == 1240
    assert tl.active_time_seconds == 40
    assert tl.idle_threshold_seconds == 300
    assert tl.idle_gap_count == 1
    assert [e.delta_seconds for e in tl.entries] == [None, 10, 1200, 30]
    assert [e.is_idle_gap for e in tl.entries] == [False, False, True, False]
    assert tl.active_time_seconds <= tl.wall_time_seconds


def test_timeline_custom_idle_threshold() -> None:
    session = Session(
        id="s",
        harness="antigravity",
        source_path="fake",
        steps=[
            _step(0, "2026-08-27T10:00:00Z"),
            _step(1, "2026-08-27T10:01:00Z"),
        ],
    )
    assert compute_timeline(session, idle_threshold_seconds=30).active_time_seconds == 0
    assert compute_timeline(session, idle_threshold_seconds=60).active_time_seconds == 60


def test_timeline_handles_missing_timestamps() -> None:
    session = Session(
        id="s",
        harness="antigravity",
        source_path="fake",
        steps=[_step(0, None), _step(1, None)],
    )
    tl = compute_timeline(session)
    assert tl.wall_time_seconds is None
    assert tl.active_time_seconds == 0
    assert tl.idle_gap_count == 0
