"""Tests for lightweight read-only Antigravity session discovery."""

from __future__ import annotations

from pathlib import Path

from agent_trace.adapters.antigravity.discovery import (
    DEFAULT_ROOTS,
    SessionRef,
    discover_sessions,
)


def _make_brain_session(root: Path, session_id: str, *, full: bool = True, content: str = "{}\n"):
    logs = root / "brain" / session_id / ".system_generated" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    name = "transcript_full.jsonl" if full else "transcript.jsonl"
    tf = logs / name
    tf.write_text(content, encoding="utf-8")
    return root / "brain" / session_id


def test_default_roots_use_home_directory() -> None:
    home = Path.home()
    assert home / ".gemini" / "antigravity" in DEFAULT_ROOTS
    assert home / ".gemini" / "antigravity-ide" in DEFAULT_ROOTS
    assert home / ".gemini" / "antigravity-cli" in DEFAULT_ROOTS


def test_discover_sessions_across_multiple_roots_keeps_duplicates(tmp_path: Path) -> None:
    shared_id = "11111111-1111-1111-1111-111111111111"
    other_id = "22222222-2222-2222-2222-222222222222"

    root_a = tmp_path / "antigravity"
    root_b = tmp_path / "antigravity-ide"
    _make_brain_session(root_a, shared_id, full=True, content='{"a":1}\n')
    _make_brain_session(root_b, shared_id, full=False, content='{"b":2}\n')
    _make_brain_session(root_b, other_id, full=True, content='{"c":3}\n')

    # Folder without transcript should be ignored
    (root_a / "brain" / "tempmediaStorage").mkdir(parents=True)
    (root_a / "brain" / "33333333-3333-3333-3333-333333333333").mkdir(parents=True)

    refs = discover_sessions([root_a, root_b])
    assert len(refs) == 3
    assert all(isinstance(r, SessionRef) for r in refs)

    shared = [r for r in refs if r.id == shared_id]
    assert len(shared) == 2
    variants = {r.variant for r in shared}
    assert variants == {"antigravity", "antigravity-ide"}
    by_var = {r.variant: r for r in shared}
    assert by_var["antigravity"].has_full_transcript is True
    assert by_var["antigravity-ide"].has_full_transcript is False
    assert by_var["antigravity"].size > 0
    assert by_var["antigravity"].mtime > 0


def test_discover_sessions_handles_missing_root(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    assert discover_sessions([missing]) == []
