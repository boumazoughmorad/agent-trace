"""Minimal home-directory path redaction."""

from __future__ import annotations

import re

_WIN_HOME_RE = re.compile(r"[A-Za-z]:\\Users\\[^\\\"'/\r\n]+", re.IGNORECASE)
_WIN_HOME_FWD_RE = re.compile(r"[A-Za-z]:/Users/[^\\\"'/\r\n]+", re.IGNORECASE)
_POSIX_HOME_RE = re.compile(r"/(?:home|Users)/[^\\\"'/\r\n]+")


def redact_home_paths(text: str) -> str:
    """Replace Windows and POSIX user home directory prefixes with ``<HOME>``."""
    result = _WIN_HOME_RE.sub("<HOME>", text)
    result = _WIN_HOME_FWD_RE.sub("<HOME>", result)
    result = _POSIX_HOME_RE.sub("<HOME>", result)
    return result
