"""GATE-1B: four-policy 25k/10-day benchmark.

Two synthetic fixtures:
- staggered-due 25k: 3,000 cards due inside the horizon, the rest after the exam,
  leaving residual capacity for Policy C;
- legacy all-due 25k: all cards due on day five, saturating B/C/D capacity.

Five paired evaluation rollouts are declared for the primary run. This is a
pilot compute budget pending ADR-0018; the evidence records it explicitly.
"""

from __future__ import annotations

import time
import tracemalloc
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest

from fsrs_exam_optimizer import (
    COMPARISON_NAMES,
    MemorySnapshot,
    PolicyComparison,
    PolicyComparisonOptions,
    PolicyId,
    ScheduleStatus,
    compare_policies,
)
from tests.support import (
    ALLOWED_DATES,
    PLAN_START,
    make_review_card,
    make_scenario,
    make_snapshot,
)

CARD_COUNT = 25_000
ROLLOUTS = 5
SEED = 20261122


def _snapshot(due_for_index) -> MemorySnapshot:
    cards = tuple(
        make_review_card(
            str(UUID(int=index + 1)),
            stability=2.0 + (index % 25),
            difficulty=3.0 + (index % 50) / 10.0,
            due_at=due_for_index(index),
        )
        for index in range(CARD_COUNT)
    )
    return make_snapshot(
        cards,
        snapshot_id="gate-1b-25k",
        source_fingerprint="gate-1b-synthetic-not-real",
    )


def staggered_snapshot() -> MemorySnapshot:
    def due(index: int):  # type: ignore[no-untyped-def]
        if index < 3_000:
            return PLAN_START + timedelta(days=index % 10)
        return PLAN_START + timedelta(days=20 + (index % 10))

    return _snapshot(due)


def legacy_snapshot() -> MemorySnapshot:
    return _snapshot(lambda _index: PLAN_START + timedelta(days=5))


def benchmark_scenario():  # type: ignore[no-untyped-def]
    return make_scenario(
        scenario_id="gate-1b-25k-10day",
        daily_attempt_cap=500,
        total_attempt_cap=5_000,
    )


def _options(rollouts: int, search_rollouts: int = 1) -> PolicyComparisonOptions:
    return PolicyComparisonOptions(
        evaluation_rollouts=rollouts,
        search_rollouts=search_rollouts,
        evaluation_seed=SEED,
        search_seed=SEED + 1,
        pairing="paired_index",
    )


def _assert_common(
    comparison: PolicyComparison,
    snapshot: MemorySnapshot,
) -> None:
    assert comparison.policies == (
        PolicyId.NO_REVIEWS,
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    )
    assert all(
        comparison.comparisons[name] is not None for name in COMPARISON_NAMES
    )
    assert comparison.primary_comparison == "optimized_vs_regular"
    assert comparison.snapshot_fingerprint == snapshot.fingerprint()
    assert comparison.search_seed == SEED + 1
    assert comparison.evaluation_seed == SEED
    for result in comparison.policy_results:
        assert result.status is ScheduleStatus.FEASIBLE
        assert result.attempts_allowed == 5_000
        assert result.attempts_used <= 5_000
        assert all(count <= 500 for count in result.attempts_by_day.values())
        assert all(day in ALLOWED_DATES for day in result.attempts_by_day)
    no_reviews = comparison.result_for(PolicyId.NO_REVIEWS)
    assert no_reviews is not None
    assert no_reviews.attempts_used == 0
    primary = comparison.comparisons["optimized_vs_regular"]
    assert primary is not None
    assert primary.denominator is PolicyId.REGULAR_FSRS


def _report(label: str, comparison: PolicyComparison, elapsed: float) -> None:
    print(f"\n{label}: {elapsed:.1f}s")
    for result in comparison.policy_results:
        print(
            f"  {result.policy.value:20s} recall={result.weighted_recall:9.2f} "
            f"attempts={result.attempts_used:5d} "
            f"se={result.uncertainty.standard_error}"
        )
    for name, value in comparison.comparisons.items():
        assert value is not None
        print(
            f"  {name:28s} delta={value.difference:8.2f} "
            f"ci=[{value.uncertainty.ci_low}, {value.uncertainty.ci_high}]"
        )


@pytest.mark.gate1b
def test_gate_1b_staggered_25k(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot = staggered_snapshot()
    fingerprint = snapshot.fingerprint()
    scenario = benchmark_scenario()
    workdir = tmp_path / "run"
    workdir.mkdir()
    monkeypatch.chdir(workdir)

    started = time.perf_counter()
    comparison = compare_policies(
        snapshot,
        scenario,
        options=_options(ROLLOUTS),
    )
    elapsed = time.perf_counter() - started
    _report("GATE-1B staggered-due 25k", comparison, elapsed)
    _assert_common(comparison, snapshot)

    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    supplemental = comparison.result_for(PolicyId.FSRS_PLUS_OPTIMIZED)
    optimized = comparison.result_for(PolicyId.FULLY_OPTIMIZED)
    assert regular is not None
    assert supplemental is not None
    assert optimized is not None
    assert supplemental.attempts_used >= regular.attempts_used
    assert regular.attempts_used > 0
    assert optimized.attempts_used > 0
    for policy in (
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    ):
        result = comparison.result_for(policy)
        assert result is not None
        assert result.uncertainty.sample_count == ROLLOUTS
        assert result.uncertainty.standard_error is not None
        assert result.rollout_recalls is not None
        assert len(result.rollout_recalls) == ROLLOUTS

    assert list(workdir.iterdir()) == []
    assert snapshot.fingerprint() == fingerprint
    # Pathological-regression guard after the expected-value greedy engine
    # (ADR-0041); not a performance target. See ADR-0042.
    assert elapsed < 900.0


@pytest.mark.gate1b
def test_gate_1b_memory_envelope() -> None:
    """One-rollout four-policy memory proxy for the 25k GATE-1B workload.

    ``tracemalloc`` sees Python allocations only; native Rust memory is outside
    its view. One rollout keeps the measurement affordable; the snapshot and
    per-policy state dominate the allocation peak.
    """
    snapshot = staggered_snapshot()
    scenario = benchmark_scenario()
    tracemalloc.start()
    try:
        comparison = compare_policies(
            snapshot, scenario, options=_options(1)
        )
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    peak_mib = peak / (1024 * 1024)
    print(f"\nGATE-1B memory: peak Python allocation {peak_mib:.1f} MiB (1 rollout)")
    _assert_common(comparison, snapshot)
    assert peak_mib < 4096.0


@pytest.mark.gate1b
def test_gate_1b_legacy_all_due_25k(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    snapshot = legacy_snapshot()
    fingerprint = snapshot.fingerprint()
    scenario = benchmark_scenario()
    started = time.perf_counter()
    comparison = compare_policies(
        snapshot,
        scenario,
        options=_options(1),
    )
    elapsed = time.perf_counter() - started
    _report("GATE-1B legacy all-due 25k (1 rollout)", comparison, elapsed)
    _assert_common(comparison, snapshot)

    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    supplemental = comparison.result_for(PolicyId.FSRS_PLUS_OPTIMIZED)
    optimized = comparison.result_for(PolicyId.FULLY_OPTIMIZED)
    assert regular is not None
    assert supplemental is not None
    assert optimized is not None
    assert 0 < regular.attempts_used <= 5_000
    assert supplemental.attempts_used >= regular.attempts_used
    assert optimized.attempts_used > 0
    assert snapshot.fingerprint() == fingerprint
    # Pathological-regression guard after the expected-value greedy engine
    # (ADR-0041); not a performance target. See ADR-0042.
    assert elapsed < 360.0
