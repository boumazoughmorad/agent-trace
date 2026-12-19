# Antigravity Transcript Format Notes

> Design-time summary of the observed Google Antigravity JSONL and brain auxiliary layout.
> Specific private session names, paths, UUIDs, and machine-specific inventory counts are intentionally omitted.

## 1. Data Roots

Antigravity stores session artifacts under `~/.gemini/` in one or more variant directories:

- `~/.gemini/antigravity`
- `~/.gemini/antigravity-ide`
- `~/.gemini/antigravity-cli`

Each root may contain:
- `brain/<session-uuid>/.system_generated/logs/transcript.jsonl` and `transcript_full.jsonl`
- `brain/<session-uuid>/.system_generated/messages/*.json` (and `read.json`)
- `brain/<session-uuid>/.system_generated/tasks/task-<step_index>.log`
- `brain/<session-uuid>/.system_generated/steps/<step_index>/output.txt` (`dec-style`)
- `brain/<session-uuid>/.system_generated/logs/chunks/{transcript,transcript_full}/*.jsonl` (`dec-style`)
- `brain/<session-uuid>/*.metadata.json` alongside artifact markdown files
- `conversations/<session-uuid>.db` (SQLite with protobuf blobs — out of scope for v1)

## 2. Ordering Rules

1. **Out-of-order flushes**: Records are appended as they complete, not strictly ordered by `step_index`. Always sort by `step_index` before pairing tool calls with results.
2. **Step-index restarts**: In `dec-style` transcripts, a lower `step_index` can appear later in the file with a **newer** `created_at`. The parser models restarts as ordered **segments** (`Step.segment`, default `0`), sorts by `step_index` strictly **inside** each segment, and pairs tool calls strictly inside each segment.

## 3. Common Envelope & Format Drift

Every JSONL line is a JSON object with these base fields:

| Field | Type | Optional? | Example (synthetic) |
| :--- | :--- | :--- | :--- |
| `step_index` | `int` | Required | `0`, `1`, `12` |
| `type` | `str` | Required | `"PLANNER_RESPONSE"`, `"VIEW_FILE"` |
| `source` | `str` | Required | `"USER_EXPLICIT"` \| `"SYSTEM"` \| `"MODEL"` |
| `status` | `str` | Required | `"DONE"` \| `"RUNNING"` \| `"FAILED"` |
| `created_at` | `str` (ISO-8601 UTC, 1s precision) | Optional in parser | `"2026-08-27T08:00:00Z"` |
| `truncated_fields` | `list[str]` | Optional (`transcript.jsonl` only) | `["content"]`, `["thinking"]`, `["tool_calls"]` |

Observed drift across format styles:
- **`jul-style`**: includes `EPHEMERAL_MESSAGE`, `KNOWLEDGE_ARTIFACTS`, `CONVERSATION_HISTORY`, `GENERIC` (`schedule`/`manage_task`); no `CHECKPOINT`, `ERROR_MESSAGE`, `GREP_SEARCH`, `exit_code`, or token fields.
- **`aug26-style`**: adds `CHECKPOINT`, `ERROR_MESSAGE` (`error` + `error_code`), and `GREP_SEARCH`.
- **`aug27-style`**: adds top-level `exit_code` (`int`) on completed `RUN_COMMAND` records (absent when `status == "RUNNING"`).
- **`dec-style`**: adds top-level `model` (`str`), `input_tokens` (`int`), `output_tokens` (`int`), `cache_read_tokens` (`int`) on `PLANNER_RESPONSE`; collapses all tool results to `GENERIC` (with `exit_code` on `run_command`); introduces parallel multi-call turns and new tool names (`read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `update_steps`).

## 4. `transcript.jsonl` vs `transcript_full.jsonl`

1. **`content` and `thinking` truncation**: Long strings in `transcript.jsonl` contain a marker matching `<truncated N bytes>` and list the affected key in `truncated_fields`.
2. **`tool_calls[].args` double-serialization**: In `transcript.jsonl`, values inside `tool_calls[].args` are serialized as JSON strings (e.g., `"true"`, `"{\"userFacing\":true}"`, double-quoted strings), whereas `transcript_full.jsonl` stores native JSON types.
3. **Preference**: Always prefer `transcript_full.jsonl`; fall back to `transcript.jsonl` with safe `json.loads()` normalization for stringified arg values.

## 5. Auxiliary Files

- **`.system_generated/messages/*.json`** (excluding `read.json`): links background task completions back to the originating `RUN_COMMAND` via `sourceMetadata.tool.stepIndex` (fallback regex `/task-(\d+)$` on `sender`), adding sub-second `timestamp` and `renderDetails.messageTitle`.
- **`.system_generated/tasks/task-<step_index>.log`**: untruncated output for backgrounded commands.
- **`.system_generated/steps/<step_index>/output.txt`**: untruncated output for `dec-style` steps.
- **`*.metadata.json`**: sibling metadata for artifact files (`summary`, `updatedAt`, `userFacing`, optional `requestFeedback`).

## 6. SQLite Conversation DB (v2 scope — not parsed in v1)

Conversation `.db` files contain tables `trajectory_meta`, `steps`, `gen_metadata`, `executor_metadata`, `trajectory_metadata_blob`, `parent_references`, and `battle_mode_infos`, storing protobuf BLOB columns. Decoding those blobs is out of scope for v1.

## 7. Sensitive Data Patterns

Transcripts may contain user home paths (Windows and POSIX), emails, database connection strings, UUIDs, and API tokens/keys. v1 redacts user home path prefixes to `<HOME>` by default in CLI and API output.
