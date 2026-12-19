"""File touch statistics (read / written / edited counts and first/last step)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from agent_trace.redaction import redact_home_paths
from agent_trace.schema import Session


class FileTouch(BaseModel):
    """Aggregated read/write/edit activity for a single file path."""

    path: str
    read_count: int = 0
    write_count: int = 0
    edit_count: int = 0
    first_step: int
    last_step: int


class FileStats(BaseModel):
    """Session-level file touch summary."""

    total_read: int = 0
    total_written: int = 0
    total_edited: int = 0
    unique_files: int = 0
    files: list[FileTouch] = Field(default_factory=list)


def compute_file_stats(session: Session, *, redact_home: bool = True) -> FileStats:
    """Aggregate read, write, and edit touches from paired tool results."""
    by_path: dict[str, FileTouch] = {}
    total_read = 0
    total_written = 0
    total_edited = 0

    for step in session.steps:
        if step.tool_result is None:
            continue
        for fc in step.tool_result.file_changes:
            if fc.action not in ("read", "write", "edit"):
                continue
            path = redact_home_paths(fc.path) if redact_home else fc.path
            touch = by_path.get(path)
            if touch is None:
                touch = FileTouch(path=path, first_step=step.seq, last_step=step.seq)
                by_path[path] = touch
            else:
                touch.first_step = min(touch.first_step, step.seq)
                touch.last_step = max(touch.last_step, step.seq)

            if fc.action == "read":
                touch.read_count += 1
                total_read += 1
            elif fc.action == "write":
                touch.write_count += 1
                total_written += 1
            elif fc.action == "edit":
                touch.edit_count += 1
                total_edited += 1

    files = [by_path[p] for p in sorted(by_path)]
    return FileStats(
        total_read=total_read,
        total_written=total_written,
        total_edited=total_edited,
        unique_files=len(files),
        files=files,
    )
