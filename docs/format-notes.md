# Antigravity Transcript Format Notes

> Discovery snapshot from real local files inspected read-only. No raw private data (paths with usernames, emails, code, tokens, connection strings, or full UUIDs) is included.
> All citations refer to `./local-samples/session-{a,b,c}/transcript{,_full}.jsonl:<line>` (1-indexed line numbers).

## 1. Environment & Data Roots

- **OS**: `Microsoft Windows NT 10.0.26300.0`
- **Antigravity CLI binary**: `~/.gemini/bin/agy.exe` version **`1.6.1`** (confirmed via `agy.exe --version` and `~/.gemini/bin/agy.version.json`).

| Data Root | Exists? | Status / Dates | Contents Summary |
| :--- | :---: | :--- | :--- |
| `~/.gemini/antigravity-cli` | **No** | Absent | Not present on this machine. |
| `~/.gemini/antigravity` | **Yes** | Active (`2026-04` to `2026-12-19`) | 90 UUID folders under `brain/` (78 with `transcript.jsonl` & `transcript_full.jsonl`), `conversations/` (187 `.db`, 14 `.pb`, 3 `.db-wal`, 3 `.db-shm`), `conversation_summaries.db` (18.7 MB), `agyhub_summaries_proto.pb`, `antigravity_state.pbtxt`, `media_cas/`, `annotations/`, `chapter_titles/`, `scratch/`, `skills/`. |
| `~/.gemini/antigravity-ide` | **Yes** | IDE variant (`2026-04` to `2026-10-29`, has `.ide_migration` dated `2026-10-29`) | 123 UUID folders under `brain/` (109 with `transcript.jsonl`, 106 with `transcript_full.jsonl`), `conversations/` (109 `.db` ≈ 739.9 MB, 14 `.pb` ≈ 12.0 MB, 123 `.done` 0-byte markers, 2 `.db-wal`, 2 `.db-shm`), `browser_recordings/`, `html_artifacts/`, `knowledge/`, `scratch/`. |
| `~/.gemini/antigravity-backup` | **Yes** | Snapshot (`2026-06-03`) | 12 legacy `.pb` files (`2026-04-23` to `2026-05-19`), ~9.5 MB. |

### Brain Folder Distribution (metadata only — contents not read)

| Metric | `antigravity` | `antigravity-ide` |
| :--- | ---: | ---: |
| UUID session folders | 90 | 123 |
| Non-UUID folders | 1 (`tempmediaStorage`) | 0 |
| With `transcript.jsonl` | 78 | 109 |
| With `transcript_full.jsonl` | 78 | 106 |
| By month (`LastWriteTime`) | 2026-04: 8, 2026-05: 4, 2026-10: 3, 2026-11: 15, 2026-12: 60 | 2026-06: 16, 2026-07: 23, 2026-08: 45, 2026-09: 26, 2026-10: 13 |
| Size `< 10 KB` | 3 | 5 |
| Size `10–100 KB` | 5 | 17 |
| Size `100–500 KB` | 48 | 42 |
| Size `500 KB–1 MB` | 14 | 20 |
| Size `>= 1 MB` | 8 | 25 |
| Min / Max / Total | 1.5 KB / 32.8 MB / 75.3 MB | 4.8 KB / 6.3 MB / 91.3 MB |

---

## 2. Sample Sessions Analyzed

| Sample | Date (UTC range) | `transcript.jsonl` | `transcript_full.jsonl` | Records | `step_index` range | Gaps / Out-of-order |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| `session-a` | `2026-07-11T21:29:10Z` → `21:33:19Z` | 138,160 B | 146,724 B | 76 | `[0, 76]` | 1 gap `(5, 7)`, monotonic |
| `session-b` | `2026-08-26T14:46:45Z` → `15:04:10Z` | 243,129 B | 421,517 B | 157 | `[0, 158]` | 5 transitions, **non-monotonic** `(21, 20)` at line 21–22 |
| `session-c` | `2026-08-27T08:07:49Z` → `14:56:22Z` | 516,853 B | 810,657 B | 294 | `[0, 296]` | 6 transitions, **non-monotonic** `(182, 180)` at line 180–181 |

**Key ordering rule**: Records are appended as they flush, **not** strictly ordered by `step_index`. Example:
- `session-b/transcript_full.jsonl:21` has `step_index=21` (`14:47:41Z`, `VIEW_FILE`), while line `:22` has `step_index=20` (`14:47:32Z`, `PLANNER_RESPONSE`).
- `session-c/transcript_full.jsonl:180` has `step_index=182` (`14:32:10Z`, `VIEW_FILE`), while line `:181` has `step_index=180` (`14:31:47Z`, `CHECKPOINT`).
Always sort by `step_index` (not line order) when reconstructing chronological step sequence.
Duplicate `step_index` values have also been observed in `dec-style` (`session-e-brain`, where a `step_index` range restarted mid-session with newer timestamps). The parser models restarts as ordered **segments** (`Step.segment`, default `0`), sorts by `step_index` strictly **inside** each segment, and pairs tool calls strictly inside each segment. It emits `STEP_INDEX_RESTART` per restart and reserves `DUPLICATE_STEP_INDEX` for true duplicates within one segment.

---

## 3. Common Envelope & Format Drift

Every record in `transcript.jsonl` and `transcript_full.jsonl` is a single JSON object per line with these **base envelope fields**:

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| `step_index` | `int` | Required | `0`, `1`, `180` |
| `type` | `str` | Required | `"PLANNER_RESPONSE"`, `"VIEW_FILE"` |
| `source` | `str` | Required | `"USER_EXPLICIT"` \| `"SYSTEM"` \| `"MODEL"` |
| `status` | `str` | Required | `"DONE"` \| `"RUNNING"` |
| `created_at` | `str` (ISO-8601 UTC, 1s precision) | Required | `"2026-08-27T08:07:49Z"` |
| `truncated_fields` | `list[str]` | Optional (`transcript.jsonl` only) | `["content"]`, `["thinking"]`, `["tool_calls"]` |

### Event Type Matrix & Format Drift (2026-07-11 → 2026-08-27)

| `type` | `session-a` (Jul 11) | `session-b` (Aug 26) | `session-c` (Aug 27) | Observed `source` |
| :--- | ---: | ---: | ---: | :--- |
| `USER_INPUT` | 2 | 2 | 3 | `USER_EXPLICIT` |
| `PLANNER_RESPONSE` | 20 | 77 | 144 | `MODEL` |
| `VIEW_FILE` | 10 | 31 | 67 | `MODEL` |
| `CODE_ACTION` | 10 | 23 | 44 | `MODEL` |
| `LIST_DIRECTORY` | 6 | 4 | 3 | `MODEL` |
| `GREP_SEARCH` | **0** | 5 | 13 | `MODEL` |
| `RUN_COMMAND` | 1 | 2 | 8 | `MODEL` |
| `GENERIC` | 4 | 4 | **0** | `MODEL` |
| `CONVERSATION_HISTORY` | 1 | 1 | 2 | `SYSTEM` |
| `KNOWLEDGE_ARTIFACTS` | 1 | 1 | 2 | `SYSTEM` |
| `SYSTEM_MESSAGE` | 1 | 2 | 6 | `SYSTEM` |
| `EPHEMERAL_MESSAGE` | **20** | **0** | **0** | `SYSTEM` |
| `CHECKPOINT` | **0** | 1 | 2 | `SYSTEM` |
| `ERROR_MESSAGE` | **0** | 4 | **0** | `SYSTEM` |

Observed schema drift across the three dates:
- `session-a`: has `EPHEMERAL_MESSAGE` (20×), no `CHECKPOINT`, no `ERROR_MESSAGE`, no `GREP_SEARCH`, no `exit_code`.
- `session-b`: adds `CHECKPOINT` (1×), `ERROR_MESSAGE` (4× with top-level `error` and `error_code`), and `GREP_SEARCH` (5×); drops `EPHEMERAL_MESSAGE`.
- `session-c`: adds top-level `exit_code` (`int`) on completed `RUN_COMMAND` records (2/8 records; absent when `status=="RUNNING"`).
- **December 2026 (`agy 1.6.x`, observed in `session-d-brain`, 67 records)**:
  - `PLANNER_RESPONSE` (20/20) adds top-level `model` (`str`), `input_tokens` (`int`), `output_tokens` (`int`), and `cache_read_tokens` (`int`).
  - All tool results collapse into `GENERIC` (46/46), with `exit_code` (`int`) on the 24 `run_command` results.
  - Parallel multi-call turns appear (15/20 assistant turns have >1 call, up to 6 calls/turn); positional pairing matches all 46 calls 1:1.
  - New tool names: `read_file` (`Path`), `write_file` (`Path`, `Content`, `Overwrite`), `edit_file` (`Path`, `Target`, `Replacement`), `run_command` (`CommandLine`, `WaitMsBeforeAsync`, `BypassSandbox`, `toolSummary`), `search_web` (`query`), `update_steps` (`steps`).
  - New brain layout additions: `.system_generated/logs/chunks/{transcript,transcript_full}/*.jsonl` and `.system_generated/steps/<step_index>/output.txt`.

---

## 4. Event Type Schemas

### `USER_INPUT`
Cited: `session-a/transcript.jsonl:1`, `session-c/transcript.jsonl:1`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "USER_EXPLICIT"`, `status: "DONE"` |
| `content` | `str` | Required | `"<USER_REQUEST>...</USER_REQUEST>"` |
| `truncated_fields` | `list[str]` | Optional | `["content"]` (`session-c/transcript.jsonl:1`) |

### `PLANNER_RESPONSE`
Cited: `session-a/transcript.jsonl:5`, `session-a/transcript.jsonl:40`, `session-a/transcript.jsonl:37`, `session-c/transcript.jsonl:67`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "MODEL"`, `status: "DONE"` |
| `content` | `str` | Optional (present on text replies, absent on tool-only turns) | `"I have updated the plan..."` (`session-a:40`) |
| `thinking` | `str` | Optional (present on tool/reasoning turns) | `"I should inspect the directory first..."` |
| `tool_calls` | `list[dict]` | Optional | `[{"name": "list_dir", "args": {...}}]` |
| `truncated_fields` | `list[str]` | Optional | `["tool_calls"]` (`session-a:37`), `["thinking"]` (`session-c:67`) |

Each item in `tool_calls`:
- `name`: `str` — observed values: `view_file`, `write_to_file`, `replace_file_content`, `multi_replace_file_content`, `list_dir`, `grep_search`, `run_command`, `manage_task`, `schedule`.
- `args`: `dict` — **CRITICAL DIFFERENCE between `transcript.jsonl` and `transcript_full.jsonl`** (see Section 5). No `id` field exists on any tool call.

### `VIEW_FILE`
Cited: `session-a/transcript.jsonl:9`, `session-a/transcript.jsonl:32`, `session-c/transcript.jsonl:8`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "MODEL"`, `status: "DONE"` |
| `content` | `str` | Required | Formatted file view output |
| `truncated_fields` | `list[str]` | Optional | `["content"]` (`session-c:28`) |

### `CODE_ACTION`
Cited: `session-a/transcript.jsonl:38`, `session-a/transcript.jsonl:51`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "MODEL"`, `status: "DONE"` |
| `content` | `str` | Required | Diff / write confirmation text |
| `truncated_fields` | `list[str]` | Optional | `["content"]` (`session-a:51`) |

### `LIST_DIRECTORY`
Cited: `session-a/transcript.jsonl:6`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "MODEL"`, `status: "DONE"` |
| `content` | `str` | Required | Directory listing text |

### `GREP_SEARCH`
Cited: `session-b/transcript_full.jsonl` (5×), `session-c/transcript_full.jsonl` (13×)

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "MODEL"`, `status: "DONE"` |
| `content` | `str` | Required | Match results text |
| `truncated_fields` | `list[str]` | Optional | `["content"]` |

### `RUN_COMMAND`
Cited: `session-a/transcript.jsonl:59`, `session-c/transcript_full.jsonl:44`, `:120`, `:279`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "MODEL"`, `status: "DONE"` or `"RUNNING"` |
| `content` | `str` | Required | Command output or background-task launch notice |
| `exit_code` | `int` | Optional (`session-c` only, when `status == "DONE"`) | `0` (`session-c:44`, `session-c:279`) |

Note: When a command backgrounds (`status: "RUNNING"`), `exit_code` is absent and the full output is written to `.system_generated/tasks/task-<step_index>.log` (e.g., `step_index=119` → `task-119.log`).

### `GENERIC`
Cited: `session-a/transcript.jsonl:62` (result of `schedule` and `manage_task`), `session-b/transcript_full.jsonl:72`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "MODEL"`, `status: "DONE"` or `"RUNNING"` |
| `content` | `str` | Required | Tool output text |

### `SYSTEM_MESSAGE`
Cited: `session-a/transcript.jsonl:70`, `session-b/transcript_full.jsonl:79`, `session-c/transcript_full.jsonl:122`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "SYSTEM"`, `status: "DONE"` |
| `content` | `str` | Required | `<SYSTEM_MESSAGE>...</SYSTEM_MESSAGE>` (background task completion payload) |
| `truncated_fields` | `list[str]` | Optional | `["content"]` (`session-c:122`) |

### `EPHEMERAL_MESSAGE` (`session-a` only)
Cited: `session-a/transcript.jsonl:4`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "SYSTEM"`, `status: "DONE"` |
| `content` | `str` | Required | Injected system/context reminder |

### `CONVERSATION_HISTORY`
Cited: `session-a/transcript.jsonl:2`, `session-c/transcript_full.jsonl:2`, `:184`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "SYSTEM"`, `status: "DONE"` |
| `content` | `str` | Required | Prior conversation summaries / references |

### `KNOWLEDGE_ARTIFACTS`
Cited: `session-a/transcript.jsonl:3`, `session-b/transcript_full.jsonl:3`, `session-c/transcript_full.jsonl:3`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "SYSTEM"`, `status: "DONE"` |
| *(no `content` field)* | — | — | Always empty in all 4 observed occurrences |

### `CHECKPOINT` (`session-b`, `session-c`)
Cited: `session-b/transcript_full.jsonl:6`, `session-c/transcript_full.jsonl:6`, `:181`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "SYSTEM"`, `status: "DONE"` |
| `content` | `str` | Required | Checkpoint/compaction summary (1.8 KB at start; 15.5 KB mid-session at `session-c:181`) |

### `ERROR_MESSAGE` (`session-b` only)
Cited: `session-b/transcript_full.jsonl:148`, `:150`, `:154`, `:156`

| Field | Type | Optional? | Example (anonymized) |
| :--- | :--- | :--- | :--- |
| envelope fields | — | Required | `source: "SYSTEM"`, `status: "DONE"` |
| `content` | `str` | Required | Formatted error text (`len = len(error) + 7`) |
| `error` | `str` | Required | Underlying error message string |
| `error_code` | `int` | Required | `2` (observed on all 4 records) |

---

## 5. `transcript.jsonl` vs `transcript_full.jsonl` (Truncation & Serialization)

1. **`content` and `thinking` truncation**: Strings exceeding ~4096 chars are replaced in `transcript.jsonl` with:
   `head (≈2048 chars) + "\n<truncated N bytes>\n" + tail (≈2048 chars)` (total ≈4118–4121 chars).
   Verified at `session-c/transcript.jsonl:1` (`content`: 4120 vs 6177, marker at index 2048) and `:67` (`thinking`: 4118 vs 6546, marker at index 2046). Flagged with `truncated_fields: ["content"]` or `["thinking"]`.
2. **`tool_calls[].args` double-serialization (ALWAYS differs, even without `truncated_fields`!)**:
   - In `transcript.jsonl`, **every** value inside `tool_calls[].args` is stringified (`Overwrite: "true"`, `ArtifactMetadata: "{...}"`, `toolAction: "\"Listing directory contents\""`).
   - In `transcript_full.jsonl`, values are native JSON types (`Overwrite: true`, `ArtifactMetadata: {...}`, `toolAction: "Listing directory contents"`).
   - Verified at `session-a/transcript.jsonl:5` (no `truncated_fields`) and `:37` (with `truncated_fields: ["tool_calls"]`).
   - When an individual arg string exceeds ~2048 chars (e.g., `CodeContent` at `session-a:37`), it is truncated with `\n<truncated N bytes>` and the record gets `truncated_fields: ["tool_calls"]`.
3. **Recommendation**: Always parse `transcript_full.jsonl` when present; fall back to `transcript.jsonl` with a safe JSON-unstringifier for `tool_calls[].args`.

---

## 6. Tool Call ↔ Result Pairing

- There are **no** `tool_call_id` or `call_id` fields anywhere in the JSONL.
- In all three samples, every `PLANNER_RESPONSE` with `tool_calls` contained **exactly 1** tool call (`multi_call_turns = 0`).
- Pairing is strictly **positional** after sorting by `step_index`: the next non-system model step matches the preceding tool call:
  - `view_file` → `VIEW_FILE`
  - `write_to_file` / `replace_file_content` / `multi_replace_file_content` → `CODE_ACTION`
  - `list_dir` → `LIST_DIRECTORY`
  - `grep_search` → `GREP_SEARCH`
  - `run_command` → `RUN_COMMAND`
  - `manage_task` / `schedule` → `GENERIC`
- In `session-b`, 2 `view_file` calls initially looked unmatched only because line order was out of order (`step_index` 21 before 20) and `ERROR_MESSAGE` steps interleaved at the end of the session (`:148–156`).

---

## 7. Auxiliary Files in `session-c` Brain Folder (`6dd2d602-...`)

### `.system_generated/messages/*.json` & `read.json`
6 message JSON files — **exact 1:1 correspondence** with the 6 `SYSTEM_MESSAGE` records in `session-c/transcript_full.jsonl`:

| Field | Type | Meaning / Added value over JSONL |
| :--- | :--- | :--- |
| `id` | `str` (UUID) | Message ID (also keys `read.json`) |
| `timestamp` | `str` (ISO-8601 UTC, **nanosecond** precision) | Higher precision than JSONL's 1s `created_at` |
| `priority` | `str` | `"MESSAGE_PRIORITY_HIGH"` |
| `sender` | `str` | `"<session-uuid>/task-<step_index>"` — **exact link to background task!** |
| `recipient` | `str` | `"<session-uuid>"` |
| `content` | `str` | Notification body (capped ~8.4 KB; full log is in `tasks/`) |
| `renderDetails` | `dict` (`{"messageTitle": str}`) | Human-readable notification title |
| `sourceMetadata` | `dict` (`{"tool": {"conversationId", "stepIndex", "toolCall"}}`) | **Exact back-reference to originating `RUN_COMMAND` `step_index`!** |

`read.json`: dict mapping each of the 6 message UUIDs to read state. `undelivered/` was empty.

### `.system_generated/tasks/task-<step_index>.log`
6 log files matching the exact 6 `RUNNING` `RUN_COMMAND` `step_index` values in `session-c`:
`task-119.log` (39 KB), `task-132.log` (38 KB), `task-266.log` (2.3 KB), `task-270.log` (223 KB), `task-282.log` (9 KB), `task-290.log` (38 KB).
**Value added**: holds the **full, untruncated** output of backgrounded commands (whereas `SYSTEM_MESSAGE` and `messages/*.json` cap at ~8.4 KB).

### Artifact `*.metadata.json`
Next to `implementation_plan.md` and `walkthrough.md`:

| Field | Type | Optional? | Notes |
| :--- | :--- | :--- | :--- |
| `summary` | `str` | Required | Multi-line summary of the artifact |
| `updatedAt` | `str` (ISO-8601 UTC) | Required | Last updated timestamp |
| `userFacing` | `bool` | Required | Whether shown in UI |
| `requestFeedback` | `bool` | Optional | Present on `implementation_plan.md.metadata.json`, absent on `walkthrough.md.metadata.json` |

---

## 8. SQLite Conversation DB (`conversations/<uuid>.db`) — Read-Only Inspection

**Yes, SQLite `.db` files exist for the IDE variant** (109 files in `antigravity-ide/conversations/`, 187 in `antigravity/conversations/`).
Inspected `6dd2d602-....db` (4,530,176 bytes) with `?mode=ro` (no protobuf decoded):

| Table | Rows | Columns | Correlation to `session-c` JSONL |
| :--- | ---: | :--- | :--- |
| `trajectory_meta` | 1 | `trajectory_id` (TEXT PK), `cascade_id` (TEXT), `trajectory_type` (INT), `source` (INT) | Session identity |
| `steps` | **297** | `idx` (INT PK), `step_type` (INT), `status` (INT), `has_subtrajectory` (numeric), `metadata` (BLOB), `error_details` (BLOB), `permissions` (BLOB), `task_details` (BLOB), `render_info` (BLOB), `step_payload` (BLOB), `step_format` (INT) | Matches `step_index` range `[0, 296]` (**3 steps omitted from JSONL!**) |
| `gen_metadata` | **144** | `idx` (INT PK), `data` (BLOB), `size` (INT) | Exact match to **`PLANNER_RESPONSE` count (144)**! |
| `executor_metadata` | **8** | `idx` (INT PK), `data` (BLOB) | Exact match to **`RUN_COMMAND` count (8)**! |
| `trajectory_metadata_blob` | 1 | `id` (TEXT PK), `data` (BLOB) | Session-level protobuf blob |
| `parent_references` | 0 | `idx` (INT PK), `data` (BLOB) | Likely subagent/parent links (empty in this session) |
| `battle_mode_infos` | 0 | `idx` (INT PK), `data` (BLOB) | Empty in this session |

---

## 9. Metadata Availability Summary (JSONL Only)

| Metadata Item | Status | Notes / Evidence |
| :--- | :---: | :--- |
| Timestamps (`created_at`) | **PRESENT** | 1s UTC ISO-8601 on every record (`session-a:1`..`session-c:294`). Sub-second precision only in `messages/*.json`. |
| Step durations | **ABSENT** | No `duration`/`ended_at` fields; only delta between consecutive `created_at` values (estimate). |
| Tool call IDs | **ABSENT** | No `id` on `tool_calls[]` or result records; pairing is positional. |
| Token counts | **ABSENT** | Not in JSONL (possibly inside SQLite `gen_metadata` BLOB — unverified). |
| Model name | **ABSENT** | Not in JSONL (possibly inside SQLite `gen_metadata` BLOB — unverified). |
| Cost / credits | **ABSENT** | Not present anywhere in JSONL. |
| Workspace path | **PARTIAL** | Not an envelope field; inferred from `tool_calls[].args` (`Cwd`, `DirectoryPath`, `SearchPath`, `TargetFile`, `AbsolutePath`). |
| Error info | **PARTIAL** | `ERROR_MESSAGE` has `error` & `error_code` (`session-b:148–156`); `RUN_COMMAND` gained `exit_code` only in `session-c` (`:44`, `:279`), absent on `RUNNING` commands. |
| Subagents / nesting | **ABSENT** (in samples) | No subagent records in `session-a/b/c`; SQLite has `has_subtrajectory` & `parent_references` columns (unused here). |
| Checkpoints | **PRESENT** (`b`, `c`) | `CHECKPOINT` records in `session-b:6` and `session-c:6, 181`. |

---

## 10. Secrets & PII Patterns Observed (Counts Only — No Values)

A redaction layer **must** cover at least these patterns observed in `transcript_full.jsonl`:
- **POSIX / WSL home paths** (`/home/<user>/...`, `/Users/<user>/...`) — `session-c` had 192 hits.
- **Windows user paths** (`C:\Users\<user>\...`) — expected on Windows sessions.
- **Email addresses** — `session-c` had 47 hits.
- **Database / cache connection strings** (`postgres://`, `postgresql://`, `mysql://`, `mongodb://`, `redis://`) — `session-c` had 8 hits.
- **UUIDs** (session IDs, task IDs, internal entity IDs) — `session-c` had 61 hits.
- Also proactively redact (not hit in these 3 samples, standard safety): Bearer/JWT tokens, AWS keys (`AKIA...`), GitHub tokens (`ghp_...`, `github_pat_...`), PEM private keys, `API_KEY`/`SECRET`/`PASSWORD`/`TOKEN` assignments, and URL query params containing secrets.
