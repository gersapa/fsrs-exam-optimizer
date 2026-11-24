"""SLICE-07B real per-user calibration: label, warnings, and metrics."""

from __future__ import annotations

import math
from datetime import date, timedelta

import pytest

from fsrs_exam_optimizer import (
    CalibrationLabel,
    CardState,
    InsufficientBehaviorData,
    InvalidScenario,
    Rating,
    ReviewObservation,
    calibrate_grade_model,
    fit_grade_model,
)
from tests.support import PLAN_START

REAL_WARNING = (
    "real_profile_calibration: fitted on this user's reset-safe fsrs_cards "
    "history; single-user and sample-size limited."
)


def _observation(index: int) -> ReviewObservation:
    rating = (Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY)[index % 4]
    return ReviewObservation(
        card_id=f"card-{index % 17}",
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
        source_kind="app_review_log",
    )


def _observations(count: int = 180) -> tuple[ReviewObservation, ...]:
    return tuple(_observation(index) for index in range(count))


def test_real_calibration_is_labelled_personalized() -> None:
    model, report = calibrate_grade_model(_observations(), source="real")
    assert report.label is CalibrationLabel.PERSONALIZED
    assert report.source == "real"
    assert report.personalized is True
    assert model.label is CalibrationLabel.PERSONALIZED
    assert report.to_dict()["label"] == "personalized_calibration"
    assert report.to_dict()["source"] == "real"
    assert report.to_dict()["personalized"] is True


def test_real_calibration_carries_the_single_user_warning() -> None:
    _, report = calibrate_grade_model(_observations(), source="real")
    assert REAL_WARNING in report.warnings
    assert any("label_declared" in warning for warning in report.warnings)
    assert any("reliability_bins" in warning for warning in report.warnings)


def test_real_calibration_reports_finite_held_out_metrics() -> None:
    _, report = calibrate_grade_model(_observations(), source="real")
    assert report.train_count + report.validation_count + report.test_count == 180
    for value in (
        report.validation_log_loss,
        report.validation_brier,
        report.test_log_loss,
        report.test_brier,
    ):
        assert math.isfinite(value)
        assert value > 0
    assert report.coverage_by_state == {"REVIEW": report.test_count}


def test_real_calibration_excludes_post_reset_history_by_default() -> None:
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
    _, report = calibrate_grade_model(observations, source="real")
    assert any("reset_boundaries_detected" in warning for warning in report.warnings)
    assert report.train_count + report.validation_count + report.test_count == 60


def test_fit_grade_model_accepts_real_and_rejects_invalid_source() -> None:
    model = fit_grade_model(_observations(60), source="real")
    assert model.label is CalibrationLabel.PERSONALIZED
    assert model.to_dict()["label"] == "personalized_calibration"
    with pytest.raises(InvalidScenario):
        fit_grade_model(_observations(60), source="population")


def test_real_calibration_requires_the_minimum_sample() -> None:
    with pytest.raises(InsufficientBehaviorData):
        calibrate_grade_model(
            _observations(20), source="real", minimum_observations=50
        )
