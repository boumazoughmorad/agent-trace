"""Tests for the bundled synthetic demo sessions and --demo CLI flag."""

from __future__ import annotations

import json

from typer.testing import CliRunner

from agent_trace.adapters.antigravity import parse_session
from agent_trace.analytics import SessionReport, analyze_session
from agent_trace.cli.main import app
from agent_trace.demo import DEMO_SESSION_DIR, DEMO_SESSION_DIRS

runner = CliRunner()


def test_all_five_demo_sessions_parse_and_exercise_analytics() -> None:
    assert len(DEMO_SESSION_DIRS) == 5

    hints: set[str | None] = set()
    has_loop = False
    has_error_burst = False
    has_bg_task = False
    has_restart = False
    has_compaction = False

    for path in DEMO_SESSION_DIRS:
        session = parse_session(path)
        assert session.id
        hints.add(session.format_version_hint)
        report = analyze_session(session)
        assert all(w.code not in ("BAD_JSON_LINE", "UNKNOWN_TYPE") for w in session.warnings)
        if any(f.detector == "repeated_file_edit" for f in report.loops):
            has_loop = True
        if any(f.detector == "error_burst" for f in report.loops):
            has_error_burst = True
        if session.background_tasks:
            has_bg_task = True
        if any(s.segment > 0 for s in session.steps):
            has_restart = True
        if any(d.classification == "compaction_confirmed" for d in report.tokens.detected_drops):
            has_compaction = True

    assert {"jul-style", "aug26-style", "aug27-style", "dec-style"}.issubset(hints)
    assert has_loop
    assert has_error_burst
    assert has_bg_task
    assert has_restart
    assert has_compaction


def test_primary_demo_session_parses_with_zero_warnings() -> None:
    session = parse_session(DEMO_SESSION_DIR)
    assert session.warnings == []
    assert session.format_version_hint == "dec-style"


def test_cli_analyze_demo_json() -> None:
    res = runner.invoke(app, ["analyze", "--demo", "--json"])
    assert res.exit_code == 0
    report = SessionReport.model_validate(json.loads(res.stdout))
    assert report.schemaVersion == 1
    assert report.warnings_by_code == {}
