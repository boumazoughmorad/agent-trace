# agent-trace

Local-first, read-only viewer and analyzer for AI coding-agent session transcripts.
First target harness: **Google Antigravity** (v1: JSONL transcripts and brain auxiliary files).

> **Status:** Early foundation (schema, tolerant Antigravity JSONL parser, discovery, and CLI). No web UI or server yet.

## Privacy & Read-Only Promise

- **100% local & offline:** No cloud uploads, no external API calls, no telemetry.
- **Strictly read-only:** Never modifies `~/.gemini` or any harness transcript directory.
- **Honest metadata:** Only reports facts present in the source files. Anything inferred is explicitly labeled `[ESTIMATE]`.
- **Home path redaction:** CLI output replaces user home paths with `<HOME>` by default.

## Non-Goals

- Does **not** modify, rewrite, or convert source transcripts.
- Does **not** decode SQLite/protobuf blobs in v1 (no fabricated token/cost/model counts).
- Does **not** collect telemetry or phone home.

## License

MIT — see [LICENSE](LICENSE).
