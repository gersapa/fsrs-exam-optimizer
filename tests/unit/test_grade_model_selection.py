"""Fallback handling and explicit personalized-model opt-in."""

from __future__ import annotations

from datetime import date, timedelta

from fsrs_exam_optimizer import (
    CalibrationLabel,
    CardState,
    Rating,
    ReviewObservation,
    assess_calibration_sufficiency,
    select_grade_model,
)
from tests.support import PLAN_START

_RATINGS = (Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY)
_STATES = (
    CardState.NEW,
    CardState.LEARNING,
    CardState.REVIEW,
    CardState.RELEARNING,
)


def _observations(count: int) -> tuple[ReviewObservation, ...]:
    start = PLAN_START - timedelta(days=120)
    return tuple(
        ReviewObservation(
            card_id=f"card-{index}",
            review_time=start + timedelta(minutes=index),
            study_day=date(2026, 8, 1),
            rating=_RATINGS[index % len(_RATINGS)],
            state_before=_STATES[index % len(_STATES)],
            state_after=_STATES[index % len(_STATES)],
            sequence=0,
        )
        for index in range(count)
    )


def test_fallback_is_the_default_and_is_labelled() -> None:
    selection = select_grade_model(_observations(320))
    assert selection.mode == "fallback"
    assert selection.personalized is False
    assert selection.model.label is CalibrationLabel.FALLBACK
    assert selection.model.personalized is False
    assert selection.report is None
    assert any(
        "personalized_model_not_opted_in" in warning
        for warning in selection.warnings
    )


def test_opt_in_with_a_sufficient_sample_uses_the_real_model() -> None:
    selection = select_grade_model(_observations(320), personalized_opt_in=True)
    assert selection.mode == "personalized"
    assert selection.personalized is True
    assert selection.sufficient is True
    assert selection.sufficiency.sufficient is True
    assert selection.report is not None
    assert selection.model.label is CalibrationLabel.PERSONALIZED
    assert not any(
        "small_sample_opt_in" in warning for warning in selection.warnings
    )


def test_opt_in_with_a_small_sample_is_allowed_but_warned() -> None:
    selection = select_grade_model(_observations(120), personalized_opt_in=True)
    assert selection.mode == "personalized"
    assert selection.personalized is True
    assert selection.sufficient is False
    assert any(
        "small_sample_opt_in" in warning for warning in selection.warnings
    )


def test_unavailable_real_fit_falls_back() -> None:
    selection = select_grade_model(_observations(20), personalized_opt_in=True)
    assert selection.mode == "fallback"
    assert selection.personalized is False
    assert any(
        "personalized_model_unavailable" in warning
        for warning in selection.warnings
    )


def test_sufficiency_counts_and_reasons() -> None:
    result = assess_calibration_sufficiency(_observations(120))
    assert result.sufficient is False
    assert result.total_observations == 120
    assert result.test_observations == 24
    assert result.rating_counts["AGAIN"] == 30
    assert result.state_counts["NEW"] == 30
    assert any("total observations" in reason for reason in result.reasons)
    assert any("test observations" in reason for reason in result.reasons)
    assert any("state NEW" in reason for reason in result.reasons)
