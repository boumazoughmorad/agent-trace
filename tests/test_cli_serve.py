"""Tests for the `agent-trace serve` CLI command guards."""

from __future__ import annotations

from typer.testing import CliRunner

from agent_trace.cli.main import app

runner = CliRunner()


def test_serve_refuses_non_loopback_host_without_unsafe_flag() -> None:
    res = runner.invoke(app, ["serve", "--host", "0.0.0.0"])
    assert res.exit_code != 0
    assert "Refusing to bind non-loopback host" in res.output
