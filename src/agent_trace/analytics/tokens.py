"""Token usage and context growth analytics (dec-style transcripts only).

IMPORTANT: Whether Antigravity's ``input_tokens`` includes ``cache_read_tokens``
is **unverified**. All raw counters are exposed verbatim.

``context_size`` **[ESTIMATE]** is computed as ``input_tokens + cache_read_tokens``
under the explicit assumption that the two counters are disjoint (suggested by
``session-d-brain`` where ``cache_read_tokens`` is ~9x ``input_tokens``, still unverified).
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from agent_trace.schema import Session

DropClassification = Literal["compaction_confirmed", "unexplained_drop"]


class ModelPricing(BaseModel):
    """User-supplied pricing in USD per 1,000,000 tokens."""

    input_per_1m: float = 0.0
    output_per_1m: float = 0.0
    cache_read_per_1m: float = 0.0


class TokenTurn(BaseModel):
    """Per-assistant-turn raw token counts plus [ESTIMATE] ``context_size``."""

    seq: int
    segment: int = 0
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    context_size: int = 0


class ModelTokenTotal(BaseModel):
    """Summed raw token usage per model name."""

    model: str
    turns: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    estimated_cost_usd: float | None = None


class ContextChange(BaseModel):
    """Jump or drop in ``context_size`` between consecutive assistant turns [ESTIMATE]."""

    from_step: int
    to_step: int
    delta_context_tokens: int
    has_checkpoint_between: bool = False
    classification: DropClassification | None = None


class TokenStats(BaseModel):
    """Session-level token and context-growth analytics."""

    available: bool = False
    note: str | None = None
    checkpoint_window_steps: int = 3
    turns: list[TokenTurn] = Field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cache_read_tokens: int = 0
    by_model: list[ModelTokenTotal] = Field(default_factory=list)
    largest_jumps: list[ContextChange] = Field(default_factory=list)
    detected_drops: list[ContextChange] = Field(default_factory=list)
    estimated_tokens_per_tool_call: float | None = None
    estimated_cost_usd: float | None = None
    pricing_note: str | None = None


def load_pricing_toml(path: Path) -> dict[str, ModelPricing]:
    """Load user-supplied model pricing from a TOML file (never hard-coded)."""
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    models_table = raw.get("models")
    if not isinstance(models_table, dict):
        return {}
    result: dict[str, ModelPricing] = {}
    for model_name, cfg in models_table.items():
        if not isinstance(model_name, str) or not isinstance(cfg, dict):
            continue
        result[model_name] = ModelPricing(
            input_per_1m=float(cfg.get("input_per_1m", 0.0)),
            output_per_1m=float(cfg.get("output_per_1m", 0.0)),
            cache_read_per_1m=float(cfg.get("cache_read_per_1m", 0.0)),
        )
    return result


def compute_token_stats(
    session: Session,
    *,
    pricing: dict[str, ModelPricing] | None = None,
    top_jumps: int = 5,
    drop_min_delta: int = 100,
    checkpoint_window_steps: int = 3,
) -> TokenStats:
    """Compute token usage and context curve analytics for dec-style sessions.

    - ``context_size`` **[ESTIMATE]**: ``input_tokens + cache_read_tokens``
      (assumes counters are disjoint — suggested by data, unverified).
    - ``detected_drops`` **[ESTIMATE]**: negative ``context_size`` deltas of at least
      ``drop_min_delta`` between consecutive turns. Classified as ``compaction_confirmed``
      when a ``CHECKPOINT`` step falls within ``[from_step - checkpoint_window_steps,
      to_step + checkpoint_window_steps]`` (default window ``3``), otherwise
      ``unexplained_drop``.
    - ``estimated_tokens_per_tool_call`` **[ESTIMATE]**:
      ``(total_input_tokens + total_output_tokens) / total_tool_calls``.
    - ``estimated_cost_usd`` **[ESTIMATE]**: computed ONLY when ``pricing`` is supplied
      by the user, treating input/output/cache_read as independent raw counts.
    """
    turns: list[TokenTurn] = []
    checkpoint_seqs: list[int] = []
    total_tool_calls = 0

    for step in session.steps:
        if step.kind == "checkpoint":
            checkpoint_seqs.append(step.seq)
        if step.kind == "assistant":
            total_tool_calls += len(step.tool_calls)
            if step.usage is not None:
                in_tok = step.usage.input_tokens or 0
                out_tok = step.usage.output_tokens or 0
                cache_tok = step.usage.cache_read_tokens or 0
                turns.append(
                    TokenTurn(
                        seq=step.seq,
                        segment=step.segment,
                        model=step.model,
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        cache_read_tokens=cache_tok,
                        context_size=in_tok + cache_tok,
                    )
                )

    if not turns:
        return TokenStats(
            available=False,
            note="not available in this format",
            checkpoint_window_steps=checkpoint_window_steps,
        )

    by_model_map: dict[str, ModelTokenTotal] = {}
    total_in = 0
    total_out = 0
    total_cache = 0
    for turn in turns:
        total_in += turn.input_tokens
        total_out += turn.output_tokens
        total_cache += turn.cache_read_tokens
        key = turn.model or "<unknown>"
        bucket = by_model_map.get(key)
        if bucket is None:
            bucket = ModelTokenTotal(model=key)
            by_model_map[key] = bucket
        bucket.turns += 1
        bucket.input_tokens += turn.input_tokens
        bucket.output_tokens += turn.output_tokens
        bucket.cache_read_tokens += turn.cache_read_tokens

    total_cost: float | None = None
    pricing_note: str | None = None
    if pricing is not None:
        running = 0.0
        matched_any = False
        for key, bucket in by_model_map.items():
            rate = pricing.get(key)
            if rate is not None:
                matched_any = True
                cost = (
                    (bucket.input_tokens / 1_000_000.0) * rate.input_per_1m
                    + (bucket.output_tokens / 1_000_000.0) * rate.output_per_1m
                    + (bucket.cache_read_tokens / 1_000_000.0) * rate.cache_read_per_1m
                )
                bucket.estimated_cost_usd = round(cost, 6)
                running += cost
        if matched_any:
            total_cost = round(running, 6)
            pricing_note = (
                "[ESTIMATE] from user pricing file; treats input/output/cache_read as independent"
            )
        else:
            pricing_note = "no matching model found in pricing file"

    jumps: list[ContextChange] = []
    drops: list[ContextChange] = []
    used_checkpoints: set[int] = set()
    for prev, curr in zip(turns, turns[1:], strict=False):
        if prev.segment != curr.segment or prev.seq == curr.seq:
            continue
        delta = curr.context_size - prev.context_size
        has_cp_between = any(prev.seq < cp < curr.seq for cp in checkpoint_seqs)
        matching_cps = [
            cp
            for cp in checkpoint_seqs
            if cp not in used_checkpoints
            and prev.seq - checkpoint_window_steps <= cp <= curr.seq + checkpoint_window_steps
        ]
        if delta > 0:
            jumps.append(
                ContextChange(
                    from_step=prev.seq,
                    to_step=curr.seq,
                    delta_context_tokens=delta,
                    has_checkpoint_between=has_cp_between,
                )
            )
        elif delta <= -drop_min_delta:
            if matching_cps:
                used_checkpoints.update(matching_cps)
            drops.append(
                ContextChange(
                    from_step=prev.seq,
                    to_step=curr.seq,
                    delta_context_tokens=delta,
                    has_checkpoint_between=has_cp_between,
                    classification="compaction_confirmed" if matching_cps else "unexplained_drop",
                )
            )

    jumps.sort(key=lambda c: (-c.delta_context_tokens, c.from_step))

    tok_per_call: float | None = None
    if total_tool_calls > 0:
        tok_per_call = (total_in + total_out) / total_tool_calls

    return TokenStats(
        available=True,
        note=(
            "raw counts; context_size = input_tokens + cache_read_tokens [ESTIMATE, "
            "disjointness unverified]"
        ),
        checkpoint_window_steps=checkpoint_window_steps,
        turns=turns,
        total_input_tokens=total_in,
        total_output_tokens=total_out,
        total_cache_read_tokens=total_cache,
        by_model=[by_model_map[k] for k in sorted(by_model_map)],
        largest_jumps=jumps[:top_jumps],
        detected_drops=drops,
        estimated_tokens_per_tool_call=tok_per_call,
        estimated_cost_usd=total_cost,
        pricing_note=pricing_note,
    )
