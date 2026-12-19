"""Typer CLI for agent-trace (sessions and summary)."""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

import typer

from agent_trace.adapters.antigravity import discover_sessions, parse_session
from agent_trace.redaction import redact_home_paths
from agent_trace.schema import Session

app = typer.Typer(
    name="agent-trace",
    help="Local-first, read-only analyzer for coding-agent session transcripts.",
    no_args_is_help=True,
)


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
            f"{ref.id}  {ref.variant:15s}  {_format_mtime(ref.mtime)}  "
            f"{ref.size:>10d}B  {full_tag}"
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


if __name__ == "__main__":
    app()
