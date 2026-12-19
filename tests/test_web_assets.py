"""Smoke tests and security invariants for packaged static web assets."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from agent_trace.server.app import create_app

STATIC_DIR = Path(__file__).resolve().parent.parent / "src" / "agent_trace" / "web" / "static"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "antigravity"


def test_serves_index_static_assets_and_api() -> None:
    app = create_app(roots=[], extra_session_paths=[FIXTURES / "dec-style"])
    client = TestClient(app, base_url="http://127.0.0.1:8765")

    index = client.get("/")
    assert index.status_code == 200
    assert "agent-trace" in index.text

    for rel in (
        "/static/favicon-32.png",
        "/static/apple-touch-icon.png",
        "/static/logo-64.png",
        "/static/styles.css",
        "/static/js/api.js",
        "/static/js/icons.js",
        "/static/js/components.js",
        "/static/js/app.js",
        "/static/js/timeline.js",
        "/static/js/analytics.js",
        "/static/js/aux_tabs.js",
        "/static/vendor/preact.module.js",
        "/static/vendor/hooks.module.js",
        "/static/vendor/htm.module.js",
        "/static/vendor/uPlot.esm.js",
        "/static/vendor/uPlot.min.css",
        "/static/vendor/THIRD_PARTY_LICENSES",
    ):
        res = client.get(rel)
        assert res.status_code == 200, f"failed serving {rel}"

    assert client.get("/api/v1/health").status_code == 200
    assert len(client.get("/api/v1/sessions").json()["sessions"]) == 1


def test_no_external_urls_in_app_static_assets() -> None:
    url_re = re.compile(r"https?://", re.IGNORECASE)
    checked = 0
    for path in sorted(STATIC_DIR.rglob("*")):
        if not path.is_file():
            continue
        if "vendor" in path.parts:
            continue
        if path.suffix not in {".html", ".css", ".js"}:
            continue
        checked += 1
        text = path.read_text(encoding="utf-8")
        # Strip JS/CSS block comments and line comments
        stripped = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        stripped = re.sub(r"//[^\n]*", "", stripped)
        assert not url_re.search(stripped), f"External URL found in {path}"
    assert checked >= 6


def test_no_inner_html_in_app_ui() -> None:
    forbidden = re.compile(r"\b(?:innerHTML|outerHTML|dangerouslySetInnerHTML)\b")
    for path in sorted((STATIC_DIR / "js").glob("*.js")):
        text = path.read_text(encoding="utf-8")
        assert not forbidden.search(text), f"Unsafe DOM sink found in {path}"
    index_text = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    assert not forbidden.search(index_text)


def test_no_remote_fonts_or_images_in_app_assets() -> None:
    patterns = [
        re.compile(r"url\(\s*['\"]?https?://", re.IGNORECASE),
        re.compile(r"@import\s+['\"]?https?://", re.IGNORECASE),
        re.compile(r"<link[^>]+href=['\"]?https?://", re.IGNORECASE),
        re.compile(r"<img[^>]+src=['\"]?https?://", re.IGNORECASE),
    ]
    for path in sorted(STATIC_DIR.rglob("*")):
        if not path.is_file() or "vendor" in path.parts:
            continue
        if path.suffix not in {".html", ".css", ".js"}:
            continue
        text = path.read_text(encoding="utf-8")
        for pat in patterns:
            assert not pat.search(text), f"Remote resource reference found in {path}"
