"""Statistical shape of a four-policy paired comparison.

These tests validate the reported uncertainty products and pairing metadata,
not any claim that a policy is superior.
"""

from __future__ import annotations

from datetime import timedelta

from fsrs_exam_optimizer import (
    COMPARISON_NAMES,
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
            make_review_card(SUBJECT_ID, stability=5.0),
            make_review_card(
                "44444444-4444-4444-8444-444444444444",
                stability=1.0,
                last_review_at=PLAN_START - timedelta(days=10),
            ),
        )
    )


def _comparison(memory_model: FsrsMemoryModel, pairing: str = "paired_index"):
    scenario = make_scenario(daily_attempt_cap=3, total_attempt_cap=6)
    options = PolicyComparisonOptions(
        evaluation_rollouts=3,
        evaluation_seed=17,
        pairing=pairing,  # type: ignore[arg-type]
    )
    return compare_policies(
        _snapshot(),
        scenario,
        options=options,
        memory_model=memory_model,
    )


def test_four_policy_pairing_metadata(memory_model: FsrsMemoryModel) -> None:
    comparison = _comparison(memory_model)
    assert comparison.policies == (
        PolicyId.NO_REVIEWS,
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    )
    no_reviews = comparison.result_for(PolicyId.NO_REVIEWS)
    assert no_reviews is not None
    assert no_reviews.uncertainty.method == "none"
    assert no_reviews.uncertainty.sample_count == 0

    for policy in (
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    ):
        result = comparison.result_for(policy)
        assert result is not None
        assert result.uncertainty.sample_count == 3
        assert result.uncertainty.standard_error is not None
        assert result.rollout_recalls is not None
        assert len(result.rollout_recalls) == 3

    for name in COMPARISON_NAMES:
        value = comparison.comparisons[name]
        assert value is not None
        assert value.uncertainty.standard_error is not None
        assert value.uncertainty.ci_low is not None
        assert value.uncertainty.ci_high is not None
        assert value.uncertainty.ci_low <= value.difference <= value.uncertainty.ci_high


def test_primary_denominator_is_regular_fsrs(memory_model: FsrsMemoryModel) -> None:
    comparison = _comparison(memory_model)
    primary = comparison.comparisons["optimized_vs_regular"]
    assert primary is not None
    assert primary.denominator is PolicyId.REGULAR_FSRS
    assert primary.left is PolicyId.REGULAR_FSRS
    assert primary.right is PolicyId.FULLY_OPTIMIZED


def test_independent_pairing_is_labelled(memory_model: FsrsMemoryModel) -> None:
    comparison = _comparison(memory_model, pairing="independent")
    primary = comparison.comparisons["optimized_vs_regular"]
    assert primary is not None
    assert primary.uncertainty.method == "independent"
    assert primary.uncertainty.paired is False


def test_same_seed_reproduces_the_comparison(memory_model: FsrsMemoryModel) -> None:
    first = _comparison(memory_model)
    second = _comparison(memory_model)
    assert first.to_dict() == second.to_dict()
