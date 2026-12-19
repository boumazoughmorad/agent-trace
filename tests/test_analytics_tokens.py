"""Tests for dec-style token and context analytics (and optional user pricing)."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_trace.analytics.tokens import compute_token_stats, load_pricing_toml
from agent_trace.schema import Session, Step, TokenUsage, ToolCall


def test_token_stats_unavailable_for_old_formats() -> None:
    session = Session(
        id="old",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id="old:0",
                seq=0,
                raw_line=1,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
            )
        ],
    )
    stats = compute_token_stats(session)
    assert stats.available is False
    assert stats.note == "not available in this format"
    assert stats.turns == []
    assert stats.estimated_cost_usd is None


def test_token_stats_series_jumps_drops_checkpoint_and_pricing(tmp_path: Path) -> None:
    pricing_file = tmp_path / "pricing.toml"
    pricing_file.write_text(
        '[models."demo-model"]\n'
        "input_per_1m = 1.0\n"
        "output_per_1m = 2.0\n"
        "cache_read_per_1m = 0.5\n",
        encoding="utf-8",
    )
    pricing = load_pricing_toml(pricing_file)

    session = Session(
        id="dec",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id="dec:1",
                seq=1,
                raw_line=1,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                model="demo-model",
                usage=TokenUsage(input_tokens=1000, output_tokens=100, cache_read_tokens=200),
                tool_calls=[ToolCall(name="read_file", args={})],
            ),
            Step(
                id="dec:2",
                seq=2,
                raw_line=2,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                model="demo-model",
                usage=TokenUsage(input_tokens=5000, output_tokens=200, cache_read_tokens=1000),
                tool_calls=[
                    ToolCall(name="edit_file", args={}),
                    ToolCall(name="run_command", args={}),
                ],
            ),
            Step(
                id="dec:3",
                seq=3,
                raw_line=3,
                kind="checkpoint",
                source="system",
                status="done",
                raw_type="CHECKPOINT",
                text="compacted",
            ),
            Step(
                id="dec:4",
                seq=4,
                raw_line=4,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                model="demo-model",
                usage=TokenUsage(input_tokens=2000, output_tokens=50, cache_read_tokens=500),
            ),
        ],
    )

    stats = compute_token_stats(session, pricing=pricing)
    assert stats.available is True
    assert len(stats.turns) == 3
    assert stats.total_input_tokens == 8000
    assert stats.total_output_tokens == 350
    assert stats.total_cache_read_tokens == 1700
    assert stats.by_model[0].model == "demo-model"
    assert stats.by_model[0].turns == 3

    assert stats.largest_jumps[0].from_step == 1
    assert stats.largest_jumps[0].to_step == 2
    assert stats.largest_jumps[0].delta_input_tokens == 4000

    assert len(stats.detected_drops) == 1
    assert stats.detected_drops[0].from_step == 2
    assert stats.detected_drops[0].to_step == 4
    assert stats.detected_drops[0].delta_input_tokens == -3000
    assert stats.detected_drops[0].has_checkpoint_between is True

    # (8000 + 350) / 3 tool calls = 2783.33...
    assert stats.estimated_tokens_per_tool_call == pytest.approx((8000 + 350) / 3, rel=1e-4)
    # Cost: 8000/1e6 * 1.0 + 350/1e6 * 2.0 + 1700/1e6 * 0.5 = 0.008 + 0.0007 + 0.00085
    assert stats.estimated_cost_usd == pytest.approx(0.00955, rel=1e-6)
