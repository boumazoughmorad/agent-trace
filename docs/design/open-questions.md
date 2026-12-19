# Open Questions

Items that remain unverified. Do **not** assume answers without reading the relevant artifacts or decoding protobuf in v2.

## 1. Transcript Format & Drift
1. **Newer format drift beyond `dec-style`**: Have additional event types, tool call IDs, or step-duration fields been added after `dec-style`?
2. **Parallel multi-call result ordering**: Positional pairing matches `GENERIC` results in order inside a segment, but it is **unverified** whether slow/async tool completions can flush out of call order within a single multi-call turn.
3. **`KNOWLEDGE_ARTIFACTS` content**: Observed empty. Unverified whether it can carry a `content` field or extra keys.
4. **`ERROR_MESSAGE` error codes**: Full enum mapping of `error_code` is **unverified**.
5. **Non-zero `exit_code` on legacy `RUN_COMMAND`**: `dec-style` uses `exit_code != 0` on `GENERIC` command results; whether older styles emit `exit_code != 0` or `status: "FAILED"` is **unverified**.
6. **Exact truncation rule for `tool_calls[].args`**: Whether long arg values always truncate head-only or sometimes head+tail is **unverified**.
7. **Steps omitted from JSONL**: Some SQLite `steps` tables contain more rows than the companion JSONL file. Which step types are omitted is **unverified**.
8. **Subagent JSONL representation**: How subagent invocations are linked in JSONL (vs. SQLite `parent_references` / `has_subtrajectory`) is **unverified**.
9. **Step-index restarts (`dec-style`)**: Observed when a lower `step_index` appears later with a newer `created_at`. What a restart represents internally (rewind, retry, edit, or crash recovery) is **unverified**.
10. **`input_tokens` vs `cache_read_tokens` overlap (`dec-style`)**: Whether `PLANNER_RESPONSE.input_tokens` already includes `cache_read_tokens` or they are disjoint is **unverified** (data strongly suggests disjoint).

## 2. Auxiliary Files & Data Roots
11. **Canonical root across IDE and CLI variants**: Which root is canonical after IDE migration and whether sessions are duplicated across roots is **unverified**.
12. **Missing `transcript*.jsonl` in some brain folders**: Why certain session folders omit `transcript.jsonl` or `transcript_full.jsonl` is **unverified**.
13. **`*.metadata.json` full schema**: Whether additional fields exist beyond `summary`, `updatedAt`, `userFacing`, and `requestFeedback` is **unverified**.
14. **`conversation_summaries.db`**: Present in active roots, not inspected or used in v1.

## 3. SQLite / Protobuf (v2)
15. **Contents of `gen_metadata.data`, `executor_metadata.data`, and `steps` BLOB columns**: Protobuf schemas and version stability are **unverified**.
16. **Legacy `.pb` files**: Whether they share the same protobuf format as SQLite BLOBs is **unverified**.

## 4. Ecosystem
17. **Licenses & feature overlap**: Verify exact licenses and current Antigravity format support of other open-source viewers before claiming detailed comparisons.
