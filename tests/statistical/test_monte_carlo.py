"""Monte Carlo policy metadata and reproducibility."""

from __future__ import annotations

from datetime import timedelta

from fsrs_exam_optimizer import (
    PolicyComparisonOptions,
    PolicyId,
    compare_policies,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from tests.support import (
    PLAN_START,
    SUBJECT_ID,
    make_review_card,
    make_scenario,
    make_snapshot,
)


def _snapshot():  # type: ignore[no-untyped-def]
    return make_snapshot(
        (
            make_review_card(SUBJECT_ID, stability=2.0),
            make_review_card(
                "44444444-4444-4444-8444-444444444444",
                stability=1.0,
                last_review_at=PLAN_START - timedelta(days=30),
                due_at=PLAN_START + timedelta(days=20),
            ),
        )
    )


def _options() -> PolicyComparisonOptions:
    return PolicyComparisonOptions(
        evaluation_rollouts=2,
        search_rollouts=1,
        search_seed=77,
        evaluation_seed=88,
    )


def test_monte_carlo_metadata_is_explicit(memory_model: FsrsMemoryModel) -> None:
    comparison = compare_policies(
        _snapshot(),
        make_scenario(daily_attempt_cap=5, total_attempt_cap=5),
        options=_options(),
        memory_model=memory_model,
    )
    optimized = comparison.result_for(PolicyId.FULLY_OPTIMIZED)
    assert optimized is not None
    assert optimized.provenance.engine_id == "monte_carlo_v1"
    assert optimized.uncertainty.sample_count == 2
    assert optimized.rollout_recalls is not None
    assert len(optimized.rollout_recalls) == 2
    assert any("best_found" in warning for warning in optimized.warnings)
    assert any("held_out" in warning for warning in optimized.warnings)
    assert comparison.search_rollouts == 1
    assert comparison.evaluation_rollouts == 2
    assert comparison.search_seed == 77
    assert comparison.evaluation_seed == 88


def test_monte_carlo_comparison_is_reproducible(
    memory_model: FsrsMemoryModel,
) -> None:
    scenario = make_scenario(daily_attempt_cap=5, total_attempt_cap=5)
    first = compare_policies(
        _snapshot(), scenario, options=_options(), memory_model=memory_model
    )
    second = compare_policies(
        _snapshot(), scenario, options=_options(), memory_model=memory_model
    )
    assert first.to_dict() == second.to_dict()
