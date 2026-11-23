"""Required policy-comparison edge cases (08_VALIDATION §7)."""

from __future__ import annotations

from datetime import date, timedelta

from fsrs_exam_optimizer import (
    PolicyComparisonOptions,
    PolicyId,
    Rating,
    compare_policies,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from tests.support import (
    PLAN_START,
    SUBJECT_ID,
    FixedGradeModel,
    make_learning_card,
    make_review_card,
    make_scenario,
    make_snapshot,
)

EXTRA_ID = "66666666-6666-4666-8666-666666666666"


def _options(rollouts: int = 2) -> PolicyComparisonOptions:
    return PolicyComparisonOptions(evaluation_rollouts=rollouts, evaluation_seed=5)


def test_no_due_card_under_regular_fsrs_but_optimizer_has_value(
    memory_model: FsrsMemoryModel,
) -> None:
    extra = make_review_card(
        EXTRA_ID,
        stability=2.0,
        last_review_at=PLAN_START - timedelta(days=20),
        due_at=PLAN_START + timedelta(days=30),
    )
    snapshot = make_snapshot((extra,))
    scenario = make_scenario(daily_attempt_cap=10, total_attempt_cap=10)
    comparison = compare_policies(
        snapshot,
        scenario,
        policies=(
            PolicyId.NO_REVIEWS,
            PolicyId.REGULAR_FSRS,
            PolicyId.FULLY_OPTIMIZED,
        ),
        options=_options(),
        memory_model=memory_model,
    )
    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    optimized = comparison.result_for(PolicyId.FULLY_OPTIMIZED)
    assert regular is not None and optimized is not None
    assert regular.attempts_used == 0
    assert optimized.attempts_used > 0
    assert optimized.weighted_recall > regular.weighted_recall


def test_regular_fsrs_saturation_leaves_no_supplement(
    memory_model: FsrsMemoryModel,
) -> None:
    cards = tuple(
        make_review_card(
            f"0000000{index}-0000-4000-8000-00000000000{index}",
            stability=3.0 + index,
            due_at=PLAN_START - timedelta(days=1),
        )
        for index in range(1, 6)
    )
    snapshot = make_snapshot(cards)
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=2)
    comparison = compare_policies(
        snapshot,
        scenario,
        policies=(
            PolicyId.REGULAR_FSRS,
            PolicyId.FSRS_PLUS_OPTIMIZED,
        ),
        options=_options(),
        memory_model=memory_model,
    )
    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    supplemental = comparison.result_for(PolicyId.FSRS_PLUS_OPTIMIZED)
    assert regular is not None and supplemental is not None
    assert regular.attempts_used == 2
    assert supplemental.attempts_used == regular.attempts_used
    assert supplemental.weighted_recall == regular.weighted_recall


def test_relearning_consumes_capacity_and_displaces_cards(
    memory_model: FsrsMemoryModel,
) -> None:
    cards = tuple(
        make_review_card(
            f"0000000{index}-0000-4000-8000-00000000000{index}",
            stability=2.0 + index,
        )
        for index in range(1, 4)
    )
    snapshot = make_snapshot(cards)
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=2)
    comparison = compare_policies(
        snapshot,
        scenario,
        policies=(PolicyId.REGULAR_FSRS, PolicyId.FULLY_OPTIMIZED),
        options=_options(1),
        memory_model=memory_model,
        grade_model=FixedGradeModel(Rating.AGAIN),
    )
    for policy in (PolicyId.REGULAR_FSRS, PolicyId.FULLY_OPTIMIZED):
        result = comparison.result_for(policy)
        assert result is not None
        assert result.attempts_used == 2
        scheduled = {
            action.card_id
            for day in result.daily_schedule
            for action in day.planned_actions
        }
        assert len(scheduled) < len(cards)


def test_all_days_unavailable(memory_model: FsrsMemoryModel) -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario(
        allowed_study_dates=(date(2026, 12, 4),),
        blackout_dates=(),
        daily_attempt_cap=10,
        total_attempt_cap=10,
    )
    comparison = compare_policies(
        snapshot,
        scenario,
        options=_options(1),
        memory_model=memory_model,
    )
    for result in comparison.policy_results:
        assert result.attempts_used == 0
        assert result.weighted_recall == comparison.policy_results[0].weighted_recall
    for value in comparison.comparisons.values():
        assert value is not None
        assert value.difference == 0.0


def test_learning_cards_without_an_ordinary_rsd_estimate(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = make_snapshot((make_learning_card(SUBJECT_ID),))
    comparison = compare_policies(
        snapshot,
        make_scenario(daily_attempt_cap=5, total_attempt_cap=5),
        options=_options(),
        memory_model=memory_model,
    )
    no_reviews = comparison.result_for(PolicyId.NO_REVIEWS)
    assert no_reviews is not None
    assert no_reviews.weighted_recall > 0.0
    assert len(comparison.policy_results) == 4


def test_fallback_grade_model_is_labelled(memory_model: FsrsMemoryModel) -> None:
    comparison = compare_policies(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(),
        options=_options(),
        memory_model=memory_model,
    )
    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    assert regular is not None
    assert regular.provenance.grade_model_id == "fsrs_profile_defaults"
    assert any("uncalibrated" in warning for warning in regular.warnings)
