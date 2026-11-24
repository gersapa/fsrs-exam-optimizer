"""Held-out calibration metrics for the exploratory grade model."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Literal

from ..contracts.behavior import (
    CalibrationBin,
    CalibrationLabel,
    CalibrationReport,
    ReviewObservation,
)
from ..contracts.errors import InsufficientBehaviorData, InvalidScenario
from ..contracts.models import Rating
from .model import FittedGradeModel, fit_grade_model
from .observations import split_reset_episodes
from .splits import ObservationSplit, chronological_split

_EPSILON = 1e-12


def _log_loss_and_brier(
    observations: Sequence[ReviewObservation],
    model: FittedGradeModel,
) -> tuple[float, float]:
    if not observations:
        raise InsufficientBehaviorData("calibration split must not be empty")
    log_loss = 0.0
    brier = 0.0
    for observation in observations:
        probabilities = model.probabilities_for(
            observation.state_before, observation.step_before
        )
        observed = observation.rating
        log_loss -= math.log(max(probabilities[observed], _EPSILON))
        brier += sum(
            (probabilities[rating] - (1.0 if rating is observed else 0.0)) ** 2
            for rating in Rating
        )
    count = len(observations)
    return log_loss / count, brier / count


def _calibration_bins(
    observations: Sequence[ReviewObservation],
    model: FittedGradeModel,
    *,
    bin_count: int = 10,
) -> tuple[CalibrationBin, ...]:
    sums = [[0.0, 0.0, 0] for _ in range(bin_count)]
    for observation in observations:
        probabilities = model.probabilities_for(
            observation.state_before, observation.step_before
        )
        predicted = probabilities[Rating.AGAIN]
        index = min(bin_count - 1, int(predicted * bin_count))
        sums[index][0] += predicted
        sums[index][1] += 1.0 if observation.rating is Rating.AGAIN else 0.0
        sums[index][2] += 1
    bins: list[CalibrationBin] = []
    for index, (predicted_sum, observed_sum, count_float) in enumerate(sums):
        count = int(count_float)
        lower = index / bin_count
        upper = (index + 1) / bin_count
        bins.append(
            CalibrationBin(
                index=index,
                lower=lower,
                upper=upper,
                count=count,
                mean_predicted=(predicted_sum / count if count else 0.0),
                observed_frequency=(observed_sum / count if count else 0.0),
            )
        )
    return tuple(bins)


def _coverage(observations: Sequence[ReviewObservation]) -> dict[str, int]:
    coverage: dict[str, int] = {}
    for observation in observations:
        key = observation.state_before.name
        coverage[key] = coverage.get(key, 0) + 1
    return coverage


def calibrate_grade_model(
    observations: Sequence[ReviewObservation],
    *,
    source: Literal["synthetic", "external", "real"] = "synthetic",
    train_fraction: float = 0.6,
    validation_fraction: float = 0.2,
    prior_strength: float = 5.0,
    minimum_observations: int = 50,
    bin_count: int = 10,
    exclude_post_reset: bool = True,
) -> tuple[FittedGradeModel, CalibrationReport]:
    """Fit on the chronological train split and report held-out calibration.

    ``source="synthetic"`` fits synthetic observations. ``source="external"``
    fits a labelled same-user external corpus (for example Anki history) and is
    never presented as personalized ``fsrs_cards`` calibration. ``source="real"``
    fits this user's reset-safe ``fsrs_cards`` history and is labelled
    ``personalized_calibration`` (SLICE-07B, ADR-0037). A real fit is single-user
    and sample-size limited; it is not a population model and not FSRS
    transition calibration.

    ``exclude_post_reset`` (default) drops every observation after a detected
    reset before splitting, enforcing F-10. Set it to ``False`` only for
    exploratory analysis; the report still warns about the boundaries.
    """
    if source not in ("synthetic", "external", "real"):
        raise InvalidScenario("source must be synthetic, external, or real")
    episodes = split_reset_episodes(observations)
    reset_episodes = sum(1 for episode in episodes if episode.starts_at_reset)
    excluded = 0
    if exclude_post_reset:
        kept = tuple(
            observation
            for episode in episodes
            if not episode.starts_at_reset
            for observation in episode.observations
        )
        excluded = len(tuple(observations)) - len(kept)
        observations = kept
    if len(observations) < minimum_observations:
        raise InsufficientBehaviorData(
            f"at least {minimum_observations} observations are required"
        )
    split = chronological_split(
        observations,
        train_fraction=train_fraction,
        validation_fraction=validation_fraction,
    )
    _assert_non_empty(split)
    model = fit_grade_model(
        split.train,
        source=source,
        prior_strength=prior_strength,
        minimum_observations=1,
    )
    validation_log_loss, validation_brier = _log_loss_and_brier(
        split.validation, model
    )
    test_log_loss, test_brier = _log_loss_and_brier(split.test, model)
    warnings = [
        _source_warning(source),
        "label_declared: source and label are caller-declared; the library does "
        "not verify data provenance.",
        "reliability_bins: bins describe the binary Again probability, not a "
        "confidence interval for the mean.",
    ]
    reset_episodes = sum(1 for episode in episodes if episode.starts_at_reset)
    if reset_episodes:
        if exclude_post_reset:
            detail = f"{excluded} observation(s) excluded from post-reset history"
        else:
            detail = "post-reset history was NOT excluded (exploratory mode)"
        warnings.append(
            "reset_boundaries_detected: "
            f"{reset_episodes} post-reset episode(s); {detail} (F-01/F-10)."
        )
    report = CalibrationReport(
        label=_label_for_source(source),
        source=source,
        personalized=source == "real",
        model_id=model.model_id,
        model_version=model.model_version,
        artifact_hash=model.artifact_hash,
        train_count=len(split.train),
        validation_count=len(split.validation),
        test_count=len(split.test),
        validation_log_loss=validation_log_loss,
        validation_brier=validation_brier,
        test_log_loss=test_log_loss,
        test_brier=test_brier,
        bins=_calibration_bins(split.test, model, bin_count=bin_count),
        coverage_by_state=_coverage(split.test),
        warnings=tuple(warnings),
    )
    return model, report


def _label_for_source(
    source: Literal["synthetic", "external", "real"],
) -> CalibrationLabel:
    if source == "real":
        return CalibrationLabel.PERSONALIZED
    if source == "external":
        return CalibrationLabel.EXTERNAL
    return CalibrationLabel.SYNTHETIC


def _source_warning(source: Literal["synthetic", "external", "real"]) -> str:
    if source == "real":
        return (
            "real_profile_calibration: fitted on this user's reset-safe "
            "fsrs_cards history; single-user and sample-size limited."
        )
    if source == "external":
        return (
            "external_corpus: fitted on same-user external history; this model is "
            "not personalized to fsrs_cards."
        )
    return (
        "synthetic_calibration: fitted on synthetic observations; this model "
        "is not personalized to any user."
    )


def _assert_non_empty(split: ObservationSplit) -> None:
    if not split.train or not split.validation or not split.test:
        raise InsufficientBehaviorData("calibration splits must all be non-empty")


__all__ = ["calibrate_grade_model"]
