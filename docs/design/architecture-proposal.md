# Architecture Proposal

## 1. Design Principles
- **Local-first & read-only**: never modify `~/.gemini` files or SQLite DBs (always open SQLite with `?mode=ro`).
- **Privacy by default**: redaction layer runs before export, sharing, or fixture generation.
- **Tolerant parsing**: unknown event types, missing optional fields, out-of-order `step_index`, and format drift must never crash ingestion.
- **Zero-config discovery**: auto-scan `~/.gemini/antigravity` and `~/.gemini/antigravity-ide` (and `~/.gemini/antigravity-cli` if present), plus allow opening an arbitrary folder path.

## 2. Proposed Stack (Lightweight Local Tool)

> **Decision: Python (`>= 3.11`)** — The implementation uses Python (`src/` layout, package `agent_trace`, distribution `agent-trace`) managed with `uv` (`pyproject.toml` + `uv.lock`), **Pydantic v2** for the internal schema, **Typer** for the CLI, **pytest** for tests, **ruff** for lint/format, and **mypy** (strict) for type checking. Later phases will add a local **FastAPI** server on `127.0.0.1` and a bundled static web UI. The original Node/TypeScript note below is retained only as discovery history.

- **Backend / Parser / CLI**: Node.js + TypeScript (zero native build deps for v1 JSONL). Built-in `http` or Fastify/Hono serving REST API + static UI assets on `127.0.0.1`.
  - *Alternative*: Go or Rust single binary if distribution size matters more than contributor velocity.
- **Frontend UI**: Vite + React + TypeScript (or Svelte) — purely static SPA served locally.
- **Search**: In-memory inverted index or `sqlite` FTS5 (optional local cache DB stored under user cache, never touching `~/.gemini`).
- **v2 SQLite/Protobuf**: Read-only SQLite driver (`node:sqlite` or `better-sqlite3`) + lightweight protobuf wire decoder once schema is verified.

## 3. Module Layout

```text
packages/
  core/
    schema/         # Internal harness-agnostic types & runtime validation
    redaction/      # Secret & PII scrubber (paths, emails, URIs, tokens, UUIDs)
    analytics/      # Timeline, tool stats, file touches, loop heuristics, estimates
  adapters/
    antigravity/    # JSONL parser, step sorter, positional pairer, aux loader
                    # (messages/*.json, tasks/*.log, *.metadata.json)
    antigravity-db/ # [v2] Read-only SQLite + protobuf enrichment
  server/           # Local-only HTTP server (127.0.0.1) + CLI entrypoint
  web/              # Session list, timeline viewer, step inspector, search, stats
fixtures/
  anonymized/       # Sanitized JSONL fixtures mimicking drift across a/b/c
```

## 4. Scope: v1 vs v2

| Capability | v1 (JSONL + brain aux) | v2 (SQLite + Protobuf) |
| :--- | :---: | :---: |
| Auto-discover `antigravity` & `antigravity-ide` sessions | Yes | Yes |
| Parse `transcript_full.jsonl` (fallback `transcript.jsonl`) | Yes | Yes |
| Sort by `step_index`, detect gaps & out-of-order flushes | Yes | Yes |
| Positional tool call ↔ result pairing | Yes | Improved (if IDs exist in blob) |
| Load `messages/*.json`, `tasks/*.log`, `*.metadata.json` | Yes | Yes |
| Timeline, tool stats, file list, search, error summary | Yes | Yes |
| Recover steps omitted from JSONL (seen when SQLite `steps` row count exceeds JSONL line count) | No | Yes |
| Token counts, model name, cost, exact step durations | No | Only if decoded from `gen_metadata` |
| Subagent / parent-child session links | No | Investigate `parent_references` |
| Additional harnesses (Claude Code, Codex, etc.) | No | Planned via `adapters/` |

## 5. Tolerant Parser Strategy
1. **Line-level isolation**: invalid JSON line emits `BAD_JSON_LINE` warning and is skipped; parsing continues.
2. **Unknown event types**: mapped to `Step.kind = "unknown"` with `rawType` and full `extra` object preserved; UI renders a collapsible raw JSON card.
3. **Optional/drifting fields**: never assume `exit_code`, `error`, `error_code`, `content`, `thinking`, or `tool_calls` exist on a given record or version.
4. **Canonical ordering**: always sort steps by `step_index` ascending (tie-break by `created_at`, then `rawLine`), emitting `OUT_OF_ORDER_STEP` warnings so drift stays visible.
5. **Fallback normalization**: if only `transcript.jsonl` is available (3 IDE sessions lack `transcript_full.jsonl`), attempt `JSON.parse()` on each `tool_calls[].args` string value and emit `STRINGIFIED_ARGS_NORMALIZED` + `TRUNCATED_CONTENT` warnings.

## 6. Redaction Strategy
A deterministic, composable scrubber in `core/redaction/` with two modes:
- **Display mode (local)**: optional masking toggle in UI (off by default for the user's own machine, on by default for screenshots/exports).
- **Export / Share / Fixture mode (always on)**:
  - Home paths: `/home/<user>/...`, `/Users/<user>/...`, `C:\Users\<user>\...` → `<HOME>/...`
  - Emails → `<EMAIL>`
  - Connection strings (`postgres://`, `postgresql://`, `mysql://`, `mongodb://`, `redis://`) → `<CONN_STR>`
  - Bearer/JWT tokens, AWS keys (`AKIA...`), GitHub tokens (`ghp_...`, `github_pat_...`), PEM blocks, and `key=value` secret assignments → `<REDACTED>`
  - UUIDs → stable per-session aliases (`<UUID_1>`, `<UUID_2>`) so cross-references remain inspectable.

## 7. Test Strategy (Anonymized Fixtures)
- Build small, synthetic or thoroughly anonymized fixtures in `fixtures/anonymized/` modeled after observed drift:
  - `jul-style`: includes `EPHEMERAL_MESSAGE`, `GENERIC`, no `CHECKPOINT`/`ERROR_MESSAGE`/`exit_code`, truncated `transcript.jsonl` with stringified `tool_calls[].args`.
  - `aug26-style`: includes `CHECKPOINT`, `ERROR_MESSAGE` (`error` + `error_code`), `GREP_SEARCH`, non-monotonic `step_index`.
  - `aug27-style`: includes `RUN_COMMAND` with `exit_code: 0` and `RUNNING` background task + matching `messages/*.json` and `tasks/task-*.log` + `*.metadata.json`.
  - `dec-style`: includes `model`, token fields, parallel multi-call turns, `GENERIC` results with `exit_code`.
  - `malformed-and-unknown`: bad JSON line, unknown `type: "FUTURE_EVENT"`, missing optional fields.
- Unit tests: parser tolerance, `step_index` sorting, arg normalization, positional pairing, redaction regexes (zero raw secret leakage), and analytics calculations.

## 8. Existing Open-Source Ecosystem
From web search summaries (source code not audited line-by-line):

| Project | License | What it does | Gap `agent-trace` fills |
| :--- | :--- | :--- | :--- |
| `skillsynchq/txcript` | Apache 2.0 | Rust CLI/lib/WASM ("Pandoc for AI chats"): translates/continues sessions across harnesses (Claude Code, Codex, Cursor, OpenCode). | Focused on translation/portability, not visual timeline analytics & local Antigravity IDE inspection. |
| `glaforge/antigravity-brain-visualizer` | Apache 2.0 | Web visualizer for Antigravity JSONL transcripts (reasoning, tasks, subagents, snapshots). | Worth tracking closely; `agent-trace` aims for harness-agnostic schema + format-drift tolerance + redaction + analytics. |
| `elviscjn-cjn/antigravity-context-viewer` | MIT | Context meter, speed/heatmap tracking, cost estimation for Antigravity sessions. | Focused on context/cost metrics rather than full trace inspection & cross-harness design. |
| `kenn-io/agentsview` | Unverified | Multi-agent session browser/viewer indexing local transcripts. | Verify license & Antigravity IDE drift handling before comparing deeply. |
| `mjacobs/agy-reader` | Unverified | CLI reader/exporter for Antigravity DBs and JSONL/protobuf logs to Markdown/JSON. | CLI export focus rather than interactive viewer + analytics. |
