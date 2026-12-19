# `agent-trace` Architecture Guide

A code-grounded guide for contributors and maintainers. Every file path, class, function, threshold, and test name below reflects the implementation on this branch. Items whose upstream Antigravity meaning is unknown are marked **unverified**.

> Historical discovery and design documents live under [`docs/design/`](design/). Operational references live at [`docs/analytics.md`](analytics.md), [`docs/security.md`](security.md), and [`docs/releasing.md`](releasing.md).

---

## 1. Overview & Data Flow

`agent-trace` is a local-first, strictly read-only Python (`>= 3.11`) viewer and analyzer for AI coding-agent session transcripts. The first supported harness is **Google Antigravity** (JSONL transcripts + brain auxiliary files; no SQLite/protobuf decoding in v1).

```mermaid
flowchart LR
  Disk["~/.gemini/&lt;variant&gt;/brain/&lt;id&gt;/<br/>or bundled demo-session"] --> Disc["discovery.py<br/>discover_sessions()"]
  Disc -->|"SessionRef<br/>(stat metadata only)"| Reg["server/app.py<br/>_collect_registry()"]
  Reg --> Cache["_SessionCache<br/>LRU (path, mtime, size)"]
  Cache -->|"cache miss"| Parser["parser.py<br/>parse_session()"]
  Parser --> Schema["schema/models.py<br/>Session / Step / ToolCall ..."]
  Schema --> Analytics["analytics/<br/>analyze_session()"]
  Analytics --> Report["SessionReport<br/>(schemaVersion: 1)"]
  Cache --> API["FastAPI /api/v1/*<br/>Host check + redact=true"]
  Report --> API
  API --> UI["web/static/js/*.js<br/>Preact + htm + uPlot"]
```

Entry points:
- **CLI**: `agent-trace` → `agent_trace.cli.main:app` (`pyproject.toml`, `src/agent_trace/cli/main.py`). Commands: `sessions`, `summary`, `analyze`, `serve`, plus `--version`.
- **Web server**: `agent-trace serve` creates a FastAPI app via `agent_trace.server.app:create_app()` and runs `uvicorn` on `127.0.0.1:8765` by default.
- **Browser UI**: Zero-build ES modules loaded via `<script type="importmap">` in `src/agent_trace/web/static/index.html` using vendored `preact`, `htm`, and `uPlot`.

---

## 2. Module Map

| Package / Module | Responsibility | Key Public Symbols | Called By |
| :--- | :--- | :--- | :--- |
| `src/agent_trace/schema/models.py` | Harness-agnostic Pydantic v2 data model | `Session`, `Step`, `ThinkingBlock`, `TokenUsage`, `ToolCall`, `ToolResult`, `FileChange`, `LineRange`, `ErrorInfo`, `BackgroundTask`, `ArtifactRef`, `ParseWarning`, literal type aliases | `parser.py`, `analytics/*`, `server/app.py`, `cli/main.py` |
| `src/agent_trace/redaction/home.py` | Redact Windows & POSIX user home prefixes to `<HOME>` | `redact_home_paths()` | `analytics/files.py`, `analytics/loops.py`, `server/app.py`, `cli/main.py` |
| `src/agent_trace/demo/__init__.py` | Path pointer to bundled synthetic demo session | `DEMO_SESSION_DIR` | `cli/main.py` (`--demo`) |
| `src/agent_trace/adapters/antigravity/discovery.py` | Metadata-only scan of Antigravity data roots | `DEFAULT_ROOTS`, `SessionRef`, `discover_sessions()` | `server/app.py`, `cli/main.py` |
| `src/agent_trace/adapters/antigravity/parser.py` | Tolerant read-only JSONL + aux-file parser | `parse_session()` | `server/app.py`, `cli/main.py` |
| `src/agent_trace/analytics/timeline.py` | Ordered timeline deltas, wall time, `[ESTIMATE]` active time | `TimelineEntry`, `TimelineStats`, `compute_timeline()` | `analytics/report.py`, `analytics/tools.py` |
| `src/agent_trace/analytics/tools.py` | Tool counts, ok/fail/unpaired, parallel turns, slowest steps | `ToolStat`, `SlowStep`, `ToolStats`, `compute_tool_stats()` | `analytics/report.py` |
| `src/agent_trace/analytics/files.py` | Aggregated read/write/edit counts and first/last step | `FileTouch`, `FileStats`, `compute_file_stats()` | `analytics/report.py` |
| `src/agent_trace/analytics/loops.py` | Three `[ESTIMATE]` per-segment loop/error detectors | `LoopFinding`, `detect_loops()` | `analytics/report.py` |
| `src/agent_trace/analytics/tokens.py` | `dec-style` raw tokens, `[ESTIMATE]` `context_size`, drops, optional TOML pricing | `ModelPricing`, `TokenTurn`, `ModelTokenTotal`, `ContextChange`, `TokenStats`, `load_pricing_toml()`, `compute_token_stats()` | `analytics/report.py`, `cli/main.py` |
| `src/agent_trace/analytics/report.py` | Combines all analytics into versioned `SessionReport` | `SessionReport`, `analyze_session()` | `server/app.py`, `cli/main.py` |
| `src/agent_trace/server/app.py` | Read-only FastAPI app, LRU cache, Host check, redaction gate | `create_app()` | `cli/main.py` (`serve`), `tests/test_server.py`, `tests/test_web_assets.py` |
| `src/agent_trace/cli/main.py` | Typer CLI commands and text/JSON formatting | `app`, `sessions`, `summary`, `analyze`, `serve` | Console script `agent-trace` |
| `src/agent_trace/web/static/` | Static zero-build SPA (`index.html`, `styles.css`, `js/*.js`, `vendor/*`) | `app.js`, `api.js`, `timeline.js`, `analytics.js`, `aux_tabs.js` | Browser via `StaticFiles` mounted at `/static` |

---

## 3. The Parser in Depth (`src/agent_trace/adapters/antigravity/parser.py`)

`parse_session(path: str | Path) -> Session` executes the following steps in order:

### 3.1 Locate transcript & fallback (`_locate_transcript`)
1. Accepts a direct file, a brain folder (`<dir>/.system_generated/logs/`), or a bare folder (`<dir>/`).
2. Prefers `transcript_full.jsonl`. If absent, falls back to `transcript.jsonl`, sets `is_short = True`, and emits `FALLBACK_SHORT_TRANSCRIPT`.
3. If neither exists, raises `FileNotFoundError`.

### 3.2 Stream lines, BOM handling, and bad JSON
- Opens with `encoding="utf-8-sig"` (strips UTF-8 BOM).
- Skips blank lines.
- On `json.JSONDecodeError` or non-`dict` JSON, emits `BAD_JSON_LINE` with `raw_line` and continues.

Synthetic example (`tests/fixtures/antigravity/malformed-and-unknown/transcript_full.jsonl`):
```json
{not valid json at all
{"step_index":1,"type":"FUTURE_EVENT","source":"SYSTEM","status":"DONE","created_at":"2026-09-01T00:00:01Z","custom_flag":true,"nested":{"a":1}}
```
Line 2 emits `BAD_JSON_LINE`; line 3 maps to `Step.kind = "unknown"` with `UNKNOWN_TYPE` and preserves `custom_flag` and `nested` inside `Step.extra`.

### 3.3 Restart detection & segmentation
Before sorting, the parser scans lines in file order and tracks `seg_max_seq`, `seg_max_ts`, and `seg_seqs_seen` for the current segment (`current_segment`, starting at `0`):
- Starts a new segment (`current_segment += 1`) when:
  - `seq < seg_max_seq` **and** (`created_at > seg_max_ts` when both timestamps exist, else `seq in seg_seqs_seen`), **or**
  - `seq == seg_max_seq` **and** both timestamps exist **and** `created_at > seg_max_ts`.
- Emits one `STEP_INDEX_RESTART` warning per restart after reading the file (reporting segment number, line number, and previous segment end line/count).
- **What a restart represents inside Antigravity (rewind, retry, edit, or crash recovery) is unverified.**
- Internal `Step.id` is `{session_id}:{seq}` for the first occurrence and `{session_id}:{seq}#{occ}` for subsequent occurrences across the session.
- A repeated `seq` **within the same segment** emits `DUPLICATE_STEP_INDEX`.

Synthetic example (`tests/fixtures/antigravity/duplicate-step-index/transcript_full.jsonl`):
```json
{"step_index":1,"type":"PLANNER_RESPONSE","source":"MODEL","status":"DONE","created_at":"2026-12-19T12:00:01Z","model":"demo-model","input_tokens":1000,"output_tokens":20,"cache_read_tokens":500,"content":"First attempt."}
{"step_index":1,"type":"PLANNER_RESPONSE","source":"MODEL","status":"DONE","created_at":"2026-12-19T12:00:10Z","model":"demo-model","input_tokens":600,"output_tokens":10,"cache_read_tokens":0,"content":"Retried step 1."}
```
Because the second record has `created_at` `12:00:10Z > 12:00:01Z`, it starts segment `1` and emits `STEP_INDEX_RESTART`.

### 3.4 Out-of-order detection, sorting, and gaps
- Detects `OUT_OF_ORDER_STEP` when `step.seq < prev_seq` within the same segment.
- Sorts canonically by `(s.segment, s.seq, s.created_at is None, s.created_at or "", s.raw_line)`.
- Detects `STEP_INDEX_GAP` when consecutive steps in the same segment satisfy `curr_s.seq > prev_s.seq + 1`.

Synthetic example (`tests/fixtures/antigravity/out-of-order/transcript_full.jsonl`):
```json
{"step_index":2,"type":"VIEW_FILE","source":"MODEL","status":"DONE","created_at":"2026-08-26T12:00:03Z","content":"print('hello')"}
{"step_index":1,"type":"PLANNER_RESPONSE","source":"MODEL","status":"DONE","created_at":"2026-08-26T12:00:01Z","thinking":"Reading file out of flush order.","tool_calls":[{"name":"view_file","args":{"AbsolutePath":"C:\\Users\\demo\\project\\hello.py"}}]}
```
Sorting restores order `0, 1, 2, 3` before pairing so `view_file` pairs cleanly with `VIEW_FILE`.

### 3.5 Short-transcript fallback & truncation normalization
When `is_short = True`, `_parse_tool_calls()` passes every string value in `tool_calls[].args` through `_maybe_unstringify_arg()` (`json.loads`). If any value changes, emits `STRINGIFIED_ARGS_NORMALIZED`. Any field containing `<truncated N bytes>` (regex `_TRUNCATION_MARKER_RE`) is recorded in `truncated_fields` and emits `TRUNCATED_CONTENT`.

Synthetic example (`tests/fixtures/antigravity/short-transcript-only/transcript.jsonl`):
```json
{"step_index":1,"type":"PLANNER_RESPONSE","source":"MODEL","status":"DONE","created_at":"2026-07-15T09:00:01Z","thinking":"short thought","tool_calls":[{"name":"write_to_file","args":{"TargetFile":"\"C:\\\\Users\\\\demo\\\\project\\\\out.txt\"","Overwrite":"true","ArtifactMetadata":"{\"userFacing\":true}","CodeContent":"\"abc\\n<truncated 50 bytes>\""}}],"truncated_fields":["tool_calls"]}
```
Normalized args become `Overwrite: True` (`bool`), `ArtifactMetadata: {"userFacing": True}` (`dict`), and unquoted `TargetFile`.

### 3.6 Event mapping, model & token usage
- `_TYPE_MAP` maps known `type` values to `(StepKind, ToolCategory | None)`. Unknown types map to `("unknown", None)` with `UNKNOWN_TYPE`.
- `_ENVELOPE_KEYS` excludes mapped top-level fields (`step_index`, `type`, `source`, `status`, `created_at`, `content`, `thinking`, `tool_calls`, `truncated_fields`, `error`, `error_code`, `exit_code`, `model`, `input_tokens`, `output_tokens`, `cache_read_tokens`). All other keys are stored verbatim in `Step.extra`.
- `model` (`str`) and `usage: TokenUsage` (`input_tokens`, `output_tokens`, `cache_read_tokens`) are populated when present as valid non-bool integers; otherwise `None`.

Synthetic example (`tests/fixtures/antigravity/dec-style/.system_generated/logs/transcript_full.jsonl`):
```json
{"step_index":1,"type":"PLANNER_RESPONSE","source":"MODEL","status":"DONE","created_at":"2026-12-19T12:00:01Z","model":"demo-model","input_tokens":1200,"output_tokens":80,"cache_read_tokens":400,"thinking":"Inspecting and creating helper in parallel.","tool_calls":[{"name":"read_file","args":{"Path":"C:\\Users\\demo\\project\\config.py"}},{"name":"write_file","args":{"Path":"C:\\Users\\demo\\project\\helper.py","Content":"def ok():\n    return True\n","Overwrite":true}}]}
```

### 3.7 Positional tool call ↔ result pairing (`_pair_tool_calls`)
Antigravity JSONL has no `tool_call_id`. After sorting, for each `assistant` step with `tool_calls`:
- Scans forward inside the **same segment** (`if candidate.segment != step.segment: break`).
- Stops on the next `assistant` or `user` step; skips system/checkpoint/error steps.
- Pairs each `tool_result` positionally (`call.paired_step_seq = candidate.seq`, `candidate.tool_result.paired_call_index = call_idx`) and calls `_extract_file_changes(call)`.
- `_extract_file_changes()` extracts `FileChange` only from documented argument names:
  - `view_file` → `AbsolutePath` (`read`, optional `StartLine`/`EndLine`)
  - `read_file` → `Path` (`read`, optional `StartLine`/`EndLine`)
  - `write_to_file` → `TargetFile` (`write`)
  - `write_file` → `Path` (`write`)
  - `replace_file_content`, `multi_replace_file_content` → `TargetFile` (`edit`, optional `StartLine`/`EndLine`)
  - `edit_file` → `Path` (`edit`)
  - `list_dir` → `DirectoryPath` (`list`)
  - `grep_search` → `SearchPath` (`search`)
- Any unmatched trailing call emits `UNPAIRED_TOOL_CALL`.

### 3.8 Auxiliary files & untruncated output fallback
Executed only when `brain_root` is detected (`.system_generated/logs/` layout):
1. `_load_artifacts()` reads `<brain>/*.metadata.json` into `ArtifactRef`.
2. `_load_background_tasks()` scans `.system_generated/tasks/task-<seq>.log` (sets `tool_result.task_log_ref`) and `.system_generated/messages/*.json` (skips `read.json`), linking via `sourceMetadata.tool.stepIndex` or `sender` suffix `/task-<seq>`, and matching `SYSTEM_MESSAGE` steps by 1s UTC timestamp prefix (`[:19]`).

Synthetic example (`tests/fixtures/antigravity/aug27-style/.system_generated/messages/msg-demo-0001.json`):
```json
{
  "id": "msg-demo-0001",
  "timestamp": "2026-08-27T08:00:20.123456Z",
  "sender": "demo-session/task-5",
  "renderDetails": { "messageTitle": "Background pytest completed" },
  "sourceMetadata": { "tool": { "stepIndex": 5 } }
}
```
3. `_load_untruncated_outputs()` replaces truncated `tool_result.output` with `.system_generated/steps/<seq>/output.txt` (preferred) or `.system_generated/tasks/task-<seq>.log`, records `full_output_from`, and removes only `"content"` from `truncated_fields`.

---

## 4. Internal Schema (`src/agent_trace/schema/models.py`)

All models inherit from Pydantic v2 `BaseModel`.

- **`Session`**: `id`, `harness`, `data_variant` (optional: inferred from path parts), `source_path`, `started_at`/`ended_at` (optional: missing if no timestamps), `inferred_workspace` (optional: **currently unused**), `format_version_hint` (optional: heuristic label), `artifacts`, `steps`, `background_tasks`, `warnings`.
- **`Step`**: `id` (unique internal key), `seq` (source `step_index`), `segment` (default `0`), `raw_line`, `kind`, `source`, `status`, `created_at` (optional), `raw_type` (verbatim for unknown events), `text` (optional; `None` on `tool_result`), `thinking: ThinkingBlock | None`, `model: str | None`, `usage: TokenUsage | None`, `tool_calls`, `tool_result: ToolResult | None`, `error: ErrorInfo | None`, `truncated_fields`, `extra: dict[str, Any]`.
- **`ThinkingBlock`**: `text`, `truncated = False`.
- **`TokenUsage`**: `input_tokens`, `output_tokens`, `cache_read_tokens` (all `int | None`, because older formats omit them and **disjointness is unverified**).
- **`ToolCall`**: `id` (optional: **unused** in Antigravity), `name`, `args`, `paired_step_seq` (optional).
- **`ToolResult`**: `call_id` (optional: **unused** in Antigravity), `paired_call_index`, `category`, `output`, `exit_code` (optional: absent on older/async commands), `is_async`, `file_changes`, `task_log_ref`, `full_output_from`.
- **`FileChange`**: `path`, `action` (`read`/`write`/`edit`/`list`/`search`), `line_range: LineRange | None` (`start`, `end`).
- **`ErrorInfo`**: `code: int | str | None`, `message`.
- **`BackgroundTask`**: `step_seq`, `log_path`, `message_id`, `message_title`, `completed_at`, `result_step_seq`.
- **`ArtifactRef`**: `filename`, `summary`, `updated_at`, `user_facing`, `request_feedback`.
- **`ParseWarning`**: `code` (`WarningCode` literal), `message`, `raw_line`, `step_seq`.

**How `extra` preserves unknown data**: In `parse_session()`, every key in the parsed JSON object not present in `_ENVELOPE_KEYS` is copied verbatim into `Step.extra`. Neither `parser.py` nor Pydantic drops unknown fields, and `Step.model_dump_json()` / `model_validate_json()` round-trips `extra` losslessly.

---

## 5. Analytics (`src/agent_trace/analytics/`)

| Module / Metric | Exact Formula / Rule | Defaults | Exact vs `[ESTIMATE]` |
| :--- | :--- | :--- | :---: |
| `timeline.wall_time_seconds` | `max(created_at) - min(created_at)` (1s precision) | — | Exact (1s precision) |
| `timeline.active_time_seconds` | Sum of non-negative deltas `<= idle_threshold_seconds` | `300s` | **`[ESTIMATE]`** |
| `timeline.idle_gap_count` | Count of consecutive deltas `> idle_threshold_seconds` | `300s` | **`[ESTIMATE]`** |
| `tools.by_tool[].failures` | Paired result has `status == "failed"` or `exit_code != 0` | — | Exact (within data) |
| `tools.by_tool[].successes` | Paired result exists and is not classified as failure | — | Exact (within data) |
| `tools.error_step_count` | Count of `kind == "error"` steps | — | Exact |
| `tools.slowest_steps` | Top `slowest_n` non-idle steps by `delta_seconds` desc | `slowest_n = 5` | **`[ESTIMATE]`** |
| `files.*` | Counts + `first_step`/`last_step` for `read`/`write`/`edit` (`list`/`search` skipped) | `redact_home = True` | Exact |
| `loops`: `repeated_tool_call` | Identical `(name, sorted_JSON_args)` repeated `>= N` within `window` steps (per segment) | `N=3`, `window=10` | **`[ESTIMATE]`** |
| `loops`: `repeated_file_edit` | Same redacted file `edit`/`write` `>= N` times (per segment) | `N=3` | **`[ESTIMATE]`** |
| `loops`: `error_burst` | `>= N` failures (`error`, `failed`, or `exit_code != 0`) within `window` steps (per segment) | `N=3`, `window=10` | **`[ESTIMATE]`** |
| `tokens.total_*` / `by_model` | Sum of raw per-turn fields | — | Exact (raw) |
| `tokens.turns[].context_size` | `input_tokens + cache_read_tokens` (assumes disjoint — **unverified**) | — | **`[ESTIMATE]`** |
| `tokens.detected_drops` | `delta <= -drop_min_delta` (same segment, `prev.seq != curr.seq`). `compaction_confirmed` if unclaimed `CHECKPOINT` in `[from_step - window, to_step + window]`, else `unexplained_drop` | `drop_min_delta=100`, `checkpoint_window_steps=3` | **`[ESTIMATE]`** |
| `tokens.estimated_tokens_per_tool_call` | `(total_input_tokens + total_output_tokens) / total_tool_calls` (excludes `cache_read_tokens`) | — | **`[ESTIMATE]`** |
| `tokens.estimated_cost_usd` | Computed only with user-supplied `--pricing` TOML; treats `input`/`output`/`cache_read` as independent | `pricing=None` | **`[ESTIMATE]`** |

---

## 6. Server & Web UI

### FastAPI Endpoints (`src/agent_trace/server/app.py`)
All routes are `GET` (read-only), emit no CORS headers, and use opaque 16-hex SHA-256 session IDs:
- `GET /` — serves `src/agent_trace/web/static/index.html` (and `/static` mounts static assets).
- `GET /api/v1/health` — `{"status": "ok", "version": __version__}`.
- `GET /api/v1/sessions` — metadata-only list sorted newest-first, plus cached light stats if present in `_SessionCache`.
- `GET /api/v1/sessions/{id}` — session metadata, `warnings_by_code`, `warnings`, `artifacts`, `background_tasks` (no `steps`).
- `GET /api/v1/sessions/{id}/steps?offset&limit&kind&tool&q&errors_only` — paginated (`offset >= 0`, `1 <= limit <= 500`), truncated previews (`_PREVIEW_CHARS = 240`, `preview: true`), server-side filter & case-insensitive substring search across `raw_type`, `text`, `thinking`, `tool_calls`, and `tool_result.output`.
- `GET /api/v1/sessions/{id}/steps/{seq}` — full step (`preview: false`), `paired_results`, and per-step `warnings`.
- `GET /api/v1/sessions/{id}/analysis` — same `SessionReport` (`schemaVersion: 1`) as `agent-trace analyze --json`.

### Cache & Security Model
- **`_SessionCache`**: in-memory `OrderedDict` LRU (`max_entries=16`), keyed by `(resolved_path, mtime, size)`.
- **Loopback + `Host` check**: `serve` binds `127.0.0.1` by default (non-loopback refused without `--unsafe-host`). `host_check_middleware` rejects any `Host` hostname not in `{"localhost", "127.0.0.1", "[::1]", "::1"}` with HTTP `403`.
- **Redaction default**: `redact=True` on all API routes (`redact_home_paths()` replaces Windows/POSIX home prefixes with `<HOME>`). `?redact=false` returns HTTP `403` unless `--allow-unredacted` is passed.
- **Safe rendering**: UI renders all transcript data via Preact/`htm` text nodes — zero `innerHTML`, `outerHTML`, or `dangerouslySetInnerHTML`. Zero external CDN/font requests.

### How the UI Fetches & Renders Each Tab (`src/agent_trace/web/static/js/`)
- `app.js`: Hash routing (`#/`, `#/sessions/<id>/<tab>?step=<seq>`). Fetches `/api/v1/sessions` on list view; fetches `/api/v1/sessions/<id>` and `/api/v1/sessions/<id>/analysis` in parallel on session view.
- `timeline.js`: Fetches `/steps?offset&limit=250` pages into a fixed-row (`54px`) virtualized scroller; renders `"retry/rewind · seg N"` dividers where `segment` changes; clicking a row fetches `/steps/<seq>` into `StepDetail`.
- `analytics.js`: Renders uPlot context-size curve (`compaction_confirmed` green, `unexplained_drop` red), tool usage bars, wall vs active time strip, loops table, and model totals from `analysis`.
- `aux_tabs.js`: Renders `FilesTab` from `analysis.files` and `WarningsTab` from `meta.warnings` / `meta.warnings_by_code` with `#step` jump buttons.

---

## 7. Format Drift Table

| Style | Key Additions / Changes | Where Handled in Code |
| :--- | :--- | :--- |
| `jul-style` | `EPHEMERAL_MESSAGE`, `KNOWLEDGE_ARTIFACTS` (empty), `CONVERSATION_HISTORY`, `GENERIC` (`schedule`/`manage_task`), no `CHECKPOINT`/`ERROR_MESSAGE`/`exit_code`/tokens | `parser.py` (`_TYPE_MAP`, `_infer_format_hint`) |
| `aug26-style` | `CHECKPOINT`, `ERROR_MESSAGE` (`error`, `error_code`), `GREP_SEARCH`; out-of-order flushes | `parser.py` (`_TYPE_MAP`, `ErrorInfo`, canonical sort, `OUT_OF_ORDER_STEP`) |
| `aug27-style` | `exit_code` on completed `RUN_COMMAND`; `messages/*.json`, `tasks/task-*.log`, `*.metadata.json` | `parser.py` (`_load_background_tasks`, `_load_artifacts`, `ToolResult.exit_code`) |
| `dec-style` | `model`, `input_tokens`, `output_tokens`, `cache_read_tokens`; parallel multi-call turns; all tool results collapsed to `GENERIC` (with `exit_code` on `run_command`); `read_file`/`write_file`/`edit_file` (`Path`); `steps/<seq>/output.txt`; `step_index` restarts | `parser.py` (`TokenUsage`, `Step.segment`, `STEP_INDEX_RESTART`, `_extract_file_changes`, `_load_untruncated_outputs`), `analytics/tokens.py`, `analytics/loops.py` |

---

## 8. Adding a New Harness Adapter

1. Create `src/agent_trace/adapters/<harness>/` with `__init__.py`, `discovery.py`, and `parser.py`.
2. In `discovery.py`: implement `discover_sessions(roots=None) -> list[SessionRef]` using directory/stat metadata **only** (never read transcript content during discovery).
3. In `parser.py`: implement `parse_session(path: str | Path) -> Session`:
   - Stream input tolerantly (bad lines → `BAD_JSON_LINE`, unknown types → `kind="unknown"` + `UNKNOWN_TYPE` + unmapped fields in `Step.extra`).
   - Populate `ToolCall.id` / `ToolResult.call_id` if the harness provides them (preferred over positional pairing).
   - Map file ops to `FileChange` and token/model fields to `Step.model` / `Step.usage: TokenUsage`.
   - Never write inside the harness data directory.
4. Add tiny synthetic fixtures (<= 40 lines each, fake paths like `C:\Users\demo\project`) under `tests/fixtures/<harness>/` and document them in `tests/fixtures/README.md`.
5. Add unit tests `tests/test_<harness>_parser.py` and discovery tests.
6. Register the new adapter in `src/agent_trace/server/app.py` and `src/agent_trace/cli/main.py` (keep `ruff check`, `ruff format --check`, `mypy`, and `pytest -m "not local_samples"` green).

---

## 9. Known Limitations & Test Protection Matrix

### Known Limitations
- v1 reads JSONL + brain auxiliary files only (no SQLite/protobuf decoding).
- Positional tool call pairing (no `tool_call_id` in Antigravity JSONL).
- `step_index` restart lookups in `server/app.py` (`get_step_detail`, `deltas` map) and `analytics/tools.py` (`steps_by_seq`) key by `seq` only rather than `(segment, seq)`.
- `checkpoint_seqs` in `analytics/tokens.py` is not scoped by `segment`.
- `Session.inferred_workspace`, `ToolCall.id`, and `ToolResult.call_id` are unused in v1.
- `input_tokens` vs `cache_read_tokens` overlap is **unverified**.

### Critical Behaviors → Protecting Tests

| Behavior | Test |
| :--- | :--- |
| Schema defaults, `extra` preservation, `model`/`TokenUsage` round-trip | `tests/test_schema.py::test_minimal_step_defaults`, `test_step_preserves_extra_losslessly`, `test_step_model_and_token_usage_round_trip`, `test_full_session_json_round_trip` |
| `jul-style` / `aug26-style` / `aug27-style` / `dec-style` parsing & aux files | `tests/test_antigravity_parser.py::test_parse_jul_style_bare_folder`, `test_parse_aug26_style_checkpoint_and_error`, `test_parse_aug27_style_brain_folder_with_aux`, `test_parse_dec_style_multi_call_and_token_extras` |
| Out-of-order sorting before pairing | `tests/test_antigravity_parser.py::test_parse_out_of_order_sorts_before_pairing` |
| Short transcript fallback, arg unstringification, truncation detection | `tests/test_antigravity_parser.py::test_parse_short_transcript_only_normalizes_and_flags_truncation` |
| Corrupt JSON lines, unknown event types, missing optional fields | `tests/test_antigravity_parser.py::test_parse_malformed_and_unknown_resilient` |
| UTF-8 BOM & multi-call count mismatch | `tests/test_antigravity_parser.py::test_parse_handles_utf8_bom_and_multi_call_mismatch` |
| Untruncated aux fallback (`steps/<n>/output.txt`, `tasks/task-<n>.log`) | `tests/test_antigravity_parser.py::test_parse_loads_untruncated_output_from_steps_and_tasks` |
| `step_index` restart segmentation & intra-segment duplicates | `tests/test_antigravity_parser.py::test_parse_duplicate_step_index_warns_keeps_both_and_unique_ids`, `test_parse_restart_keeps_segments_ordered_and_pairs_within_segment`, `test_parse_true_duplicate_within_same_segment_warns` |
| Metadata-only discovery across multiple roots (keeps duplicates) | `tests/test_discovery.py::test_default_roots_use_home_directory`, `test_discover_sessions_across_multiple_roots_keeps_duplicates`, `test_discover_sessions_handles_missing_root` |
| Wall time vs `[ESTIMATE]` active time & idle gaps | `tests/test_analytics_timeline.py::test_timeline_wall_and_active_time_with_idle_gap`, `test_timeline_custom_idle_threshold`, `test_timeline_handles_missing_timestamps` |
| Tool stats, failures, parallel turns, slowest steps | `tests/test_analytics_tools.py::test_tool_stats_counts_failures_parallel_and_slowest` |
| File touch counts & first/last step | `tests/test_analytics_files.py::test_file_stats_aggregates_counts_and_first_last_step` |
| Loop & error-burst detectors (incl. paginated reads & segment boundary) | `tests/test_analytics_loops.py::test_repeated_tool_call_positive_and_paginated_read_negative`, `test_repeated_file_edit_positive_and_below_threshold_negative`, `test_error_burst_positive_and_spread_negative`, `test_loop_detectors_do_not_cross_segments` |
| `context_size`, compaction vs unexplained drop, cache fluctuation, duplicate/cross-segment guards | `tests/test_analytics_tokens.py::test_token_stats_unavailable_for_old_formats`, `test_token_stats_context_size_jumps_drops_and_pricing`, `test_cache_fluctuation_does_not_produce_false_drop`, `test_duplicate_seq_pair_ignored_by_drop_detector`, `test_cross_segment_pair_ignored_by_drop_detector` |
| API security: no CORS, Host rebinding `403`, opaque `404`, redaction gate `403` | `tests/test_server.py::test_health_and_no_cors_headers`, `test_host_header_rebinding_blocked`, `test_sessions_list_and_unknown_404`, `test_redaction_default_and_allow_unredacted_flag` |
| API pagination, filters, search, detail, versioned analysis | `tests/test_server.py::test_session_metadata_steps_pagination_search_and_detail`, `test_analysis_endpoint_preserves_schema_version` |
| Static assets served, zero external URLs, zero `innerHTML` | `tests/test_web_assets.py::test_serves_index_static_assets_and_api`, `test_no_external_urls_in_app_static_assets`, `test_no_inner_html_in_app_ui` |
| CLI commands, `--version`, `--demo`, non-loopback refusal | `tests/test_cli.py`, `tests/test_cli_analyze.py`, `tests/test_cli_serve.py`, `tests/test_demo.py` |
