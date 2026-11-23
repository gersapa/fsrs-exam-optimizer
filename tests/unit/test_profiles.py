"""Published compute profiles (ADR-0018)."""

from __future__ import annotations

import pytest

from fsrs_exam_optimizer import (
    BATCH_COMPUTE_PROFILE,
    INTERACTIVE_COMPUTE_PROFILE,
    ComputeProfile,
    PolicyId,
    compare_policies,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from tests.support import SUBJECT_ID, make_review_card, make_scenario, make_snapshot


def test_batch_profile_matches_the_gate_1b_shape() -> None:
    options = BATCH_COMPUTE_PROFILE.comparison_options(evaluation_seed=7)
    assert options.evaluation_rollouts == 5
    assert options.search_rollouts == 1
    assert options.evaluation_seed == 7
    assert options.work_unit_budget is None
    assert options.deadline_seconds is None
    assert options.pairing == "paired_index"


def test_interactive_profile_sets_both_ceilings() -> None:
    options = INTERACTIVE_COMPUTE_PROFILE.comparison_options()
    assert options.evaluation_rollouts == 1
    assert options.search_rollouts == 1
    assert options.work_unit_budget == 500
    assert options.deadline_seconds == 30.0


def test_optimizer_options_carry_the_profile() -> None:
    batch = BATCH_COMPUTE_PROFILE.optimizer_options(seed=3)
    assert batch.seed == 3
    assert batch.evaluation_rollouts == 5
    assert batch.work_unit_budget is None
    interactive = INTERACTIVE_COMPUTE_PROFILE.optimizer_options(
        search_seed=4, evaluation_seed=5
    )
    assert interactive.search_seed == 4
    assert interactive.evaluation_seed == 5
    assert interactive.work_unit_budget == 500
    assert interactive.deadline_seconds == 30.0


def test_profile_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        ComputeProfile("batch", 0, 1, None, None, "bad")
    with pytest.raises(ValueError):
        ComputeProfile("interactive", 1, 1, 0, None, "bad")
    with pytest.raises(ValueError):
        ComputeProfile("interactive", 1, 1, None, 0.0, "bad")


def test_interactive_profile_runs_a_small_comparison(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    comparison = compare_policies(
        snapshot,
        make_scenario(),
        options=INTERACTIVE_COMPUTE_PROFILE.comparison_options(),
        memory_model=memory_model,
    )
    assert comparison.evaluation_rollouts == 1
    assert comparison.search_rollouts == 1
    assert {result.policy for result in comparison.policy_results} == {
        PolicyId.NO_REVIEWS,
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    }
    assert comparison.fuzz_preview is False
