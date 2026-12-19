# agent-trace

Local-first, read-only viewer and analyzer for AI coding-agent session transcripts.
First target harness: **Google Antigravity** (v1: JSONL transcripts and brain auxiliary files).

> **Status:** Early foundation (schema, tolerant Antigravity JSONL parser, discovery, and CLI). No web UI or server yet.

## Privacy & Read-Only Promise

- **100% local & offline:** No cloud uploads, no external API calls, no telemetry.
- **Strictly read-only:** Never modifies `~/.gemini` or any harness transcript directory.
- **Honest metadata:** Only reports facts present in the source files. Anything inferred is explicitly labeled `[ESTIMATE]`.
- **Home path redaction:** CLI output replaces user home paths with `<HOME>` by default.

## Install (from source)

Requires Python `>= 3.11` and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/boumazough/agent-trace.git
cd agent-trace
uv sync
```

## Usage

List discovered Antigravity sessions (metadata only — never reads transcript content):

```bash
uv run agent-trace sessions
uv run agent-trace sessions --root /path/to/antigravity-ide --limit 20
```

Print an aggregate summary for a session UUID (or prefix) or folder path (never prints raw message content; home paths are replaced with `<HOME>` by default):

```bash
uv run agent-trace summary <session-id-or-path>
uv run agent-trace summary <session-id-or-path> --json
uv run agent-trace summary <session-id-or-path> --no-redact-home
```

Run full analytics (`timeline`, `tools`, `files`, `loops [ESTIMATE]`, and `tokens` on `dec-style` transcripts; see [docs/analytics.md](docs/analytics.md)):

```bash
uv run agent-trace analyze <session-id-or-path>
uv run agent-trace analyze <session-id-or-path> --json --idle-threshold 300
uv run agent-trace analyze <session-id-or-path> --pricing pricing.example.toml
```

## Development Checks

```bash
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest -m "not local_samples"
```

## Non-Goals

- Does **not** modify, rewrite, or convert source transcripts.
- Does **not** decode SQLite/protobuf blobs in v1 (no fabricated token/cost/model counts).
- Does **not** collect telemetry or phone home.

## License

MIT — see [LICENSE](LICENSE).
