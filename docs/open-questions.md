# Open Questions

Items that could not be verified from the inspected files alone. Do **not** assume answers without reading the relevant artifacts or decoding protobuf in v2.

## 1. Transcript Format & Drift
1. ~~**Format drift beyond `2026-08-27`**~~ (**Answered by `session-d-brain`**, `agy 1.6.x`, Dec 2026): `PLANNER_RESPONSE` now includes `model`, `input_tokens`, `output_tokens`, and `cache_read_tokens`; all tool results collapse to `GENERIC` (with `exit_code` on `run_command`); new tool names `read_file`/`write_file`/`edit_file` use `Path`; brain layout adds `logs/chunks/` and `steps/<seq>/output.txt`. Still open: whether `tool_call_id` or `duration` exist in newer versions.
2. ~~**Parallel multi-call turns**~~ (**Partially answered by `session-d-brain`**): 15/20 assistant turns issued 2–6 parallel tool calls, and positional pairing matched all 46/46 `GENERIC` results cleanly in order. Still open: whether async/slow tool completions can ever reorder `GENERIC` results within a multi-call turn.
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
18. **`input_tokens` vs `cache_read_tokens` overlap (`dec-style`)**: Does `PLANNER_RESPONSE.input_tokens` already include `cache_read_tokens`, or are they disjoint? Currently **unverified** (strongly suggested disjoint by `session-d-brain`, where `cache_read_tokens` is ~9× `input_tokens`). `agent-trace` reports raw values untouched, computes `context_size = input_tokens + cache_read_tokens` as an explicit `[ESTIMATE]`, and excludes `cache_read_tokens` from `estimated_tokens_per_tool_call`.
19. **Step-index restarts (`dec-style`)**: Observed in `session-e-brain` (range `297–301` restarted at line `303` with newer timestamps `16:13:39Z > 16:12:54Z`). **What a restart represents internally (rewind/retry/edit/crash recovery) is unverified** — do not guess. `agent-trace` splits restarts into ordered `Step.segment` runs and emits `STEP_INDEX_RESTART`.
