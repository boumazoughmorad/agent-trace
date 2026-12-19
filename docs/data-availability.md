# Data Availability & Analytics Feasibility

Based strictly on the verified JSONL format documented in [format-notes.md](format-notes.md).
Any derived metric that relies on inference rather than a direct field is marked **[ESTIMATE]**.

## 1. Possible Analytics (JSONL v1)

| Analytic | Feasibility | Source / Method | Caveats |
| :--- | :---: | :--- | :--- |
| Chronological timeline | **YES** | Sort by `step_index`, group by `created_at` | Must sort by `step_index` (not line order — `session-b:21–22`, `session-c:180–181`). |
| Total session wall time | **YES** | `max(created_at) - min(created_at)` | 1s precision; includes idle gaps between user turns (e.g., `session-c` spans 6h 48m wall time). |
| Active time (excluding idle gaps) | **[ESTIMATE]** | Sum step deltas where `delta <= threshold` (e.g., 5 min) | Heuristic; cannot distinguish long LLM wait vs. user away-from-keyboard. |
| Step / turn latency | **[ESTIMATE]** | `step[i+1].created_at - step[i].created_at` | 1s resolution; includes tool execution + LLM round-trip + queueing. |
| Tool call frequency & breakdown | **YES** | Count `PLANNER_RESPONSE.tool_calls[].name` | Reliable in `transcript_full.jsonl`. |
| Paired tool call ↔ result inspection | **YES** (mostly) | Positional matching after `step_index` sort | No call IDs; fragile if parallel multi-call turns appear in other sessions. |
| Files read / written / modified | **YES** | Extract `AbsolutePath` (`view_file`), `TargetFile` (`write_to_file`, `replace_file_content`, `multi_replace_file_content`) | Use `transcript_full.jsonl` to avoid stringified/truncated args. |
| Loop / retry detection | **[ESTIMATE]** | Repeated identical `(tool_name, target_path)` or repeated `ERROR_MESSAGE` runs (e.g., `session-b:148–156`) | Heuristic; repeated `view_file` on a large file may be paginated reads, not loops. |
| Error count & retry bursts | **PARTIAL** | Count `ERROR_MESSAGE` records (`error_code`) + `RUN_COMMAND` with `exit_code != 0` | `exit_code` only appears in `session-c` (`DONE` commands), not `session-a`/`b` or `RUNNING` commands. |
| Background task duration | **PARTIAL** | Pair `RUN_COMMAND` (`step_index`) with `messages/*.json` `sourceMetadata.tool.stepIndex` timestamp | Requires reading `.system_generated/messages/` in addition to JSONL; gives sub-second end time. |
| Checkpoint / compaction events | **YES** (`session-b`/`c`) | Count and inspect `CHECKPOINT` steps | Absent in older `session-a` format. |
| Full-text search across session | **YES** | Index `content`, `thinking`, `tool_calls[].args` | Redact secrets/PII before exporting or sharing indexes. |
| Workspace root inference | **[ESTIMATE]** | Common path prefix across `Cwd`, `DirectoryPath`, `SearchPath`, `TargetFile` | Not an explicit field in JSONL. |

## 2. NOT Possible (JSONL v1)

| Analytic | Reason | Availability by Format Style |
| :--- | :--- | :--- |
| Token counts (`input_tokens`, `output_tokens`, `cache_read_tokens`) | Absent from older JSONL | **ABSENT** in `jul-style`, `aug26-style`, `aug27-style`. **PRESENT** (raw) in `dec-style` (`agy 1.6.x`). |
| Model name | Absent from older JSONL | **ABSENT** in `jul-style`, `aug26-style`, `aug27-style`. **PRESENT** in `dec-style` (`agy 1.6.x`). |
| Exact dollar cost / credit usage | No prices in transcript | Never in JSONL; optional **`[ESTIMATE]`** in `dec-style` only with user-supplied `--pricing`. |
| Exact per-step execution duration | Only 1s `created_at` start timestamp | Maybe — `steps.metadata` / `gen_metadata` / `executor_metadata` BLOBs. |
| Guaranteed tool call ↔ result ID join | No call IDs in JSONL | Maybe — `steps.step_payload` BLOB. |
| Exit code for backgrounded commands | `exit_code` omitted when `status == "RUNNING"` | Maybe — `executor_metadata` / `task_details` BLOB or parsing task log footer. |
| Exact diff line counts on `write_to_file` | Overwrites don't record prior file state in JSONL | Not without git/repo snapshot. |
| Subagent / parent-child session graphs | Absent from `session-a/b/c` JSONL | Maybe — SQLite has `has_subtrajectory` & `parent_references` tables. |
| The 3 steps omitted from `session-c` JSONL | `steps` table has 297 rows vs 294 JSONL lines | Yes — SQLite `steps` table contains all 297 indices. |
