"""Timeline and active-time analytics (1s precision wall time, [ESTIMATE] active time)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from agent_trace.schema import Session


class TimelineEntry(BaseModel):
    """Single step entry in the ordered session timeline."""

    seq: int
    kind: str
    raw_type: str
    created_at: str | None = None
    delta_seconds: int | None = None
    is_idle_gap: bool = False


class TimelineStats(BaseModel):
    """Ordered step timeline plus wall time and [ESTIMATE] active time."""

    started_at: str | None = None
    ended_at: str | None = None
    wall_time_seconds: int | None = None
    active_time_seconds: int = 0
    idle_threshold_seconds: int = 300
    idle_gap_count: int = 0
    entries: list[TimelineEntry] = Field(default_factory=list)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def compute_timeline(session: Session, *, idle_threshold_seconds: int = 300) -> TimelineStats:
    """Compute ordered timeline entries, wall time, and [ESTIMATE] active time.

    - ``wall_time_seconds``: ``last_timestamp - first_timestamp`` (1s precision, exact
      relative to JSONL ``created_at``).
    - ``active_time_seconds`` **[ESTIMATE]**: sum of non-negative step-to-step deltas
      that are ``<= idle_threshold_seconds`` (default 300s).
    """
    entries: list[TimelineEntry] = []
    parsed_times: list[datetime] = []
    prev_dt: datetime | None = None
    active_total = 0
    idle_gaps = 0

    for step in session.steps:
        dt = _parse_iso(step.created_at)
        delta: int | None = None
        is_idle = False
        if dt is not None:
            parsed_times.append(dt)
            if prev_dt is not None:
                diff = int((dt - prev_dt).total_seconds())
                if diff >= 0:
                    delta = diff
                    if diff <= idle_threshold_seconds:
                        active_total += diff
                    else:
                        is_idle = True
                        idle_gaps += 1
            prev_dt = dt
        entries.append(
            TimelineEntry(
                seq=step.seq,
                kind=step.kind,
                raw_type=step.raw_type,
                created_at=step.created_at,
                delta_seconds=delta,
                is_idle_gap=is_idle,
            )
        )

    wall_seconds: int | None = None
    started_at: str | None = None
    ended_at: str | None = None
    if parsed_times:
        first_dt = min(parsed_times)
        last_dt = max(parsed_times)
        wall_seconds = int((last_dt - first_dt).total_seconds())
        started_at = first_dt.isoformat().replace("+00:00", "Z")
        ended_at = last_dt.isoformat().replace("+00:00", "Z")

    return TimelineStats(
        started_at=started_at,
        ended_at=ended_at,
        wall_time_seconds=wall_seconds,
        active_time_seconds=active_total,
        idle_threshold_seconds=idle_threshold_seconds,
        idle_gap_count=idle_gaps,
        entries=entries,
    )
