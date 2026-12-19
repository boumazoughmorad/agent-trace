"""Tests for dec-style token and context analytics (and optional user pricing)."""

from __future__ import annotations

from pathlib import Path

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


def test_token_stats_context_size_jumps_drops_and_pricing(tmp_path: Path) -> None:
    pricing_file = tmp_path / "pricing.toml"
    pricing_file.write_text(
        '[models."demo-model"]\ninput_per_1m = 1.0\noutput_per_1m = 2.0\ncache_read_per_1m = 0.5\n',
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
            Step(
                id="dec:20",
                seq=20,
                raw_line=5,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                model="demo-model",
                usage=TokenUsage(input_tokens=500, output_tokens=10, cache_read_tokens=0),
            ),
        ],
    )

    stats = compute_token_stats(session, pricing=pricing)
    assert stats.available is True
    assert len(stats.turns) == 4
    # context_size = input_tokens + cache_read_tokens [ESTIMATE]
    assert [t.context_size for t in stats.turns] == [1200, 6000, 2500, 500]
    assert stats.total_input_tokens == 8500
    assert stats.total_output_tokens == 360
    assert stats.total_cache_read_tokens == 1700
    assert stats.by_model[0].model == "demo-model"
    assert stats.by_model[0].turns == 4

    assert stats.largest_jumps[0].from_step == 1
    assert stats.largest_jumps[0].to_step == 2
    assert stats.largest_jumps[0].delta_context_tokens == 4800

    assert len(stats.detected_drops) == 2
    confirmed, unexplained = stats.detected_drops
    assert confirmed.from_step == 2
    assert confirmed.to_step == 4
    assert confirmed.delta_context_tokens == -3500
    assert confirmed.has_checkpoint_between is True
    assert confirmed.classification == "compaction_confirmed"

    assert unexplained.from_step == 4
    assert unexplained.to_step == 20
    assert unexplained.delta_context_tokens == -2000
    assert unexplained.has_checkpoint_between is False
    assert unexplained.classification == "unexplained_drop"

    assert stats.estimated_cost_usd is not None


def test_cache_fluctuation_does_not_produce_false_drop() -> None:
    """When input shifts into cache_read while total context stays flat, zero drops occur."""
    session = Session(
        id="cache-shift",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id="c:1",
                seq=1,
                raw_line=1,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                usage=TokenUsage(input_tokens=10000, output_tokens=50, cache_read_tokens=0),
            ),
            Step(
                id="c:2",
                seq=2,
                raw_line=2,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                usage=TokenUsage(input_tokens=1000, output_tokens=50, cache_read_tokens=9000),
            ),
            Step(
                id="c:3",
                seq=3,
                raw_line=3,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                usage=TokenUsage(input_tokens=500, output_tokens=50, cache_read_tokens=9800),
            ),
        ],
    )
    stats = compute_token_stats(session)
    assert [t.context_size for t in stats.turns] == [10000, 10000, 10300]
    assert stats.detected_drops == []


def test_duplicate_seq_pair_ignored_by_drop_detector() -> None:
    """Two assistant records sharing the same seq must not trigger a context drop."""
    session = Session(
        id="dup-seq",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id="d:1",
                seq=1,
                raw_line=1,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                usage=TokenUsage(input_tokens=1000, output_tokens=20, cache_read_tokens=500),
            ),
            Step(
                id="d:1#2",
                seq=1,
                raw_line=2,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                usage=TokenUsage(input_tokens=400, output_tokens=10, cache_read_tokens=0),
            ),
        ],
    )
    stats = compute_token_stats(session)
    assert stats.detected_drops == []


def test_cross_segment_pair_ignored_by_drop_detector() -> None:
    """A drop across a restart boundary (segment 0 -> segment 1) is NOT a context drop."""
    session = Session(
        id="restart-drop",
        harness="antigravity",
        source_path="fake",
        steps=[
            Step(
                id="r:2",
                seq=2,
                segment=0,
                raw_line=1,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                usage=TokenUsage(input_tokens=5000, output_tokens=50, cache_read_tokens=1000),
            ),
            Step(
                id="r:1#2",
                seq=1,
                segment=1,
                raw_line=2,
                kind="assistant",
                source="model",
                status="done",
                raw_type="PLANNER_RESPONSE",
                usage=TokenUsage(input_tokens=500, output_tokens=10, cache_read_tokens=0),
            ),
        ],
    )
    stats = compute_token_stats(session)
    assert stats.detected_drops == []
