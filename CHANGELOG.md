# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-19

### Added
- Harness-agnostic Pydantic v2 internal schema (`Session`, `Step`, `ThinkingBlock`, `TokenUsage`, `ToolCall`, `ToolResult`, `FileChange`, `ErrorInfo`, `BackgroundTask`, `ArtifactRef`, `ParseWarning`).
- Tolerant, read-only Google Antigravity JSONL parser handling `jul-style`, `aug26-style`, `aug27-style`, and `dec-style` (`agy 1.6.x`) format drift, UTF-8 BOM, short-transcript fallback, out-of-order flushes, duplicate `step_index`, unknown event types, and auxiliary outputs (`messages/*.json`, `tasks/task-*.log`, `steps/<n>/output.txt`, `*.metadata.json`).
- Metadata-only session discovery across `~/.gemini/{antigravity,antigravity-ide,antigravity-cli}`.
- Analytics layer: timeline (`wall_time` + `[ESTIMATE]` `active_time`), tool statistics (parallel turns, failures, slowest steps), file touches, 3 `[ESTIMATE]` loop/error-burst detectors, and `dec-style` token/context analytics (`context_size = input_tokens + cache_read_tokens` `[ESTIMATE]`, `compaction_confirmed` vs `unexplained_drop`, optional user-supplied `--pricing`).
- CLI (`agent-trace`): `--version`, `sessions`, `summary`, `analyze` (versioned JSON `schemaVersion: 1`), and `serve` (plus `--demo` mode with a bundled synthetic session).
- Local, read-only FastAPI server (`127.0.0.1` default, `Host` header check, no CORS, opaque session IDs, home-path redaction by default, `--allow-unredacted` gate, LRU cache).
- Zero-build static web UI (vendored Preact 10.25.4, htm 3.1.1, uPlot 1.6.31 with official licenses and SHA-256 checksums): Sessions list, virtualized Timeline + step inspector, Analytics charts, Files & Warnings tabs, light/dark `prefers-color-scheme`, empty state, local-only badge, `/` search shortcut.
- GitHub Actions CI (`ci.yml`) and PyPI Trusted Publishing release workflow (`release.yml`).
- Packaging hygiene: complete `pyproject.toml` metadata, `py.typed`, sdist excludes, `CONTRIBUTING.md`, `SECURITY.md`, `docs/releasing.md`, `docs/security.md`, `docs/analytics.md`.

### Known Limitations
- v1 reads JSONL and brain auxiliary files only (no SQLite/protobuf decoding yet).
- Tool call ↔ result pairing is positional (Antigravity JSONL has no `tool_call_id`).
- Interleaved duplicate `step_index` ranges can trigger `UNPAIRED_TOOL_CALL` warnings.
- Whether `input_tokens` includes `cache_read_tokens` in `dec-style` transcripts is unverified.
- No hard-coded model pricing; cost estimates require a user-supplied TOML file.
