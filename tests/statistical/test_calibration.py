"""Synthetic recovery and held-out calibration metrics."""

from __future__ import annotations

import math
import random
from datetime import timedelta

import pytest

from fsrs_exam_optimizer import (
    CalibrationLabel,
    CardState,
    FittedGradeModel,
    PolicyComparisonOptions,
    PolicyId,
    Rating,
    ReviewObservation,
    calibrate_grade_model,
    compare_policies,
)
from tests.support import PLAN_START

RATINGS = (Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY)
KNOWN = {
    ("REVIEW", None): (0.20, 0.20, 0.50, 0.10),
    ("LEARNING", 0): (0.30, 0.10, 0.50, 0.10),
    ("LEARNING", 1): (0.05, 0.45, 0.45, 0.05),
    ("RELEARNING", 0): (0.25, 0.15, 0.50, 0.10),
}


def _observations(count: int = 3_000, seed: int = 7) -> tuple[ReviewObservation, ...]:
    rng = random.Random(seed)
    base = PLAN_START - timedelta(days=120)
    observations: list[ReviewObservation] = []
    for index in range(count):
        slot = index % 10
        if slot < 6:
            state, step = CardState.REVIEW, None
        elif slot < 8:
            state, step = CardState.LEARNING, 0
        elif slot == 8:
            state, step = CardState.LEARNING, 1
        else:
            state, step = CardState.RELEARNING, 0
        weights = KNOWN[(state.name, step)]
        rating = rng.choices(RATINGS, weights=weights, k=1)[0]
        review_time = base + timedelta(minutes=index)
        observations.append(
            ReviewObservation(
                card_id=f"card-{index:05d}",
                review_time=review_time,
                study_day=review_time.date(),
                rating=rating,
                state_before=state,
                state_after=state,
                step_before=step,
                step_after=step,
            )
        )
    return tuple(observations)


def test_synthetic_probabilities_are_recovered() -> None:
    model, report = calibrate_grade_model(_observations(), prior_strength=5.0)
    assert report.label is CalibrationLabel.SYNTHETIC
    assert report.personalized is False
    assert report.source == "synthetic"
    for (state_name, step), expected in KNOWN.items():
        state = CardState[state_name]
        probabilities = model.probabilities_for(state, step)
        assert [probabilities[rating] for rating in RATINGS] == pytest.approx(
            expected, abs=0.05
        )


def test_held_out_metrics_are_finite_and_bins_cover_the_test_set() -> None:
    _, report = calibrate_grade_model(_observations())
    assert math.isfinite(report.validation_log_loss)
    assert math.isfinite(report.validation_brier)
    assert math.isfinite(report.test_log_loss)
    assert math.isfinite(report.test_brier)
    assert report.test_log_loss > 0.0
    assert report.test_brier > 0.0
    assert sum(item.count for item in report.bins) == report.test_count
    assert all(0.0 <= item.mean_predicted <= 1.0 for item in report.bins)
    assert all(0.0 <= item.observed_frequency <= 1.0 for item in report.bins)
    assert report.train_count > report.validation_count > 0
    assert report.test_count > 0


def test_split_counts_sum_to_the_dataset() -> None:
    observations = _observations(400)
    model, report = calibrate_grade_model(observations)
    assert report.train_count + report.validation_count + report.test_count == 400
    assert model.train_count == report.train_count


def test_artifact_round_trip_after_calibration() -> None:
    model, report = calibrate_grade_model(_observations())
    restored = FittedGradeModel.from_dict(model.to_dict())
    assert restored.artifact_hash == report.artifact_hash
    assert restored.label is CalibrationLabel.SYNTHETIC
    assert restored.probabilities_for(CardState.REVIEW).keys() == {
        Rating.AGAIN,
        Rating.HARD,
        Rating.GOOD,
        Rating.EASY,
    }


def test_prior_smoothing_keeps_all_ratings_positive() -> None:
    model, _ = calibrate_grade_model(_observations())
    for state in CardState:
        probabilities = model.probabilities_for(state, 0)
        assert all(value > 0.0 for value in probabilities.values())
        assert sum(probabilities.values()) == pytest.approx(1.0)


def test_fitted_model_is_injectable_into_policy_comparison() -> None:
    from tests.support import (
        SUBJECT_ID,
        make_review_card,
        make_scenario,
        make_snapshot,
    )

    model, _ = calibrate_grade_model(_observations())
    comparison = compare_policies(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(daily_attempt_cap=2, total_attempt_cap=2),
        policies=(
            PolicyId.NO_REVIEWS,
            PolicyId.REGULAR_FSRS,
            PolicyId.FSRS_PLUS_OPTIMIZED,
            PolicyId.FULLY_OPTIMIZED,
        ),
        options=PolicyComparisonOptions(
            evaluation_rollouts=2,
            search_rollouts=1,
            search_seed=3,
            evaluation_seed=4,
        ),
        grade_model=model,
    )
    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    assert regular is not None
    assert regular.provenance.grade_model_id == model.model_id
    assert comparison.policies == (
        PolicyId.NO_REVIEWS,
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    )
