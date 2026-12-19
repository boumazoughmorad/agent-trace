# agent-trace

Local-first, read-only viewer and analyzer for AI coding-agent session transcripts.
Inspect timelines, tool calls, file touches, loops, and token/context curves from Google Antigravity transcripts.
100% offline, zero CDN, no telemetry, home paths redacted by default.

> **Status:** `0.1.0` alpha — Antigravity JSONL + brain auxiliary files (v1 scope).

## 30-Second Quickstart (no Antigravity required)

```bash
uv tool install agent-trace   # or: pipx install agent-trace
agent-trace serve --demo --open
```

From source:

```bash
git clone https://github.com/boumazough/agent-trace.git
cd agent-trace
uv sync
uv run agent-trace serve --demo --open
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

Placeholders are listed in [docs/img/README.md](docs/img/README.md).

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
