"""Tests for `agent-trace analyze` CLI and versioned JSON schema snapshot."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from agent_trace.analytics import SessionReport
from agent_trace.cli.main import app

runner = CliRunner()
FIXTURES = Path(__file__).parent / "fixtures" / "antigravity"


def test_analyze_dec_style_json_snapshot() -> None:
    res = runner.invoke(
        app,
        [
            "analyze",
            str(FIXTURES / "dec-style"),
            "--json",
            "--pricing",
            "pricing.example.toml",
        ],
    )
    assert res.exit_code == 0
    payload = json.loads(res.stdout)
    report = SessionReport.model_validate(payload)
    assert report.schemaVersion == 1
    assert set(payload.keys()) == {
        "schemaVersion",
        "session_id",
        "harness",
        "format_version_hint",
        "timeline",
        "tools",
        "files",
        "loops",
        "tokens",
        "warnings_by_code",
    }
    assert report.format_version_hint == "dec-style"
    assert report.timeline.wall_time_seconds == 6
    assert report.timeline.active_time_seconds == 6
    assert report.tools.total_calls == 4
    assert report.tools.multi_call_turn_count == 2
    assert report.files.total_read == 1
    assert report.files.total_written == 1
    assert report.files.total_edited == 1
    assert report.tokens.available is True
    assert report.tokens.total_input_tokens == 4100
    assert report.tokens.total_output_tokens == 180
    assert report.tokens.total_cache_read_tokens == 3000
    assert report.tokens.estimated_cost_usd is not None


def test_analyze_text_old_format_reports_tokens_unavailable() -> None:
    res = runner.invoke(app, ["analyze", str(FIXTURES / "aug26-style")])
    assert res.exit_code == 0
    out = res.stdout
    assert "Timeline:" in out
    assert "active_time [ESTIMATE]" in out
    assert "Tools:" in out
    assert "Files:" in out
    assert "Loops [ESTIMATE]:" in out
    assert "not available in this format" in out
