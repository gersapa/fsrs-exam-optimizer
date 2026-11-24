"""Gate 1: the offline 25k-card, 10-day exam benchmark.

Synthetic only. 25,000 REVIEW cards, an exam 12 days out, 10 allowed study days
with the final two blacked out, 500 attempts/day, no new cards, equal weights.
The test checks feasibility, provenance, determinism of inputs, and zero writes;
it is marked ``slow`` and is part of the release gate, not the per-slice gate.
"""

from __future__ import annotations

import time
import tracemalloc
from pathlib import Path
from uuid import UUID

import pytest

from fsrs_exam_optimizer import (
    ExamScenario,
    MemorySnapshot,
    OptimizerOptions,
    no_extra_reviews,
    optimize_schedule,
)
from tests.support import (
    ALLOWED_DATES,
    BLACKOUT_DATES,
    SUBJECT_ID,
    make_review_card,
    make_scenario,
    make_snapshot,
)

CARD_COUNT = 25_000
TOTAL_ATTEMPTS = 5_000
DAILY_ATTEMPTS = 500
SEED = 20261122


def benchmark_snapshot() -> MemorySnapshot:
    cards = tuple(
        make_review_card(
            str(UUID(int=index + 1)),
            stability=2.0 + (index % 25),
            difficulty=3.0 + (index % 50) / 10.0,
            deck_id=f"deck-{index % 10}",
            tags=("benchmark",),
        )
        for index in range(CARD_COUNT)
    )
    return make_snapshot(
        cards,
        snapshot_id="synthetic-25k-10day",
        source_fingerprint="synthetic-25k-source-not-real",
    )


def benchmark_scenario() -> ExamScenario:
    return make_scenario(
        scenario_id="benchmark-25k-10day",
        daily_attempt_cap=DAILY_ATTEMPTS,
        total_attempt_cap=TOTAL_ATTEMPTS,
        optimizer=OptimizerOptions(seed=SEED),
    )


@pytest.mark.slow
def test_25k_10day_benchmark_runs_offline_with_provenance(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot = benchmark_snapshot()
    scenario = benchmark_scenario()
    assert len(snapshot.cards) == CARD_COUNT
    assert len(ALLOWED_DATES) == 10
    fingerprint_before = snapshot.fingerprint()

    workdir = tmp_path / "run"
    workdir.mkdir()
    monkeypatch.chdir(workdir)

    started = time.perf_counter()
    baseline = no_extra_reviews(snapshot, scenario)
    result = optimize_schedule(snapshot, scenario)
    elapsed = time.perf_counter() - started
    print(f"\nGate 1 25k benchmark: baseline+greedy in {elapsed:.1f}s")

    # Zero writes and immutable inputs.
    assert list(workdir.iterdir()) == []
    assert snapshot.fingerprint() == fingerprint_before

    # Feasibility: 10 allowed days, 500/day, 5000 total, no blackouts.
    assert result.status.value == "feasible"
    assert len(result.daily_plan) == 10
    total = 0
    for day in result.daily_plan:
        assert day.study_date in ALLOWED_DATES
        assert day.study_date not in BLACKOUT_DATES
        assert day.expected_attempts == len(day.planned_actions)
        assert day.expected_attempts <= DAILY_ATTEMPTS
        assert day.remaining_budget is not None and day.remaining_budget >= 0
        total += day.expected_attempts
    assert total == TOTAL_ATTEMPTS
    assert result.diagnostics["planned_attempts"] == TOTAL_ATTEMPTS

    # Provenance.
    assert result.engine_id == "greedy_v2"
    assert result.engine_version == "0.2.0"
    assert result.memory_model_id == "fsrs_core"
    assert result.memory_model_version == "0.4.1"
    assert result.seed == SEED
    assert result.snapshot_fingerprint == fingerprint_before
    assert result.scenario_id == scenario.scenario_id
    assert result.exam_at == scenario.exam_at
    preset = next(iter(snapshot.presets.values()))
    assert result.diagnostics["preset_parameter_hashes"] == {
        preset.preset_id: preset.parameter_hash
    }

    # Baseline and objective.
    assert baseline.baseline == "no_extra_reviews"
    assert baseline.snapshot_fingerprint == fingerprint_before
    assert baseline.eligible_cards == CARD_COUNT
    assert result.predictions.eligible_cards == CARD_COUNT
    assert result.predictions.optimized_weighted_recall >= (
        result.predictions.no_extra_review_weighted_recall
    )
    assert result.predictions.delta_weighted_recall > 0.0
    assert result.predictions.cards_not_selected == CARD_COUNT - TOTAL_ATTEMPTS

    # The gate budget is a generous guard against pathological regressions.
    assert elapsed < 180.0


@pytest.mark.slow
def test_25k_benchmark_memory_envelope() -> None:
    """Measure the Python allocation peak for the 25k workload.

    ``tracemalloc`` sees Python allocations only; native Rust memory is outside
    its view. The ceiling is a pathological-regression guard, not a promise.
    """
    snapshot = benchmark_snapshot()
    scenario = benchmark_scenario()
    tracemalloc.start()
    try:
        no_extra_reviews(snapshot, scenario)
        optimize_schedule(snapshot, scenario)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    peak_mib = peak / (1024 * 1024)
    print(f"\nGate 1 25k memory: peak Python allocation {peak_mib:.1f} MiB")
    assert peak_mib < 4096.0


@pytest.mark.slow
def test_benchmark_snapshot_is_deterministic() -> None:
    first = benchmark_snapshot()
    second = benchmark_snapshot()
    assert first.fingerprint() == second.fingerprint()
    assert first.cards[0].card_id == second.cards[0].card_id
    assert first.subject_id == SUBJECT_ID
