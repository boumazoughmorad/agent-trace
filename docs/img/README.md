# Screenshots & Brand Assets

All images in this directory are generated from the **bundled synthetic demo sessions** (`agent-trace serve --demo`) — zero private data.

## Regenerating Screenshots

```bash
uv sync --group docs
uv run playwright install chromium
uv run python scripts/capture_screenshots.py
```

## Assets

- `logo.svg` — icon-only trace/timeline mark (works on light and dark backgrounds).
- `logo-wordmark.svg` — icon + `agent-trace` wordmark.
- `hero-light.png` / `hero-dark.png` — README hero view (Analytics overview, light & dark).
- `sessions-list.png` — Sessions discovery table with all 5 synthetic demo sessions.
- `timeline-inspector.png` — Master-detail timeline with formatted JSON args & paired result.
- `analytics-overview.png` / `analytics-dark.png` — Context-size curve with confirmed compaction marker, tool usage bars, wall vs active time strip, loops, and token totals.
- `files-warnings.png` — File touches table with step jump links.
- `social-preview.png` (`1280×640`) — upload manually in **GitHub → Repository Settings → Social preview**.
