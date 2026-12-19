# Proposed Harness-Agnostic Internal Schema

A minimal, normalized internal schema designed so Antigravity is the first adapter, with later adapters (Claude Code, Codex, Cursor, etc.) mapping cleanly into the same core types.

## 1. Core Entities (TypeScript-style notation, spec only)

```text
Session {
  id: string                  // UUID or harness-assigned session id
  harness: "antigravity" | string
  dataVariant?: "antigravity" | "antigravity-ide" | "antigravity-cli"
  sourcePath: string          // anonymized/redacted on export
  startedAt?: string          // ISO-8601 UTC
  endedAt?: string            // ISO-8601 UTC
  inferredWorkspace?: string  // [ESTIMATE] common path prefix
  formatVersionHint?: string  // e.g. observed drift signature
  artifacts: ArtifactRef[]
  steps: Step[]
  backgroundTasks: BackgroundTask[]
  warnings: ParseWarning[]    // unknown types, gaps, non-monotonic order, truncations
}

Step {
  id: string                  // `${sessionId}:${seq}`
  seq: number                 // canonical step_index (sorted ascending)
  rawLine: number             // 1-indexed source JSONL line (for debugging)
  kind:
    | "user"
    | "assistant"
    | "tool_result"
    | "system"
    | "checkpoint"
    | "error"
    | "unknown"
  source: "user" | "model" | "system" | "unknown"
  status: "done" | "running" | "failed" | "unknown"
  createdAt?: string          // ISO-8601 UTC
  rawType: string             // preserved verbatim for tolerant parsing
  text?: string               // primary content
  thinking?: ThinkingBlock
  toolCalls: ToolCall[]
  toolResult?: ToolResult
  error?: ErrorInfo
  truncatedFields: string[]
  extra: Record<string, unknown>  // unmapped fields preserved losslessly
}

ThinkingBlock {
  text: string
  truncated: boolean
}

ToolCall {
  id?: string                 // ABSENT in Antigravity JSONL; present in other harnesses
  name: string                // e.g. "view_file", "run_command"
  args: Record<string, unknown>   // normalized native JSON types
  pairedStepSeq?: number      // positional match in Antigravity v1
}

ToolResult {
  callId?: string             // ABSENT in Antigravity JSONL
  pairedCallIndex?: number    // index within preceding assistant step's toolCalls
  category: "file_read" | "file_write" | "dir_list" | "search" | "command" | "generic"
  output: string
  exitCode?: number           // present only on completed command results in aug27+ / dec-style
  isAsync: boolean            // true when status == "RUNNING"
  fileChanges: FileChange[]   // populated from paired ToolCall args (e.g. TargetFile)
  taskLogRef?: string         // path to .system_generated/tasks/task-<seq>.log
}

FileChange {
  path: string
  action: "read" | "write" | "edit" | "list" | "search"
  lineRange?: { start?: number; end?: number }
}

ErrorInfo {
  code?: number | string
  message: string
}

BackgroundTask {
  stepSeq: number             // originating RUN_COMMAND step_index
  logPath?: string            // .system_generated/tasks/task-<stepSeq>.log
  messageId?: string          // .system_generated/messages/<uuid>.json
  messageTitle?: string       // renderDetails.messageTitle
  completedAt?: string        // sub-second timestamp from message JSON
  resultStepSeq?: number      // corresponding SYSTEM_MESSAGE step_index
}

ArtifactRef {
  filename: string            // e.g. "implementation_plan.md"
  summary?: string
  updatedAt?: string
  userFacing?: boolean
  requestFeedback?: boolean
}

ParseWarning {
  code:
    | "UNKNOWN_TYPE"
    | "BAD_JSON_LINE"
    | "STEP_INDEX_GAP"
    | "OUT_OF_ORDER_STEP"
    | "UNPAIRED_TOOL_CALL"
    | "TRUNCATED_CONTENT"
    | "FALLBACK_SHORT_TRANSCRIPT"
    | "STRINGIFIED_ARGS_NORMALIZED"
  message: string
  rawLine?: number
  stepSeq?: number
}
```

## 2. Antigravity → Internal Schema Mapping

| Antigravity `type` | `Step.kind` | `ToolResult.category` | Notes |
| :--- | :--- | :--- | :--- |
| `USER_INPUT` | `"user"` | — | `content` → `Step.text` |
| `PLANNER_RESPONSE` | `"assistant"` | — | `content` → `text`, `thinking` → `ThinkingBlock`, `tool_calls[]` → `ToolCall[]` |
| `VIEW_FILE` | `"tool_result"` | `"file_read"` | Pair with preceding `view_file` call; add `FileChange(action="read")` |
| `CODE_ACTION` | `"tool_result"` | `"file_write"` | Pair with `write_to_file` / `replace_file_content` / `multi_replace_file_content` |
| `LIST_DIRECTORY` | `"tool_result"` | `"dir_list"` | Pair with `list_dir` |
| `GREP_SEARCH` | `"tool_result"` | `"search"` | Pair with `grep_search` |
| `RUN_COMMAND` | `"tool_result"` | `"command"` | Map `exit_code` → `ToolResult.exitCode`; `status=="RUNNING"` → `isAsync=true`, link `task-<seq>.log` |
| `GENERIC` | `"tool_result"` | `"generic"` | Pair with `manage_task` / `schedule` |
| `SYSTEM_MESSAGE` | `"system"` | — | Link to `BackgroundTask` via `.system_generated/messages/*.json` when present |
| `EPHEMERAL_MESSAGE` | `"system"` | — | Preserved with `rawType="EPHEMERAL_MESSAGE"` (`jul-style`) |
| `CONVERSATION_HISTORY` | `"system"` | — | Preserved with `rawType="CONVERSATION_HISTORY"` |
| `KNOWLEDGE_ARTIFACTS` | `"system"` | — | Empty `content` allowed |
| `CHECKPOINT` | `"checkpoint"` | — | `content` → `Step.text` |
| `ERROR_MESSAGE` | `"error"` | — | `error_code` → `ErrorInfo.code`, `error` → `ErrorInfo.message` |
| *(anything else)* | `"unknown"` | — | Emit `UNKNOWN_TYPE` warning; preserve `rawType` and `extra` |
