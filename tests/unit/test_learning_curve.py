"""Learning-curve prefix, exclusion, scoring, and plateau tests."""

from __future__ import annotations

import json
import math
from datetime import date, timedelta

import pytest

from fsrs_exam_optimizer import (
    CardState,
    InsufficientBehaviorData,
    InvalidScenario,
    Rating,
    ReviewObservation,
    fit_grade_model,
)
from fsrs_exam_optimizer.behavior.learning_curve import (
    LearningCurvePoint,
    evaluate_learning_curve,
    plateau_reached,
)
from tests.support import PLAN_START

_BASE = PLAN_START - timedelta(days=300)


def _observation(
    index: int,
    *,
    rating: Rating = Rating.GOOD,
    card_id: str | None = None,
    sequence: int | None = None,
    state_before: CardState = CardState.REVIEW,
) -> ReviewObservation:
    return ReviewObservation(
        card_id=card_id if card_id is not None else f"card-{index}",
        review_time=_BASE + timedelta(minutes=index),
        study_day=date(2026, 8, 1),
        rating=rating,
        state_before=state_before,
        state_after=CardState.REVIEW,
        sequence=sequence,
        step_before=None,
    )


def _observations(count: int, *, rating: Rating = Rating.GOOD) -> tuple[ReviewObservation, ...]:
    return tuple(_observation(index, rating=rating) for index in range(count))


def _evaluated_point(
    train_count: int, log_loss: float, baseline_log_loss: float = 1.0
) -> LearningCurvePoint:
    return LearningCurvePoint(
        train_count=train_count,
        evaluation_count=20,
        log_loss=log_loss,
        brier=0.5,
        baseline_log_loss=baseline_log_loss,
        baseline_brier=0.5,
        delta_log_loss=log_loss - baseline_log_loss,
        status="evaluated",
    )


def test_points_use_growing_prefixes_and_contiguous_eval_blocks() -> None:
    observations = _observations(100)
    curve = evaluate_learning_curve(
        observations, train_sizes=[70, 50], minimum_train=50, minimum_evaluation=20
    )

    assert curve.total_eligible == 100
    assert curve.excluded_post_reset == 0
    # Sizes are deduplicated and sorted regardless of input order.
    assert [point.train_count for point in curve.points] == [50, 70]
    # The evaluation block is everything after each prefix.
    assert [point.evaluation_count for point in curve.points] == [50, 30]
    assert all(point.status == "evaluated" for point in curve.points)
    for point in curve.points:
        assert point.train_count + point.evaluation_count == curve.total_eligible


def test_fractions_resolve_deterministically() -> None:
    curve = evaluate_learning_curve(
        _observations(100),
        fractions=[0.5, 0.3, 0.3],
        minimum_train=20,
        minimum_evaluation=20,
    )
    assert curve.train_sizes == (30, 50)
    assert curve.fractions == (0.5, 0.3, 0.3)
    assert [point.train_count for point in curve.points] == [30, 50]


def test_evaluation_block_limits_the_contiguous_window() -> None:
    curve = evaluate_learning_curve(
        _observations(120),
        train_sizes=[60],
        minimum_train=50,
        minimum_evaluation=20,
        evaluation_block=25,
    )
    assert curve.points[0].evaluation_count == 25
    assert curve.points[0].status == "evaluated"


def test_post_reset_episodes_are_excluded_by_default() -> None:
    normal = tuple(_observation(index, card_id="c", sequence=index) for index in range(80))
    reset = tuple(
        _observation(80 + index, card_id="c", sequence=index) for index in range(20)
    )
    observations = normal + reset

    excluded = evaluate_learning_curve(
        observations, train_sizes=[40], minimum_train=30, minimum_evaluation=20
    )
    assert excluded.total_eligible == 80
    assert excluded.excluded_post_reset == 20
    assert any("reset_boundaries_detected" in warning for warning in excluded.warnings)

    kept = evaluate_learning_curve(
        observations,
        train_sizes=[40],
        minimum_train=30,
        minimum_evaluation=20,
        exclude_post_reset=False,
    )
    assert kept.total_eligible == 100
    assert kept.excluded_post_reset == 0


def test_sparse_points_are_marked_not_scored() -> None:
    curve = evaluate_learning_curve(
        _observations(100),
        train_sizes=[10, 90],
        minimum_train=50,
        minimum_evaluation=20,
    )
    too_small_train, too_small_eval = curve.points
    assert too_small_train.status == "skipped_train_too_small"
    assert too_small_train.evaluation_count == 90
    assert too_small_train.log_loss is None
    assert too_small_train.delta_log_loss is None
    assert too_small_eval.status == "skipped_evaluation_too_small"
    assert too_small_eval.evaluation_count == 10
    assert too_small_eval.log_loss is None
    assert not curve.plateau
    assert curve.plateau_train_count is None


def test_known_score_matches_manual_log_loss_and_brier() -> None:
    observations = _observations(60)
    curve = evaluate_learning_curve(
        observations, train_sizes=[40], minimum_train=40, minimum_evaluation=20
    )
    point = curve.points[0]

    train = observations[:40]
    evaluation = observations[40:]
    model = fit_grade_model(train, source="real", minimum_observations=1)
    expected_log_loss = 0.0
    expected_brier = 0.0
    for observation in evaluation:
        probabilities = model.probabilities_for(
            observation.state_before, observation.step_before
        )
        expected_log_loss -= math.log(probabilities[observation.rating])
        expected_brier += sum(
            (probabilities[rating] - (1.0 if rating is observation.rating else 0.0))
            ** 2
            for rating in Rating
        )
    expected_log_loss /= len(evaluation)
    expected_brier /= len(evaluation)

    assert point.log_loss == pytest.approx(expected_log_loss)
    assert point.brier == pytest.approx(expected_brier)
    assert point.baseline_log_loss is not None
    assert point.delta_log_loss == pytest.approx(
        point.log_loss - point.baseline_log_loss
    )
    # A constant all-GOOD history is easy: the model beats uniform and the
    # GOOD-heavy state prior beats the uniform empirical baseline.
    assert point.log_loss < math.log(4)
    assert point.delta_log_loss < 0


def test_plateau_helper_uses_trailing_window_and_tolerance() -> None:
    flat = [
        _evaluated_point(50, 0.50),
        _evaluated_point(70, 0.505),
        _evaluated_point(90, 0.51),
    ]
    assert plateau_reached(flat, tolerance=0.02, window=3)
    assert not plateau_reached(flat, tolerance=0.001, window=3)
    assert not plateau_reached([_evaluated_point(50, 0.5)], window=2)
    noisy = [
        _evaluated_point(50, 0.5),
        _evaluated_point(70, 0.7),
        _evaluated_point(90, 0.5),
    ]
    assert not plateau_reached(noisy, tolerance=0.02, window=3)
    # Skipped points do not count toward the window.
    skipped = LearningCurvePoint(
        train_count=30,
        evaluation_count=0,
        log_loss=None,
        brier=None,
        baseline_log_loss=None,
        baseline_brier=None,
        delta_log_loss=None,
        status="skipped_train_too_small",
    )
    assert plateau_reached(flat + [skipped], tolerance=0.02, window=3)


def test_result_plateau_fields_are_consistent() -> None:
    curve = evaluate_learning_curve(
        _observations(100),
        fractions=[0.5, 0.6, 0.7, 0.8],
        minimum_train=40,
        minimum_evaluation=15,
        tolerance=10.0,
    )
    assert curve.plateau == plateau_reached(
        curve.points, tolerance=curve.tolerance, window=curve.plateau_window
    )
    if curve.plateau:
        assert curve.plateau_train_count == curve.points[-curve.plateau_window].train_count


def test_empty_history_is_refused() -> None:
    with pytest.raises(InsufficientBehaviorData):
        evaluate_learning_curve((), fractions=[0.5])


def test_short_history_returns_skipped_points() -> None:
    curve = evaluate_learning_curve(
        _observations(10), fractions=[0.5], minimum_train=50, minimum_evaluation=5
    )
    assert len(curve.points) == 1
    assert curve.points[0].status == "skipped_train_too_small"
    assert all(point.status != "evaluated" for point in curve.points)
    assert curve.plateau is False


def test_reversed_input_produces_the_same_curve() -> None:
    observations = _observations(100)
    forward = evaluate_learning_curve(
        observations, fractions=[0.5, 0.7], minimum_train=40, minimum_evaluation=20
    )
    backward = evaluate_learning_curve(
        tuple(reversed(observations)),
        fractions=[0.5, 0.7],
        minimum_train=40,
        minimum_evaluation=20,
    )
    assert backward.to_dict() == forward.to_dict()


def test_invalid_arguments_are_rejected() -> None:
    observations = _observations(100)
    with pytest.raises(InvalidScenario):
        evaluate_learning_curve(observations)
    with pytest.raises(InvalidScenario):
        evaluate_learning_curve(
            observations, fractions=[0.5], train_sizes=[50]
        )
    with pytest.raises(InvalidScenario):
        evaluate_learning_curve(observations, fractions=[1.5])
    with pytest.raises(InvalidScenario):
        evaluate_learning_curve(observations, train_sizes=[101])
    with pytest.raises(InvalidScenario):
        evaluate_learning_curve(observations, fractions=[0.5], plateau_window=1)


def test_dto_is_json_ready_and_aggregate_only() -> None:
    curve = evaluate_learning_curve(
        _observations(100), fractions=[0.5, 0.7], minimum_train=40, minimum_evaluation=20
    )
    payload = curve.to_dict()
    text = json.dumps(payload)
    assert json.loads(text) == payload

    assert payload["baseline"] == "empirical_prior"
    assert payload["total_eligible"] == 100
    assert isinstance(payload["points"], list)
    first = payload["points"][0]
    assert set(first) == {
        "train_count",
        "evaluation_count",
        "log_loss",
        "brier",
        "baseline_log_loss",
        "baseline_brier",
        "delta_log_loss",
        "status",
    }
    # No card identifiers or per-review timestamps leak into the payload.
    assert "card_id" not in text
    assert "review_time" not in text
