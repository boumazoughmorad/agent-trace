"""Tests for the agent-trace Typer CLI."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from agent_trace.cli.main import app
from agent_trace.redaction import redact_home_paths

runner = CliRunner()
FIXTURES = Path(__file__).parent / "fixtures" / "antigravity"


def test_cli_version_flag() -> None:
    res = runner.invoke(app, ["--version"])
    assert res.exit_code == 0
    assert "agent-trace 0.1.0" in res.stdout


def test_redact_home_paths_windows_and_posix() -> None:
    assert redact_home_paths(r"C:\Users\alice\project\file.py") == r"<HOME>\project\file.py"
    assert redact_home_paths("/home/bob/work/app.py") == "<HOME>/work/app.py"
    assert redact_home_paths("/Users/carol/repo/main.go") == "<HOME>/repo/main.go"


def test_cli_sessions_lists_and_respects_limit(tmp_path: Path) -> None:
    root = tmp_path / "antigravity-ide"
    for idx in range(3):
        logs = root / "brain" / f"sess-{idx}" / ".system_generated" / "logs"
        logs.mkdir(parents=True)
        (logs / "transcript_full.jsonl").write_text("{}\n", encoding="utf-8")

    result = runner.invoke(app, ["sessions", "--root", str(root), "--limit", "2"])
    assert result.exit_code == 0
    lines = [ln for ln in result.stdout.splitlines() if ln.strip().startswith("sess-")]
    assert len(lines) == 2


def test_cli_summary_text_redacts_home_and_hides_content() -> None:
    result = runner.invoke(app, ["summary", str(FIXTURES / "aug27-style")])
    assert result.exit_code == 0
    out = result.stdout
    assert "Steps by kind" in out
    assert "Tool calls by name" in out
    assert "1s precision" in out
    assert "Background tasks: 1" in out
    assert "<HOME>" in out
    assert "demo" not in out  # fake user name redacted
    # Raw message content must NOT be printed
    assert "Run tests and update app.py." not in out
    assert "Patching app.py." not in out


def test_cli_summary_json_and_no_redact_home() -> None:
    result = runner.invoke(app, ["summary", str(FIXTURES / "aug26-style"), "--json"])
    assert result.exit_code == 0
    data = json.loads(result.stdout)
    assert data["error_count"] == 1
    assert data["tool_calls_by_name"]["grep_search"] == 1
    assert data["tool_calls_by_name"]["write_to_file"] == 1
    assert any("<HOME>" in p for p in data["files"]["written"])

    raw_result = runner.invoke(
        app,
        ["summary", str(FIXTURES / "aug26-style"), "--json", "--no-redact-home"],
    )
    assert raw_result.exit_code == 0
    raw_data = json.loads(raw_result.stdout)
    assert any(r"C:\Users\demo" in p for p in raw_data["files"]["written"])


def test_cli_summary_warns_and_missing_path_exits_nonzero(tmp_path: Path) -> None:
    res = runner.invoke(app, ["summary", str(FIXTURES / "malformed-and-unknown"), "--json"])
    assert res.exit_code == 0
    data = json.loads(res.stdout)
    assert data["warnings_by_code"]["BAD_JSON_LINE"] == 1
    assert data["warnings_by_code"]["UNKNOWN_TYPE"] == 1

    bad = runner.invoke(app, ["summary", str(tmp_path / "nope")])
    assert bad.exit_code != 0
