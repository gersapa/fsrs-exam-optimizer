"""Synthetic tests for the exploratory duration model (ANKI-03)."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta

import pytest

from fsrs_exam_optimizer import (
    CardState,
    DurationModelLabel,
    InsufficientBehaviorData,
    InvalidScenario,
    Rating,
    ReviewObservation,
    UnsupportedCapability,
    fit_duration_model,
)

_BASE = datetime(2026, 8, 1, tzinfo=UTC)
_DAY = date(2026, 8, 1)


def _observation(
    index: int,
    *,
    state: CardState,
    rating: Rating,
    duration: int | None,
) -> ReviewObservation:
    return ReviewObservation(
        card_id=f"card-{index}",
        review_time=_BASE + timedelta(minutes=index),
        study_day=_DAY,
        rating=rating,
        state_before=state,
        state_after=state,
        sequence=index,
        duration_ms=duration,
    )


def _observations(
    durations: tuple[int | None, ...],
    *,
    state: CardState = CardState.REVIEW,
    rating: Rating = Rating.GOOD,
) -> tuple[ReviewObservation, ...]:
    return tuple(
        _observation(index, state=state, rating=rating, duration=duration)
        for index, duration in enumerate(durations)
    )


def test_known_durations_summarize_deterministically() -> None:
    model, report = fit_duration_model(
        _observations((100, 200, 300, 1000)), minimum_samples=1
    )
    summary = model.summary_for(CardState.REVIEW, Rating.GOOD)
    assert summary.count == 4
    assert summary.mean_ms == pytest.approx(400.0)
    assert summary.median_ms == pytest.approx(250.0)
    assert summary.p90_ms == pytest.approx(1000.0)
    logs = [math.log(value) for value in (100, 200, 300, 1000)]
    mu_log = sum(logs) / len(logs)
    sigma_log = math.sqrt(sum((value - mu_log) ** 2 for value in logs) / len(logs))
    assert summary.mu_log == pytest.approx(mu_log)
    assert summary.sigma_log == pytest.approx(sigma_log)
    assert model.global_summary.to_dict() == summary.to_dict()
    assert report.global_summary.to_dict() == summary.to_dict()
    assert model.is_fallback(CardState.REVIEW, Rating.GOOD) is False


def test_missing_and_nonpositive_durations_are_ignored() -> None:
    model, report = fit_duration_model(
        _observations((500, None, 0, 500)), minimum_samples=1
    )
    assert report.observation_count == 4
    assert report.duration_count == 2
    assert report.missing_duration_count == 1
    assert report.nonpositive_duration_count == 1
    assert model.duration_count == 2
    assert model.summary_for(CardState.REVIEW, Rating.GOOD).count == 2
    assert any("duration_quality" in warning for warning in report.warnings)


def test_sparse_cell_falls_back_to_global_summary() -> None:
    observations = _observations((100, 200, 300)) + tuple(
        _observation(
            10 + index,
            state=CardState.LEARNING,
            rating=Rating.AGAIN,
            duration=900,
        )
        for index in range(1)
    )
    model, report = fit_duration_model(observations, minimum_samples=2)
    assert model.is_fallback(CardState.LEARNING, Rating.AGAIN) is True
    assert model.sample_count(CardState.LEARNING, Rating.AGAIN) == 1
    assert model.summary_for(
        CardState.LEARNING, Rating.AGAIN
    ).to_dict() == model.global_summary.to_dict()
    assert model.is_fallback(CardState.REVIEW, Rating.GOOD) is False
    assert model.summary_for(CardState.REVIEW, Rating.GOOD).count == 3
    assert len(report.cells) == 16
    learning_again = next(
        cell
        for cell in report.cells
        if cell.state_before is CardState.LEARNING and cell.rating is Rating.AGAIN
    )
    assert learning_again.sample_count == 1
    assert learning_again.qualified is False
    assert learning_again.uses_global_fallback is True
    assert learning_again.summary.to_dict() == report.global_summary.to_dict()
    assert any("sparse_cells" in warning for warning in report.warnings)


def test_insufficient_positive_durations_are_refused() -> None:
    with pytest.raises(InsufficientBehaviorData):
        fit_duration_model(_observations((None, None, 0)))
    with pytest.raises(InsufficientBehaviorData):
        fit_duration_model(_observations((100, 200)), minimum_samples=5)


def test_invalid_parameters_and_sources_are_refused() -> None:
    with pytest.raises(InvalidScenario):
        fit_duration_model(_observations((100,)), minimum_samples=0)
    with pytest.raises(InvalidScenario):
        fit_duration_model(_observations((100,)), source="other")  # type: ignore[arg-type]
    with pytest.raises(UnsupportedCapability):
        fit_duration_model(_observations((100,)), source="real")
    with pytest.raises(InvalidScenario):
        fit_duration_model(
            _observations((100,)),
            label="exploratory_duration_model",  # type: ignore[arg-type]
        )


def test_label_provenance_and_boundary() -> None:
    observations = _observations((100, 200, 300, 400))
    model, report = fit_duration_model(
        observations, minimum_samples=2, source="external"
    )
    assert report.label is DurationModelLabel.EXPLORATORY
    assert report.label.value == "exploratory_duration_model"
    assert report.source == "external"
    assert report.personalized is False
    assert report.model_id == model.model_id
    assert report.model_version == model.model_version
    assert report.artifact_hash == model.artifact_hash
    assert report.time_budget_supported is False
    assert model.time_budget_supported is False
    assert any("exploratory_duration_model" in w for w in report.warnings)
    assert any("time_budget_unsupported" in w for w in report.warnings)
    assert any("not a calibrated study-time budget" in w for w in report.warnings)


def test_fit_is_reproducible_and_report_round_trips() -> None:
    observations = _observations((100, 200, 300, 400))
    first_model, first_report = fit_duration_model(observations, minimum_samples=2)
    second_model, second_report = fit_duration_model(observations, minimum_samples=2)
    assert first_model.artifact_hash == second_model.artifact_hash
    assert first_report.to_dict() == second_report.to_dict()
    payload = first_report.to_dict()
    assert payload["schema_version"] == "0.1.0"
    assert len(payload["cells"]) == 16
    assert payload["duration_count"] == 4
    assert payload["missing_duration_count"] == 0
