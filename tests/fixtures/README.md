# Synthetic Antigravity Fixtures

All fixtures in this directory are **hand-written and completely synthetic** (using fake paths such as `C:\Users\demo\project`). They contain zero data from real sessions.

| Fixture | Purpose | Doc Section Mirrored |
| :--- | :--- | :--- |
| `jul-style/` | Legacy July 2026 shape: `EPHEMERAL_MESSAGE`, `KNOWLEDGE_ARTIFACTS` (empty), `GENERIC` (`schedule`), `step_index` gap (`5 -> 7`), no `CHECKPOINT`/`ERROR_MESSAGE`/`exit_code`. | `docs/format-notes.md` §3, §4 |
| `aug26-style/` | August 26 shape: `CHECKPOINT`, `GREP_SEARCH`, `ERROR_MESSAGE` with `error` and `error_code`. | `docs/format-notes.md` §3, §4 |
| `aug27-style/` | Full brain folder layout: `RUN_COMMAND` with `exit_code: 0` and `status: "RUNNING"`, `replace_file_content`, `.system_generated/messages/*.json`, `.system_generated/tasks/task-5.log`, `*.metadata.json`. | `docs/format-notes.md` §4, §7 |
| `out-of-order/` | `step_index` written out of order (`0, 2, 1, 3`) to verify canonical sorting and `OUT_OF_ORDER_STEP` warning before tool call pairing. | `docs/format-notes.md` §2, §6 |
| `short-transcript-only/` | Only `transcript.jsonl` (no `transcript_full.jsonl`): double-serialized stringified `tool_calls[].args` and `<truncated N bytes>` markers. | `docs/format-notes.md` §5 |
| `malformed-and-unknown/` | Corrupt JSON line, unknown `type: "FUTURE_EVENT"` with extra fields, missing optional fields (`created_at`, `content`, `thinking`, `tool_calls`), and unknown tool name (`unpaired`). | `docs/architecture-proposal.md` §5 |
| `dec-style/` | December 2026 (`agy 1.6.x`) shape: `PLANNER_RESPONSE` with `model`, `input_tokens`, `output_tokens`, `cache_read_tokens`; parallel multi-call turns; all tool results collapsed to `GENERIC` (with `exit_code` on `run_command`); new tool names `read_file`, `write_file`, `edit_file` using `Path`. | `docs/format-notes.md` §3 (Dec 2026 drift) |
