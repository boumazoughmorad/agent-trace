"""Reproducible screenshot generator for agent-trace (dev-only, uses Playwright).

Usage:
    uv sync --group docs
    uv run playwright install chromium
    uv run python scripts/capture_screenshots.py

Starts `agent-trace serve --demo` on a free 127.0.0.1 port, blocks every
non-local network request (fails loudly on any attempt), captures all PNGs
into docs/img/, and terminates the server cleanly in a finally block.
"""

from __future__ import annotations

import base64
import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, Route, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "img"
MAX_PNG_BYTES = 500 * 1024


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_health(base_url: str, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/api/v1/health", timeout=2) as res:
                if res.status == 200:
                    return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            time.sleep(0.2)
    raise RuntimeError(f"Demo server did not become healthy at {base_url}: {last_err}")


def _fetch_sessions(base_url: str) -> list[dict[str, Any]]:
    with urllib.request.urlopen(f"{base_url}/api/v1/sessions", timeout=5) as res:
        data: dict[str, Any] = json.loads(res.read().decode("utf-8"))
        sessions: list[dict[str, Any]] = data["sessions"]
        return sessions


def _guard_local_only(base_url: str, violations: list[str]) -> Any:
    def _handler(route: Route) -> None:
        url = route.request.url
        if url.startswith(base_url) or url.startswith("data:") or url.startswith("about:"):
            route.continue_()
            return
        violations.append(url)
        route.abort()

    return _handler


def _wait_chart(page: Page) -> None:
    page.wait_for_selector(".uplot canvas", timeout=10000)
    page.wait_for_timeout(350)


def _save(page: Page, name: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUT_DIR / name
    page.screenshot(path=str(target), full_page=False)
    size = target.stat().st_size
    status = "OK" if size <= MAX_PNG_BYTES else "LARGE"
    print(f"  captured {name:24s} ({size / 1024:6.1f} KB) [{status}]")
    return target


def _launch_browser(playwright: Any) -> Any:
    """Launch Playwright Chromium, falling back to system Chrome if not downloaded."""
    try:
        return playwright.chromium.launch()
    except Exception:  # noqa: BLE001
        return playwright.chromium.launch(channel="chrome")


def _capture_social_preview(base_url: str, hero_path: Path, violations: list[str]) -> None:
    logo_b64 = base64.b64encode((OUT_DIR / "logo.png").read_bytes()).decode("ascii")
    hero_b64 = base64.b64encode(hero_path.read_bytes()).decode("ascii")
    html = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; width: 1280px; height: 640px; overflow: hidden;
    background: #f7f8fa; color: #1a2028;
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    display: flex; align-items: center; justify-content: space-between;
    padding: 56px 64px; gap: 48px;
  }}
  .left {{ max-width: 470px; }}
  .brand {{ display: flex; align-items: center; gap: 18px; margin-bottom: 22px; }}
  .brand img {{ width: 64px; height: 64px; border-radius: 14px; object-fit: cover; }}
  .brand h1 {{ margin: 0; font-size: 46px; letter-spacing: -0.03em; color: #1a43e1; }}
  p {{ margin: 0 0 24px; font-size: 22px; line-height: 1.4; color: #37404c; }}
  .pills {{ display: flex; gap: 10px; flex-wrap: wrap; }}
  .pill {{
    font-size: 14px; font-weight: 600; padding: 6px 12px; border-radius: 6px;
    background: #eef2fe; color: #1a43e1; border: 1px solid #b3c4f9;
  }}
  .frame {{
    width: 660px; height: 412px; overflow: hidden; border-radius: 10px;
    border: 1px solid #cbd2dc; background: #ffffff;
    box-shadow: 0 12px 32px rgba(26, 32, 40, 0.14);
    flex-shrink: 0;
  }}
  .frame img {{ width: 100%; height: auto; display: block; }}
</style>
</head>
<body>
  <div class="left">
    <div class="brand">
      <img src="data:image/png;base64,{logo_b64}" alt="agent-trace logo" />
      <h1>agent-trace</h1>
    </div>
    <p>Local-first, read-only viewer and analyzer for AI coding-agent session transcripts.</p>
    <div class="pills">
      <span class="pill">100% local</span>
      <span class="pill">Zero CDN</span>
      <span class="pill">MIT License</span>
    </div>
  </div>
  <div class="frame">
    <img src="data:image/png;base64,{hero_b64}" alt="agent-trace screenshot" />
  </div>
</body>
</html>"""
    with sync_playwright() as p:
        browser = _launch_browser(p)
        ctx = browser.new_context(viewport={"width": 1280, "height": 640}, device_scale_factor=1)
        page = ctx.new_page()
        page.route("**/*", _guard_local_only(base_url, violations))
        page.set_content(html, wait_until="load")
        page.wait_for_timeout(150)
        _save(page, "social-preview.png")
        browser.close()


def main() -> int:
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-m", "agent_trace.cli.main", "serve", "--demo", "--port", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    violations: list[str] = []
    try:
        _wait_health(base_url)
        sessions = _fetch_sessions(base_url)
        by_label = {s["label"]: s["id"] for s in sessions}
        demo_id = by_label["demo-session"]
        print(f"Capturing from {base_url} ({len(sessions)} demo sessions)...")

        with sync_playwright() as p:
            browser = _launch_browser(p)

            # Light theme context
            light_ctx = browser.new_context(
                viewport={"width": 1440, "height": 900},
                device_scale_factor=1.5,
                color_scheme="light",
                reduced_motion="reduce",
                timezone_id="UTC",
                locale="en-US",
            )
            page = light_ctx.new_page()
            page.route("**/*", _guard_local_only(base_url, violations))

            # 1. Sessions list (wait for background stats warming refresh)
            page.goto(f"{base_url}/#/", wait_until="networkidle")
            page.wait_for_selector("table.data-table tbody tr", timeout=10000)
            page.wait_for_timeout(900)
            _save(page, "sessions-list.png")

            # 2. Timeline + inspector (select step #12 parallel edit+write showing tool args & paired results)
            page.goto(f"{base_url}/#/sessions/{demo_id}/timeline?step=12", wait_until="networkidle")
            page.wait_for_selector(".detail-pane strong.mono", timeout=10000)
            page.wait_for_timeout(300)
            _save(page, "timeline-inspector.png")

            # 3. Analytics overview (light) + hero-light
            page.goto(f"{base_url}/#/sessions/{demo_id}/analytics", wait_until="networkidle")
            _wait_chart(page)
            _save(page, "analytics-overview.png")
            hero_light = _save(page, "hero-light.png")

            # 4. Files tab
            page.goto(f"{base_url}/#/sessions/{demo_id}/files", wait_until="networkidle")
            page.wait_for_selector("table.data-table tbody tr", timeout=10000)
            page.wait_for_timeout(250)
            _save(page, "files-warnings.png")
            light_ctx.close()

            # Dark theme context
            dark_ctx = browser.new_context(
                viewport={"width": 1440, "height": 900},
                device_scale_factor=1.5,
                color_scheme="dark",
                reduced_motion="reduce",
                timezone_id="UTC",
                locale="en-US",
            )
            dpage = dark_ctx.new_page()
            dpage.route("**/*", _guard_local_only(base_url, violations))

            # 5. Analytics dark + hero-dark
            dpage.goto(f"{base_url}/#/sessions/{demo_id}/analytics", wait_until="networkidle")
            _wait_chart(dpage)
            _save(dpage, "analytics-dark.png")
            _save(dpage, "hero-dark.png")
            dark_ctx.close()
            browser.close()

        _capture_social_preview(base_url, hero_light, violations)

        if violations:
            print(f"ERROR: Blocked non-local request(s): {violations}", file=sys.stderr)
            return 1
        print("Done. Zero non-local requests detected.")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
