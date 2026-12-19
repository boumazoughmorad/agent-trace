# Analytics Reference

All metrics produced by `agent-trace analyze` (`schemaVersion: 1`). Every heuristic or derived value is explicitly marked **`[ESTIMATE]`**.

## 1. Timeline (`timeline`)

| Metric | Type | Definition |
| :--- | :---: | :--- |
| `wall_time_seconds` | Exact (1s precision) | `max(created_at) - min(created_at)` across timestamped steps. Includes idle gaps between user turns. |
| `active_time_seconds` | **`[ESTIMATE]`** | Sum of non-negative step-to-step deltas `<= idle_threshold_seconds` (default `300s`, CLI flag `--idle-threshold`). |
| `idle_gap_count` | **`[ESTIMATE]`** | Number of consecutive timestamp deltas `> idle_threshold_seconds`. |
| `entries[].delta_seconds` | Exact (1s precision) | Seconds since the previous timestamped step (`null` on first timestamped step). |

## 2. Tools (`tools`)

| Metric | Type | Definition |
| :--- | :---: | :--- |
| `total_calls` | Exact | Total number of `ToolCall` entries across all assistant steps. |
| `by_tool[].calls` | Exact | Count of calls per tool name. |
| `by_tool[].failures` | Exact (within data) | Paired result has `exit_code != 0` or `status == "failed"`. |
| `by_tool[].successes` | Exact (within data) | Paired result exists and is not classified as failure. |
| `by_tool[].unpaired` | Exact | Call has no paired `tool_result` step. |
| `error_step_count` | Exact | Count of standalone `ERROR_MESSAGE` (`kind == "error"`) steps. |
| `multi_call_turn_count` | Exact | Assistant turns issuing `>= 2` tool calls. |
| `calls_per_turn_distribution` | Exact | Histogram of tool calls per assistant turn. |
| `slowest_steps` | **`[ESTIMATE]`** | Top 5 non-idle steps ranked by `delta_seconds` from the preceding step (includes LLM + tool execution time). |

## 3. Files (`files`)

Built strictly from documented tool arguments (`AbsolutePath`, `TargetFile`, `Path` on `read_file`/`write_file`/`edit_file`/`view_file`/`write_to_file`/`replace_file_content`/`multi_replace_file_content`).

| Metric | Type | Definition |
| :--- | :---: | :--- |
| `total_read` / `total_written` / `total_edited` | Exact | Total touch counts across paired tool results. |
| `unique_files` | Exact | Distinct paths (home directory redacted to `<HOME>` by default). |
| `files[].read_count` / `write_count` / `edit_count` | Exact | Per-file counts with `first_step` and `last_step`. |

## 4. Loop & Error-Burst Detectors (`loops`) — all **`[ESTIMATE]`**

Findings never include raw message content.

| Detector | Default Threshold | Rule |
| :--- | :--- | :--- |
| `repeated_tool_call` | `--repeat-threshold 3` (window `10` steps) | Identical `(tool_name, sorted_JSON_args)` repeated `>= N` times within `10` steps. Full args (including `StartLine`/`EndLine`) are compared, so paginated reads of one file are **not** flagged. |
| `repeated_file_edit` | `--edit-threshold 3` | Same file edited or written `>= N` times across the session. |
| `error_burst` | `--error-threshold 3` (window `10` steps) | `>= N` failures (`kind == "error"`, `status == "failed"`, or `exit_code != 0`) within `10` steps. |

## 5. Tokens & Context (`tokens`) — `dec-style` only

When no assistant step carries `usage`, `available` is `false` and `note` is `"not available in this format"`.

> **Unverified assumption:** Whether `input_tokens` already includes `cache_read_tokens` in Antigravity `dec-style` transcripts is **unverified**. Raw numbers are always reported verbatim.

| Metric | Type | Definition |
| :--- | :---: | :--- |
| `total_input_tokens` / `output_tokens` / `cache_read_tokens` | Exact (raw) | Sum of raw per-turn fields from `Step.usage`. |
| `turns[]` | Exact (raw) + **`[ESTIMATE]`** | Per-assistant-turn series (`input_tokens`, `output_tokens`, `cache_read_tokens`, plus `context_size = input_tokens + cache_read_tokens` `[ESTIMATE]`). |
| `by_model[]` | Exact (raw) | Summed raw counts grouped by `Step.model`. |
| `largest_jumps[]` | **`[ESTIMATE]`** | Top 5 positive `context_size` deltas between consecutive assistant turns. |
| `detected_drops[]` | **`[ESTIMATE]`** | Negative `context_size` deltas `<= -100` **within the same segment** (never crossing a `STEP_INDEX_RESTART` boundary). Classified as `compaction_confirmed` if a `CHECKPOINT` step lies within `[from_step - 3, to_step + 3]` (default `checkpoint_window_steps = 3`), else `unexplained_drop`. |
| `estimated_tokens_per_tool_call` | **`[ESTIMATE]`** | `(total_input_tokens + total_output_tokens) / total_tool_calls` (excludes `cache_read_tokens` to avoid double-counting). |
| `estimated_cost_usd` | **`[ESTIMATE]`** | Computed **only** when `--pricing FILE` is supplied (see `pricing.example.toml`). Treats input, output, and cache-read counts as independent raw quantities. |
