# Open Questions

Items that could not be verified from the inspected files alone. Do **not** assume answers without reading the relevant artifacts or decoding protobuf in v2.

## 1. Transcript Format & Drift
1. **Format drift beyond `2026-08-27`**: The active root `~/.gemini/antigravity` has 60 sessions from `2026-12` (running `agy 1.6.1`). We intentionally did **not** read those sessions for privacy. Have new event types, tool call IDs, token counts, or model fields been added between August and December 2026?
2. **Parallel multi-call turns**: In `session-a/b/c`, every `PLANNER_RESPONSE` with `tool_calls` had exactly 1 call (`multi_call_turns = 0`). How are result steps ordered when a single `PLANNER_RESPONSE` issues 2+ parallel tool calls?
3. **`KNOWLEDGE_ARTIFACTS` content**: Empty in all 4 observed records. Can it ever carry a `content` field or additional keys?
4. **`ERROR_MESSAGE` error codes**: Only `error_code: 2` was observed (all 4 occurrences in `session-b:148–156`). What is the full enum mapping?
5. **Non-zero `exit_code` on `RUN_COMMAND`**: Only `exit_code: 0` was observed (`session-c:44`, `:279`). Are failed commands recorded with `exit_code != 0`, or with `ERROR_MESSAGE` / `status: "FAILED"`?
6. **Exact truncation rule for `tool_calls[].args`**: Observed head-only (`2048` chars + `\n<truncated N bytes>`) on `CodeContent` at `session-a:37`. Does it always use head-only, or sometimes head+tail like `content`/`thinking`?
7. **Three missing `step_index` entries in `session-c`**: SQLite `steps` has 297 rows `[0, 296]`, while JSONL has 294 lines (missing 3 indices). What `step_type` are those omitted steps (e.g., internal planner/checkpoint/UI-only steps)?
8. **Subagent JSONL representation**: No subagent invocations occurred in `session-a/b/c`. How are subagent sessions linked in JSONL (if at all) vs. `parent_references` / `has_subtrajectory` in SQLite?

## 2. Auxiliary Files & Data Roots
9. **Migration between `antigravity-ide` and `antigravity`**: `~/.gemini/antigravity-ide/.ide_migration` exists (dated `2026-10-29`). Which root is canonical going forward for IDE vs CLI users, and are older `antigravity-ide` sessions duplicated in `antigravity`?
10. **`.system_generated/logs/` in older sessions**: 14 of 123 `antigravity-ide` brain folders have no `transcript.jsonl`, and 3 have `transcript.jsonl` without `transcript_full.jsonl`. Why are they absent (aborted session, older version before JSONL logging, or empty session)?
11. **`*.metadata.json` full schema**: Only `implementation_plan.md.metadata.json` and `walkthrough.md.metadata.json` existed in `session-c`. Are there additional fields on `task.md.metadata.json` or other artifact types?
12. **`antigravity/conversation_summaries.db`**: Exists in the active `antigravity/` root (18.7 MB) but was not inspected. Could it serve as a fast session index?

## 3. SQLite / Protobuf (v2)
13. **Contents of `gen_metadata.data` BLOB**: Exactly 144 rows matching 144 `PLANNER_RESPONSE` steps in `session-c`. Does it contain model name, token usage, latency, or finish reason?
14. **Contents of `executor_metadata.data` BLOB**: Exactly 8 rows matching 8 `RUN_COMMAND` steps in `session-c`. Does it contain exit codes for `RUNNING` background commands or exact command durations?
15. **Contents of `steps` BLOB columns** (`metadata`, `error_details`, `permissions`, `task_details`, `render_info`, `step_payload`): What is the protobuf schema, and is it stable across versions?
16. **Legacy `.pb` files**: 14 `.pb` files exist in `conversations/` from April–May 2026. Are they the same protobuf format as the SQLite blobs?

## 4. Ecosystem
17. **Licenses & feature overlap**: Verify exact licenses and current Antigravity format support of `kenn-io/agentsview` and `mjacobs/agy-reader` before deciding whether to reuse ideas or differentiate further.
