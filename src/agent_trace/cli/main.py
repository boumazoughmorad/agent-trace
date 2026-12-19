"""Typer CLI for agent-trace (sessions and summary)."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

import typer

from agent_trace import __version__
from agent_trace.adapters.antigravity import discover_sessions, parse_session
from agent_trace.analytics import SessionReport, analyze_session, load_pricing_toml
from agent_trace.demo import DEMO_SESSION_DIR, DEMO_SESSION_DIRS
from agent_trace.redaction import redact_home_paths
from agent_trace.schema import Session

app = typer.Typer(
    name="agent-trace",
    help="Local-first, read-only analyzer for coding-agent session transcripts.",
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"agent-trace {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show agent-trace version and exit.",
        ),
    ] = False,
) -> None:
    """Local-first, read-only analyzer for coding-agent session transcripts."""


def _format_mtime(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def _parse_iso_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _compute_summary(session: Session, *, redact_home: bool) -> dict[str, Any]:
    def _clean(val: str) -> str:
        return redact_home_paths(val) if redact_home else val

    steps_by_kind: Counter[str] = Counter()
    tool_calls_by_name: Counter[str] = Counter()
    warnings_by_code: Counter[str] = Counter()
    files_read: set[str] = set()
    files_written: set[str] = set()
    files_edited: set[str] = set()
    error_count = 0

    for step in session.steps:
        steps_by_kind[step.kind] += 1
        if step.kind == "error":
            error_count += 1
        for call in step.tool_calls:
            tool_calls_by_name[call.name] += 1
        if step.tool_result is not None:
            for fc in step.tool_result.file_changes:
                cleaned = _clean(fc.path)
                if fc.action == "read":
                    files_read.add(cleaned)
                elif fc.action == "write":
                    files_written.add(cleaned)
                elif fc.action == "edit":
                    files_edited.add(cleaned)

    for warn in session.warnings:
        warnings_by_code[warn.code] += 1

    start_dt = _parse_iso_utc(session.started_at)
    end_dt = _parse_iso_utc(session.ended_at)
    wall_seconds: int | None = None
    if start_dt is not None and end_dt is not None:
        wall_seconds = int((end_dt - start_dt).total_seconds())

    return {
        "id": session.id,
        "harness": session.harness,
        "data_variant": session.data_variant,
        "source_path": _clean(session.source_path),
        "started_at": session.started_at,
        "ended_at": session.ended_at,
        "wall_time_seconds": wall_seconds,
        "wall_time_note": "1s precision [ESTIMATE: includes idle gaps]",
        "total_steps": len(session.steps),
        "steps_by_kind": dict(sorted(steps_by_kind.items())),
        "tool_calls_by_name": dict(sorted(tool_calls_by_name.items())),
        "error_count": error_count,
        "files": {
            "read": sorted(files_read),
            "written": sorted(files_written),
            "edited": sorted(files_edited),
        },
        "background_tasks": len(session.background_tasks),
        "artifacts": len(session.artifacts),
        "warnings_by_code": dict(sorted(warnings_by_code.items())),
    }


def _resolve_session_path(session_id_or_path: str) -> Path:
    candidate = Path(session_id_or_path)
    if candidate.exists():
        return candidate

    for ref in discover_sessions():
        if ref.id == session_id_or_path or ref.id.startswith(session_id_or_path):
            return ref.path

    typer.echo(f"Session not found: {session_id_or_path}", err=True)
    raise typer.Exit(code=1)


def _print_summary_text(summary: dict[str, Any]) -> None:
    typer.echo(f"Session: {summary['id']} ({summary['harness']})")
    typer.echo(f"Source:  {summary['source_path']}")
    wall = summary["wall_time_seconds"]
    wall_str = f"{wall}s" if wall is not None else "unknown"
    typer.echo(f"Wall time: {wall_str} ({summary['wall_time_note']})")
    typer.echo(f"Total steps: {summary['total_steps']}")
    typer.echo(f"Errors: {summary['error_count']}")
    typer.echo(f"Background tasks: {summary['background_tasks']}")
    typer.echo(f"Artifacts: {summary['artifacts']}")

    typer.echo("\nSteps by kind:")
    for kind, count in summary["steps_by_kind"].items():
        typer.echo(f"  {kind}: {count}")

    typer.echo("\nTool calls by name:")
    if summary["tool_calls_by_name"]:
        for name, count in summary["tool_calls_by_name"].items():
            typer.echo(f"  {name}: {count}")
    else:
        typer.echo("  (none)")

    files = summary["files"]
    typer.echo("\nFiles:")
    for bucket in ("read", "written", "edited"):
        items = files[bucket]
        typer.echo(f"  {bucket} ({len(items)}):")
        for item in items:
            typer.echo(f"    {item}")

    typer.echo("\nWarnings by code:")
    if summary["warnings_by_code"]:
        for code, count in summary["warnings_by_code"].items():
            typer.echo(f"  {code}: {count}")
    else:
        typer.echo("  (none)")


@app.command()
def sessions(
    root: Annotated[
        list[Path] | None,
        typer.Option("--root", help="Override root directory to scan (repeatable)."),
    ] = None,
    limit: Annotated[
        int | None,
        typer.Option("--limit", min=1, help="Maximum number of sessions to display."),
    ] = None,
) -> None:
    """List discovered Antigravity sessions (metadata only, never reads content)."""
    refs = discover_sessions(roots=root)
    if limit is not None:
        refs = refs[:limit]
    if not refs:
        typer.echo("No sessions found.")
        return
    for ref in refs:
        full_tag = "full" if ref.has_full_transcript else "short"
        typer.echo(
            f"{ref.id}  {ref.variant:15s}  {_format_mtime(ref.mtime)}  {ref.size:>10d}B  {full_tag}"
        )


@app.command()
def summary(
    session_id_or_path: Annotated[
        str,
        typer.Argument(help="Session UUID (or prefix) or filesystem path."),
    ],
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Print aggregate summary as JSON."),
    ] = False,
    no_redact_home: Annotated[
        bool,
        typer.Option("--no-redact-home", help="Do not replace user home paths with <HOME>."),
    ] = False,
) -> None:
    """Print an aggregate summary of a session (never prints raw message content)."""
    target = _resolve_session_path(session_id_or_path)
    try:
        parsed = parse_session(target)
    except FileNotFoundError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    data = _compute_summary(parsed, redact_home=not no_redact_home)
    if as_json:
        typer.echo(json.dumps(data, indent=2))
    else:
        _print_summary_text(data)


def _print_report_text(report: SessionReport) -> None:
    typer.echo(f"Session: {report.session_id} ({report.harness})")
    typer.echo(f"Format hint: {report.format_version_hint or 'unknown'}")

    tl = report.timeline
    wall = f"{tl.wall_time_seconds}s" if tl.wall_time_seconds is not None else "unknown"
    typer.echo("\nTimeline:")
    typer.echo(f"  wall_time: {wall} (1s precision)")
    typer.echo(
        f"  active_time [ESTIMATE]: {tl.active_time_seconds}s "
        f"(idle_threshold={tl.idle_threshold_seconds}s, idle_gaps={tl.idle_gap_count})"
    )

    tools = report.tools
    typer.echo("\nTools:")
    typer.echo(
        f"  total_calls: {tools.total_calls}, error_steps: {tools.error_step_count}, "
        f"multi_call_turns: {tools.multi_call_turn_count}, max_per_turn: {tools.max_calls_per_turn}"
    )
    for t in tools.by_tool:
        typer.echo(
            f"  {t.name}: calls={t.calls} ok={t.successes} fail={t.failures} unpaired={t.unpaired}"
        )

    files = report.files
    typer.echo("\nFiles:")
    typer.echo(
        f"  unique={files.unique_files} read={files.total_read} "
        f"written={files.total_written} edited={files.total_edited}"
    )

    typer.echo("\nLoops [ESTIMATE]:")
    if report.loops:
        for f in report.loops:
            typer.echo(
                f"  [{f.detector}] steps {f.start_step}-{f.end_step} (x{f.count}): {f.summary}"
            )
    else:
        typer.echo("  (none)")

    tok = report.tokens
    typer.echo("\nTokens:")
    if not tok.available:
        typer.echo(f"  {tok.note or 'not available in this format'}")
    else:
        typer.echo(
            f"  input={tok.total_input_tokens} output={tok.total_output_tokens} "
            f"cache_read={tok.total_cache_read_tokens}"
        )
        typer.echo(f"  note: {tok.note}")
        if tok.estimated_tokens_per_tool_call is not None:
            typer.echo(
                f"  tokens_per_tool_call [ESTIMATE]: {tok.estimated_tokens_per_tool_call:.1f}"
            )
        if tok.detected_drops:
            typer.echo(f"  context_drops [ESTIMATE]: {len(tok.detected_drops)}")
        if tok.estimated_cost_usd is not None:
            typer.echo(f"  cost_usd [ESTIMATE]: ${tok.estimated_cost_usd:.6f} ({tok.pricing_note})")


@app.command()
def analyze(
    session_id_or_path: Annotated[
        str | None,
        typer.Argument(help="Session UUID (or prefix) or filesystem path."),
    ] = None,
    demo: Annotated[
        bool,
        typer.Option("--demo", help="Analyze the bundled synthetic demo session."),
    ] = False,
    as_json: Annotated[
        bool,
        typer.Option("--json", help="Emit versioned JSON report (schemaVersion=1)."),
    ] = False,
    idle_threshold: Annotated[
        int,
        typer.Option(
            "--idle-threshold",
            min=1,
            help="Idle gap threshold in seconds for active_time [ESTIMATE] (default 300).",
        ),
    ] = 300,
    pricing: Annotated[
        Path | None,
        typer.Option(
            "--pricing",
            help="Optional TOML file with per-1M token prices for cost [ESTIMATE].",
        ),
    ] = None,
    no_redact_home: Annotated[
        bool,
        typer.Option("--no-redact-home", help="Do not replace user home paths with <HOME>."),
    ] = False,
    repeat_threshold: Annotated[
        int,
        typer.Option("--repeat-threshold", min=2, help="Min repeats for repeated_tool_call."),
    ] = 3,
    edit_threshold: Annotated[
        int,
        typer.Option("--edit-threshold", min=2, help="Min edits for repeated_file_edit."),
    ] = 3,
    error_threshold: Annotated[
        int,
        typer.Option("--error-threshold", min=2, help="Min failures for error_burst."),
    ] = 3,
) -> None:
    """Run timeline, tools, files, loops [ESTIMATE], and token analytics on a session."""
    if demo:
        target = DEMO_SESSION_DIR
    elif session_id_or_path is not None:
        target = _resolve_session_path(session_id_or_path)
    else:
        typer.echo("Provide a session id/path or pass --demo.", err=True)
        raise typer.Exit(code=1)
    try:
        parsed = parse_session(target)
    except FileNotFoundError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc

    pricing_map = load_pricing_toml(pricing) if pricing is not None else None
    report = analyze_session(
        parsed,
        idle_threshold_seconds=idle_threshold,
        pricing=pricing_map,
        redact_home=not no_redact_home,
        repeat_threshold=repeat_threshold,
        edit_threshold=edit_threshold,
        error_threshold=error_threshold,
    )
    if as_json:
        typer.echo(report.model_dump_json(indent=2))
    else:
        _print_report_text(report)


@app.command()
def serve(
    host: Annotated[
        str,
        typer.Option("--host", help="Bind host (defaults to 127.0.0.1; other hosts refused)."),
    ] = "127.0.0.1",
    port: Annotated[
        int,
        typer.Option("--port", min=1, max=65535, help="Port to bind on (default 8765)."),
    ] = 8765,
    root: Annotated[
        list[Path] | None,
        typer.Option("--root", help="Override root directory to scan (repeatable)."),
    ] = None,
    session_path: Annotated[
        list[Path] | None,
        typer.Option("--session-path", help="Explicitly register an extra session folder."),
    ] = None,
    pricing: Annotated[
        Path | None,
        typer.Option("--pricing", help="Optional TOML file with per-1M token prices."),
    ] = None,
    open_browser: Annotated[
        bool,
        typer.Option("--open/--no-open", help="Open the local URL in the default browser."),
    ] = False,
    allow_unredacted: Annotated[
        bool,
        typer.Option("--allow-unredacted", help="Allow ?redact=false API queries."),
    ] = False,
    unsafe_host: Annotated[
        bool,
        typer.Option(
            "--unsafe-host",
            help="Allow binding non-loopback host and disable Host header check.",
        ),
    ] = False,
    demo: Annotated[
        bool,
        typer.Option("--demo", help="Serve only the bundled synthetic demo session."),
    ] = False,
) -> None:
    """Start the local, read-only web viewer server (no CORS, no writes, no telemetry)."""
    import webbrowser

    import uvicorn

    from agent_trace.server import create_app

    if host not in ("127.0.0.1", "localhost", "::1"):
        if not unsafe_host:
            typer.echo(
                f"Refusing to bind non-loopback host '{host}'. Pass --unsafe-host to override.",
                err=True,
            )
            raise typer.Exit(code=1)
        typer.echo(
            f"WARNING: Binding non-loopback host '{host}' with --unsafe-host enabled!",
            err=True,
        )

    pricing_map = load_pricing_toml(pricing) if pricing is not None else None
    effective_roots: list[Path] | None = [] if demo else root
    effective_extras: list[Path] = list(session_path or [])
    if demo:
        effective_extras.extend(DEMO_SESSION_DIRS)
    app_instance = create_app(
        roots=effective_roots,
        extra_session_paths=effective_extras,
        allow_unredacted=allow_unredacted,
        unsafe_host=unsafe_host,
        pricing=pricing_map,
    )
    url = f"http://{host}:{port}/"
    typer.echo(f"agent-trace listening at {url} (read-only, Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    uvicorn.run(app_instance, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    app()
