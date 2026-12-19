"""Lightweight read-only session discovery for Google Antigravity roots."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

DEFAULT_ROOTS: tuple[Path, ...] = (
    Path.home() / ".gemini" / "antigravity",
    Path.home() / ".gemini" / "antigravity-ide",
    Path.home() / ".gemini" / "antigravity-cli",
)


@dataclass(frozen=True, slots=True)
class SessionRef:
    """Lightweight metadata pointer to a discovered session (never reads content)."""

    id: str
    variant: str
    path: Path
    mtime: float
    size: int
    has_full_transcript: bool


def discover_sessions(roots: Sequence[Path] | None = None) -> list[SessionRef]:
    """Scan Antigravity data roots for brain/<id> sessions with transcript JSONL files.

    Lists directory entries and stat metadata only — never opens or reads file content.
    If the same session UUID appears in multiple roots, both entries are returned.
    Results are sorted newest-first by mtime.
    """
    search_roots = DEFAULT_ROOTS if roots is None else tuple(roots)
    refs: list[SessionRef] = []

    for root in search_roots:
        brain_dir = root / "brain"
        if not brain_dir.is_dir():
            continue
        variant = root.name
        try:
            entries = list(brain_dir.iterdir())
        except OSError:
            continue

        for entry in entries:
            if not entry.is_dir():
                continue
            logs_dir = entry / ".system_generated" / "logs"
            if not logs_dir.is_dir():
                continue

            full_file = logs_dir / "transcript_full.jsonl"
            short_file = logs_dir / "transcript.jsonl"
            has_full = full_file.is_file()
            target_file = full_file if has_full else short_file
            if not target_file.is_file():
                continue

            try:
                stat = target_file.stat()
            except OSError:
                continue

            refs.append(
                SessionRef(
                    id=entry.name,
                    variant=variant,
                    path=entry,
                    mtime=stat.st_mtime,
                    size=stat.st_size,
                    has_full_transcript=has_full,
                )
            )

    refs.sort(key=lambda r: r.mtime, reverse=True)
    return refs
