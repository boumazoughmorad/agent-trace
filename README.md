<div align="center">
  <img src="docs/img/logo.png" alt="agent-trace logo" width="84" />
  <h1>agent-trace</h1>
  <p>Local-first, read-only viewer and analyzer for AI coding-agent session transcripts.</p>
  <p>
    <a href="https://github.com/boumazoughmorad/agent-trace/actions/workflows/ci.yml"><img src="https://github.com/boumazoughmorad/agent-trace/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
    <img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT" />
    <img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue.svg" alt="Python 3.11 | 3.12 | 3.13" />
    <img src="https://img.shields.io/badge/privacy-100%25%20local-156d3b.svg" alt="100% local" />
  </p>
</div>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/hero-dark.png" />
    <img src="docs/img/hero-light.png" alt="agent-trace analytics overview" width="900" />
  </picture>
</p>

- **Zero egress, zero telemetry:** runs strictly on `127.0.0.1` with vendored assets, `Host` validation, no CORS, and home paths redacted by default.
- **Format-drift tolerant:** handles Google Antigravity `jul-style`, `aug26-style`, `aug27-style`, and `dec-style` (`agy 1.6.x`) transcripts, out-of-order flushes, and `step_index` restarts without crashing.
- **Honest analytics:** every heuristic (`active_time`, loops, `context_size`, compaction drops, optional pricing cost) is explicitly tagged `[ESTIMATE]` with its exact definition.

> **Status:** `0.1.0` alpha — Antigravity JSONL + brain auxiliary files (v1 scope).

## 30-Second Quickstart (no Antigravity required)

```bash
git clone https://github.com/boumazoughmorad/agent-trace.git
cd agent-trace
uv sync
uv run agent-trace serve --demo --open
```

Or try directly with `uvx` (without cloning):

```bash
uvx --from git+https://github.com/boumazoughmorad/agent-trace agent-trace serve --demo --open
```

## CLI Commands

```bash
# List discovered Antigravity sessions (metadata only — never reads content)
agent-trace sessions
agent-trace sessions --root /path/to/antigravity-ide --limit 20

# Quick aggregate summary (never prints raw message content)
agent-trace summary <session-id-or-path> [--json] [--no-redact-home]

# Full analytics report (timeline, tools, files, loops [ESTIMATE], tokens)
agent-trace analyze --demo
agent-trace analyze <session-id-or-path> --json --idle-threshold 300
agent-trace analyze <session-id-or-path> --pricing pricing.example.toml

# Local read-only web UI (127.0.0.1:8765)
agent-trace serve --demo
agent-trace serve --session-path /path/to/brain-folder --pricing pricing.example.toml
```

## Screenshots

*All screenshots below are captured from the bundled synthetic demo sessions (`agent-trace serve --demo`).*

### Sessions discovery table
<img src="docs/img/sessions-list.png" alt="Sessions list view" width="900" />

### Timeline & step inspector
<img src="docs/img/timeline-inspector.png" alt="Timeline master-detail inspector" width="900" />

### Analytics (light & dark)
<img src="docs/img/analytics-overview.png" alt="Analytics overview light mode" width="900" />
<img src="docs/img/analytics-dark.png" alt="Analytics overview dark mode" width="900" />

### File touches
<img src="docs/img/files-warnings.png" alt="File touches table" width="900" />

## Why Not X?

Comparison based on public repository summaries (where a detail was not verified directly, it is marked **unverified**):

| Tool | License | Primary Focus | How `agent-trace` Differs |
| :--- | :--- | :--- | :--- |
| `skillsynchq/txcript` | Apache 2.0 | Rust CLI/lib/WASM for translating & continuing sessions across harnesses. | Focuses on portability/translation rather than a local analytics web viewer. |
| `glaforge/antigravity-brain-visualizer` | Apache 2.0 | Web visualizer for Antigravity JSONL transcripts. | `agent-trace` emphasizes a harness-agnostic schema, explicit `[ESTIMATE]` badges, drift tolerance, and redaction-by-default. |
| `elviscjn-cjn/antigravity-context-viewer` | MIT | Context meter, speed/heatmap tracking, cost estimation. | `agent-trace` ships full trace inspection, loop detectors, user-supplied pricing only, and versioned JSON output. |
| `kenn-io/agentsview` | Unverified | Multi-agent session browser/viewer. | Antigravity IDE format-drift handling and security model: unverified. |
| `mjacobs/agy-reader` | Unverified | CLI reader/exporter for Antigravity DBs and JSONL/protobuf. | CLI export focus rather than interactive local viewer + analytics. |

## Supported Format Styles & Drift Policy

| Style | Observed Date | Key Traits |
| :--- | :--- | :--- |
| `jul-style` | Jul 2026 | `EPHEMERAL_MESSAGE`, `GENERIC` (`schedule`/`manage_task`), no tokens/model/exit codes. |
| `aug26-style` | Aug 26, 2026 | Adds `CHECKPOINT`, `ERROR_MESSAGE` (`error`, `error_code`), `GREP_SEARCH`. |
| `aug27-style` | Aug 27, 2026 | Adds `exit_code` on completed `RUN_COMMAND`, plus `messages/*.json` & `tasks/task-*.log`. |
| `dec-style` | Dec 2026 (`agy 1.6.x`) | Adds `model`, `input_tokens`, `output_tokens`, `cache_read_tokens`; parallel multi-call turns; all tool results as `GENERIC`; `read_file`/`write_file`/`edit_file` (`Path`). |

**Drift policy:** Unknown event types map to `kind: "unknown"` with `raw_type` and `extra` preserved losslessly. Corrupt lines, gaps, out-of-order flushes, and duplicate `step_index` values emit warnings and never crash ingestion.

## Exact vs `[ESTIMATE]`

- **Exact (as recorded in JSONL):** step counts, `wall_time_seconds` (1s precision), tool call counts, `exit_code` (when present), file touches from documented args, raw `input_tokens` / `output_tokens` / `cache_read_tokens`.
- **`[ESTIMATE]` (labelled in UI, CLI, and docs):** `active_time_seconds`, `slowest_steps`, `loops` (3 heuristic detectors), `context_size = input_tokens + cache_read_tokens`, `detected_drops`, `estimated_tokens_per_tool_call`, `estimated_cost_usd` (only with user-supplied `--pricing`).

Full definitions: [docs/analytics.md](docs/analytics.md).

## Limitations (v1)

- No SQLite/protobuf decoding yet (legacy `.db`/`.pb` files are not parsed).
- Positional tool call ↔ result pairing (Antigravity JSONL has no `tool_call_id`).
- No hard-coded model pricing; cost requires a user-supplied TOML file.
- Whether `input_tokens` includes `cache_read_tokens` is unverified (see [docs/design/open-questions.md](docs/design/open-questions.md)).

## Privacy & Security

- **100% local & read-only:** Binds to `127.0.0.1` only (`--unsafe-host` required to override); no writes, no CORS headers, no telemetry.
- **Hardened viewer:** `Host` header validation (DNS-rebinding protection), opaque session IDs, zero `innerHTML`, zero external CDN assets (Preact, htm, uPlot vendored with SHA-256 checksums in `src/agent_trace/web/static/vendor/VENDORED.md`).
- **Redaction default:** Home paths replaced with `<HOME>` unless `--allow-unredacted` is passed.

See [docs/security.md](docs/security.md) and [SECURITY.md](SECURITY.md).

## Contributing & Roadmap

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add a new harness adapter or submit an anonymized fixture.

**Roadmap:**
- Additional harness adapters (Claude Code, Codex, Cursor)
- Read-only SQLite + protobuf enrichment (v2)
- Expanded redaction rules for exports

## License

MIT — see [LICENSE](LICENSE). Vendored frontend asset licenses: [THIRD_PARTY_LICENSES](src/agent_trace/web/static/vendor/THIRD_PARTY_LICENSES).
