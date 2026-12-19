"""Harness-agnostic Pydantic v2 models for agent-trace."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

StepKind = Literal[
    "user",
    "assistant",
    "tool_result",
    "system",
    "checkpoint",
    "error",
    "unknown",
]

StepSource = Literal["user", "model", "system", "unknown"]

StepStatus = Literal["done", "running", "failed", "unknown"]

ToolCategory = Literal[
    "file_read",
    "file_write",
    "dir_list",
    "search",
    "command",
    "generic",
]

FileAction = Literal["read", "write", "edit", "list", "search"]

WarningCode = Literal[
    "UNKNOWN_TYPE",
    "BAD_JSON_LINE",
    "STEP_INDEX_GAP",
    "OUT_OF_ORDER_STEP",
    "STEP_INDEX_RESTART",
    "DUPLICATE_STEP_INDEX",
    "UNPAIRED_TOOL_CALL",
    "TRUNCATED_CONTENT",
    "FALLBACK_SHORT_TRANSCRIPT",
    "STRINGIFIED_ARGS_NORMALIZED",
]


class LineRange(BaseModel):
    """Inclusive 1-indexed line range inside a file."""

    start: int | None = None
    end: int | None = None


class FileChange(BaseModel):
    """A file or directory operation inferred from a tool call."""

    path: str
    action: FileAction
    line_range: LineRange | None = None


class ErrorInfo(BaseModel):
    """Structured error details attached to an error step."""

    code: int | str | None = None
    message: str


class ThinkingBlock(BaseModel):
    """Reasoning/thinking text emitted by a model step."""

    text: str
    truncated: bool = False


class TokenUsage(BaseModel):
    """Raw token counts emitted by a model step (units as reported by harness).

    Note: Whether ``input_tokens`` includes ``cache_read_tokens`` is unverified
    for Antigravity dec-style transcripts; raw values are stored unmodified.
    """

    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_read_tokens: int | None = None


class ToolCall(BaseModel):
    """Tool invocation requested by an assistant step."""

    id: str | None = None
    name: str
    args: dict[str, Any] = Field(default_factory=dict)
    paired_step_seq: int | None = None


class ToolResult(BaseModel):
    """Output of a tool invocation."""

    call_id: str | None = None
    paired_call_index: int | None = None
    category: ToolCategory = "generic"
    output: str = ""
    exit_code: int | None = None
    is_async: bool = False
    file_changes: list[FileChange] = Field(default_factory=list)
    task_log_ref: str | None = None
    full_output_from: str | None = None


class BackgroundTask(BaseModel):
    """Correlation record for an asynchronous background command."""

    step_seq: int
    log_path: str | None = None
    message_id: str | None = None
    message_title: str | None = None
    completed_at: str | None = None
    result_step_seq: int | None = None


class ArtifactRef(BaseModel):
    """Metadata reference for a session artifact file."""

    filename: str
    summary: str | None = None
    updated_at: str | None = None
    user_facing: bool | None = None
    request_feedback: bool | None = None


class ParseWarning(BaseModel):
    """Non-fatal issue detected while parsing a session."""

    code: WarningCode
    message: str
    raw_line: int | None = None
    step_seq: int | None = None


class Step(BaseModel):
    """Normalized single step in a session transcript."""

    id: str
    seq: int
    segment: int = 0
    raw_line: int
    kind: StepKind
    source: StepSource
    status: StepStatus
    created_at: str | None = None
    raw_type: str
    text: str | None = None
    thinking: ThinkingBlock | None = None
    model: str | None = None
    usage: TokenUsage | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_result: ToolResult | None = None
    error: ErrorInfo | None = None
    truncated_fields: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)


class Session(BaseModel):
    """Normalized coding-agent session transcript."""

    id: str
    harness: str
    data_variant: str | None = None
    source_path: str
    started_at: str | None = None
    ended_at: str | None = None
    inferred_workspace: str | None = None
    format_version_hint: str | None = None
    artifacts: list[ArtifactRef] = Field(default_factory=list)
    steps: list[Step] = Field(default_factory=list)
    background_tasks: list[BackgroundTask] = Field(default_factory=list)
    warnings: list[ParseWarning] = Field(default_factory=list)
