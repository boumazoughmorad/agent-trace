"""Bundled synthetic demo sessions (zero private data)."""

from __future__ import annotations

from pathlib import Path

_DEMO_ROOT = Path(__file__).resolve().parent

DEMO_SESSION_DIR: Path = _DEMO_ROOT / "demo-session"

DEMO_SESSION_DIRS: tuple[Path, ...] = (
    _DEMO_ROOT / "demo-session",
    _DEMO_ROOT / "invoice-export-refactor",
    _DEMO_ROOT / "auth-migration",
    _DEMO_ROOT / "billing-sync-worker",
    _DEMO_ROOT / "flaky-tests-hunt",
)
