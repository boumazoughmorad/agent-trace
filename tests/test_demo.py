"""Tests for the bundled synthetic demo session and --demo CLI flag."""

from __future__ import annotations

import json

from typer.testing import CliRunner

from agent_trace.adapters.antigravity import parse_session
from agent_trace.analytics import SessionReport, analyze_session
from agent_trace.cli.main import app
from agent_trace.demo import DEMO_SESSION_DIR

runner = CliRunner()


def test_demo_session_parses_cleanly_and_exercises_all_analytics() -> None:
    session = parse_session(DEMO_SESSION_DIR)
    assert session.warnings == []
    assert session.format_version_hint == "dec-style"
    assert len(session.artifacts) == 1

    report = analyze_session(session)
    assert report.timeline.idle_gap_count == 1
    assert report.timeline.active_time_seconds < (report.timeline.wall_time_seconds or 0)
    assert report.tools.multi_call_turn_count >= 1
    run_cmd = next(t for t in report.tools.by_tool if t.name == "run_command")
    assert run_cmd.failures == 2
    assert run_cmd.successes == 1
    assert report.files.total_read >= 1
    assert report.files.total_written >= 1
    assert report.files.total_edited >= 3
    assert any(f.detector == "repeated_file_edit" for f in report.loops)
    assert report.tokens.available is True
    assert any(d.classification == "compaction_confirmed" for d in report.tokens.detected_drops)


def test_cli_analyze_demo_json() -> None:
    res = runner.invoke(app, ["analyze", "--demo", "--json"])
    assert res.exit_code == 0
    report = SessionReport.model_validate(json.loads(res.stdout))
    assert report.schemaVersion == 1
    assert report.warnings_by_code == {}
