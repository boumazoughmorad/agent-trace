# Data Availability & Analytics Feasibility

Based on the format styles documented in [format-notes.md](format-notes.md).
Any derived metric that relies on inference rather than a direct field is marked **`[ESTIMATE]`**.

## 1. Possible Analytics (JSONL v1)

| Analytic | Feasibility | Source / Method | Caveats |
| :--- | :---: | :--- | :--- |
| Chronological timeline | **YES** | Sort by `step_index` inside each segment, group by `created_at` | Must handle out-of-order flushes and `step_index` restarts. |
| Total session wall time | **YES** | `max(created_at) - min(created_at)` | 1s precision; includes idle gaps between user turns. |
| Active time (excluding idle gaps) | **[ESTIMATE]** | Sum step deltas where `delta <= threshold` (default `300s`) | Heuristic; cannot distinguish long LLM wait vs. user away-from-keyboard. |
| Step / turn latency | **[ESTIMATE]** | `step[i+1].created_at - step[i].created_at` | 1s resolution; includes tool execution + LLM round-trip + queueing. |
| Tool call frequency & breakdown | **YES** | Count `PLANNER_RESPONSE.tool_calls[].name` | Reliable in `transcript_full.jsonl`. |
| Paired tool call ↔ result inspection | **YES** (mostly) | Positional matching within each segment | No call IDs; fragile if async completions flush out of order. |
| Files read / written / modified | **YES** | Extract `AbsolutePath` / `Path` (`view_file`, `read_file`), `TargetFile` / `Path` (`write_to_file`, `write_file`, `replace_file_content`, `multi_replace_file_content`, `edit_file`) | Use `transcript_full.jsonl` to avoid stringified/truncated args. |
| Loop / retry detection | **[ESTIMATE]** | Repeated identical `(tool_name, sorted_args)`, repeated file edits, or error bursts within a segment | Heuristic; full args compared so paginated reads are excluded. |
| Error count & retry bursts | **PARTIAL** | Count `ERROR_MESSAGE` records (`error_code`) + `exit_code != 0` | `exit_code` absent on `jul-style`, `aug26-style`, and `RUNNING` commands. |
| Background task duration | **PARTIAL** | Pair `RUN_COMMAND` (`step_index`) with `messages/*.json` `sourceMetadata.tool.stepIndex` timestamp | Requires `.system_generated/messages/`; gives sub-second end time. |
| Checkpoint / compaction events | **YES** (`aug26`+) | Count and inspect `CHECKPOINT` steps | Absent in `jul-style` transcripts. |
| Full-text search across session | **YES** | Index `content`, `thinking`, `tool_calls[].args` | Redact secrets/PII before exporting or sharing indexes. |
| Workspace root inference | **[ESTIMATE]** | Common path prefix across tool path arguments | Not implemented in v1. |

## 2. Format-Dependent / Not Available (JSONL v1)

| Analytic | Reason | Availability by Format Style |
| :--- | :--- | :--- |
| Token counts (`input_tokens`, `output_tokens`, `cache_read_tokens`) | Absent from older JSONL | **ABSENT** in `jul-style`, `aug26-style`, `aug27-style`. **PRESENT** (raw) in `dec-style`. |
| Model name | Absent from older JSONL | **ABSENT** in `jul-style`, `aug26-style`, `aug27-style`. **PRESENT** in `dec-style`. |
| Exact dollar cost / credit usage | No prices in transcript | Never in JSONL; optional **`[ESTIMATE]`** in `dec-style` only with user-supplied `--pricing`. |
| Exact per-step execution duration | Only 1s `created_at` start timestamp | Maybe in SQLite blobs (v2, unverified). |
| Guaranteed tool call ↔ result ID join | No call IDs in JSONL | Maybe in SQLite `steps.step_payload` blob (v2, unverified). |
| Exit code for backgrounded commands | `exit_code` omitted when `status == "RUNNING"` | Maybe in SQLite `executor_metadata` / `task_details` blob (v2, unverified). |
| Exact diff line counts on file overwrites | Overwrites don't record prior file state in JSONL | Not without git/repo snapshot. |
| Subagent / parent-child session graphs | Not observed in v1 JSONL samples | SQLite has `has_subtrajectory` & `parent_references` tables (v2, unverified). |
