"""Calibration DTOs, split, artifact, and gating tests."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from fsrs_exam_optimizer import (
    CalibrationBin,
    CalibrationLabel,
    CardState,
    FittedGradeModel,
    InsufficientBehaviorData,
    InvalidScenario,
    Rating,
    ReviewObservation,
    calibrate_grade_model,
    fit_grade_model,
)
from fsrs_exam_optimizer.behavior.splits import chronological_split
from tests.support import PLAN_START


def _observation(index: int, rating: Rating = Rating.GOOD) -> ReviewObservation:
    return ReviewObservation(
        card_id=f"card-{index}",
        review_time=PLAN_START - timedelta(days=100) + timedelta(minutes=index),
        study_day=date(2026, 8, 1),
        rating=rating,
        state_before=CardState.REVIEW,
        state_after=CardState.REVIEW,
        step_before=None,
        step_after=None,
        stability_before=5.0,
        stability_after=6.0,
        difficulty_before=5.0,
        difficulty_after=5.0,
    )


def _observations(count: int = 120) -> tuple[ReviewObservation, ...]:
    return tuple(_observation(index) for index in range(count))


def test_review_observation_validation() -> None:
    with pytest.raises(InvalidScenario):
        ReviewObservation(
            card_id="",
            review_time=PLAN_START - timedelta(days=1),
            study_day=date(2026, 11, 1),
            rating=Rating.GOOD,
            state_before=CardState.REVIEW,
            state_after=CardState.REVIEW,
        )
    with pytest.raises(InvalidScenario):
        ReviewObservation(
            card_id="card",
            review_time=datetime(2026, 11, 1),
            study_day=date(2026, 11, 1),
            rating=Rating.GOOD,
            state_before=CardState.REVIEW,
            state_after=CardState.REVIEW,
        )


def test_calibration_warns_when_reset_boundaries_are_detected() -> None:
    base = PLAN_START - timedelta(days=100)

    def row(index: int, *, sequence: int, state: CardState) -> ReviewObservation:
        return ReviewObservation(
            card_id="card-reset",
            review_time=base + timedelta(minutes=index),
            study_day=date(2026, 8, 1),
            rating=Rating.GOOD,
            state_before=state,
            state_after=CardState.REVIEW,
            sequence=sequence,
        )

    observations = tuple(
        row(index, sequence=index, state=CardState.REVIEW) for index in range(60)
    ) + (row(60, sequence=0, state=CardState.NEW),)
    _, report = calibrate_grade_model(observations, minimum_observations=50)
    assert any(
        "reset_boundaries_detected" in warning for warning in report.warnings
    )
    assert any("excluded" in warning for warning in report.warnings)
    assert (
        report.train_count + report.validation_count + report.test_count == 60
    )


def test_calibration_can_keep_post_reset_history_explicitly() -> None:
    base = PLAN_START - timedelta(days=100)

    def row(index: int, *, sequence: int, state: CardState) -> ReviewObservation:
        return ReviewObservation(
            card_id="card-reset",
            review_time=base + timedelta(minutes=index),
            study_day=date(2026, 8, 1),
            rating=Rating.GOOD,
            state_before=state,
            state_after=CardState.REVIEW,
            sequence=sequence,
        )

    observations = tuple(
        row(index, sequence=index, state=CardState.REVIEW) for index in range(60)
    ) + (row(60, sequence=0, state=CardState.NEW),)
    _, report = calibrate_grade_model(
        observations, minimum_observations=50, exclude_post_reset=False
    )
    assert any("NOT excluded" in warning for warning in report.warnings)
    assert (
        report.train_count + report.validation_count + report.test_count == 61
    )


def test_chronological_split_does_not_leak_future() -> None:
    split = chronological_split(_observations(100))
    assert max(item.review_time for item in split.train) <= min(
        item.review_time for item in split.validation
    )
    assert max(item.review_time for item in split.validation) <= min(
        item.review_time for item in split.test
    )
    assert len(split.train) + len(split.validation) + len(split.test) == 100


def test_split_requires_enough_observations() -> None:
    with pytest.raises(InsufficientBehaviorData):
        chronological_split(_observations(2))


def test_fit_accepts_real_history_and_refuses_small_samples() -> None:
    model = fit_grade_model(_observations(60), source="real")
    assert model.label is CalibrationLabel.PERSONALIZED
    with pytest.raises(InsufficientBehaviorData):
        fit_grade_model(_observations(10), minimum_observations=50)
    with pytest.raises(InvalidScenario):
        fit_grade_model(_observations(60), source="other")


def test_artifact_round_trip_preserves_hash() -> None:
    model = fit_grade_model(_observations(200), minimum_observations=50)
    restored = FittedGradeModel.from_dict(model.to_dict())
    assert restored.to_dict() == model.to_dict()
    assert restored.artifact_hash == model.artifact_hash
    assert restored.label is CalibrationLabel.SYNTHETIC


def test_unseen_step_falls_back_to_state() -> None:
    model = fit_grade_model(_observations(200), minimum_observations=50)
    probabilities = model.probabilities_for(CardState.LEARNING, 7)
    assert set(probabilities) == set(Rating)
    assert sum(probabilities.values()) == pytest.approx(1.0)


def test_calibration_report_shape() -> None:
    model, report = calibrate_grade_model(_observations(600))
    payload = report.to_dict()
    assert payload["label"] == "synthetic_calibration"
    assert payload["personalized"] is False
    assert payload["artifact_hash"] == model.artifact_hash
    assert payload["train_count"] > 0 and payload["test_count"] > 0
    assert len(payload["bins"]) == 10
    assert isinstance(report.bins[0], CalibrationBin)
    assert sum(report.coverage_by_state.values()) == report.test_count
    assert any("not personalized" in warning for warning in report.warnings)


def test_calibration_labels_an_external_corpus() -> None:
    model, report = calibrate_grade_model(
        _observations(120), source="external"
    )
    assert report.label is CalibrationLabel.EXTERNAL
    assert report.source == "external"
    assert report.personalized is False
    assert model.label is CalibrationLabel.EXTERNAL
    assert any("external_corpus" in warning for warning in report.warnings)


def test_calibration_accepts_real_source() -> None:
    model, report = calibrate_grade_model(_observations(120), source="real")
    assert report.label is CalibrationLabel.PERSONALIZED
    assert report.source == "real"
    assert report.personalized is True
    assert model.label is CalibrationLabel.PERSONALIZED
    assert any(
        "real_profile_calibration" in warning for warning in report.warnings
    )


def test_utc_timestamp_required() -> None:
    observation = _observation(1)
    assert observation.review_time.tzinfo is UTC
