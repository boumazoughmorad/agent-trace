"""Opt-in validation tests against private local-samples/ (skipped in CI)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from agent_trace.adapters.antigravity import parse_session
from agent_trace.analytics import analyze_session

LOCAL_SAMPLES = Path(__file__).resolve().parent.parent / "local-samples"

pytestmark = [
    pytest.mark.local_samples,
    pytest.mark.skipif(not LOCAL_SAMPLES.is_dir(), reason="local-samples/ directory not present"),
]


def test_local_session_a() -> None:
    path = LOCAL_SAMPLES / "session-a"
    if not path.is_dir():
        pytest.skip("session-a not present")
    session = parse_session(path)
    assert len(session.steps) == 76
    kinds = Counter(s.kind for s in session.steps)
    assert kinds["user"] == 2
    assert kinds["assistant"] == 20
    assert kinds["system"] == 23


def test_local_session_b() -> None:
    path = LOCAL_SAMPLES / "session-b"
    if not path.is_dir():
        pytest.skip("session-b not present")
    session = parse_session(path)
    assert len(session.steps) == 157
    warn_codes = Counter(w.code for w in session.warnings)
    assert warn_codes["OUT_OF_ORDER_STEP"] >= 1
    kinds = Counter(s.kind for s in session.steps)
    assert kinds["error"] == 4
    assert kinds["checkpoint"] == 1


def test_local_session_c_brain() -> None:
    path = LOCAL_SAMPLES / "session-c-brain"
    if not path.is_dir():
        pytest.skip("session-c-brain not present")
    session = parse_session(path)
    assert len(session.steps) == 294
    assert len(session.artifacts) == 2
    assert len(session.background_tasks) == 6
    warn_codes = Counter(w.code for w in session.warnings)
    assert warn_codes["OUT_OF_ORDER_STEP"] >= 1


def test_local_session_d_brain() -> None:
    path = LOCAL_SAMPLES / "session-d-brain"
    if not path.is_dir():
        pytest.skip("session-d-brain not present")
    session = parse_session(path)
    assert len(session.steps) == 67
    kinds = Counter(s.kind for s in session.steps)
    assert kinds["user"] == 1
    assert kinds["assistant"] == 20
    assert kinds["tool_result"] == 46
    warn_codes = Counter(w.code for w in session.warnings)
    assert warn_codes["UNKNOWN_TYPE"] == 0
    assert warn_codes["UNPAIRED_TOOL_CALL"] == 0


@pytest.mark.parametrize(
    "sample_name",
    ["session-a", "session-b", "session-c-brain", "session-d-brain", "session-e-brain"],
)
def test_local_sample_analytics_invariants(sample_name: str) -> None:
    path = LOCAL_SAMPLES / sample_name
    if not path.is_dir():
        pytest.skip(f"{sample_name} not present")
    session = parse_session(path)
    report = analyze_session(session)

    assert report.schemaVersion == 1
    assert sum(t.calls for t in report.tools.by_tool) == report.tools.total_calls
    if report.timeline.wall_time_seconds is not None:
        assert report.timeline.active_time_seconds <= report.timeline.wall_time_seconds
    if report.tokens.available:
        assert report.tokens.total_input_tokens == sum(t.input_tokens for t in report.tokens.turns)
        assert report.tokens.total_output_tokens == sum(
            t.output_tokens for t in report.tokens.turns
        )
        assert report.tokens.total_cache_read_tokens == sum(
            t.cache_read_tokens for t in report.tokens.turns
        )
