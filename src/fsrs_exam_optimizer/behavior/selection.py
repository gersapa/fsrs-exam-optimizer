"""Explicit fallback-versus-personalized grade-model selection.

A new collection has no usable review history. The generic ``ProfileGradeModel``
(the documented ``fsrs 6.6.2`` simulation profile) is the correct starting
point, and the personalized fit is **opt-in**. This module makes that choice
explicit and reports whether the sample clears a conservative sufficiency
guardrail.

The guardrail is a product safety threshold, not a statistical proof. The
held-out calibration report remains the evidence; ``sufficiency`` only blocks
silent personalization and forces the caller to tell the user when the sample
is small.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from ..adapters.grade_model import ProfileGradeModel
from ..contracts.behavior import CalibrationReport, ReviewObservation
from ..contracts.errors import ExamOptimizerError, InsufficientBehaviorData
from ..contracts.models import CardState, Rating
from ..ports.grades import GradeModel
from .calibration import calibrate_grade_model
from .observations import split_reset_episodes
from .splits import chronological_split

DEFAULT_MINIMUM_TOTAL = 300
DEFAULT_MINIMUM_TEST = 60
DEFAULT_MINIMUM_PER_RATING = 30
DEFAULT_MINIMUM_PER_STATE = 50


@dataclass(frozen=True, slots=True)
class CalibrationSufficiency:
    """Counts and reasons behind a conservative personalization guardrail."""

    sufficient: bool
    total_observations: int
    test_observations: int
    rating_counts: Mapping[str, int]
    state_counts: Mapping[str, int]
    minimum_total: int
    minimum_test: int
    minimum_per_rating: int
    minimum_per_state: int
    reasons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "rating_counts", MappingProxyType(dict(self.rating_counts))
        )
        object.__setattr__(
            self, "state_counts", MappingProxyType(dict(self.state_counts))
        )
        object.__setattr__(self, "reasons", tuple(self.reasons))

    def to_dict(self) -> dict[str, object]:
        return {
            "sufficient": self.sufficient,
            "total_observations": self.total_observations,
            "test_observations": self.test_observations,
            "rating_counts": dict(self.rating_counts),
            "state_counts": dict(self.state_counts),
            "minimum_total": self.minimum_total,
            "minimum_test": self.minimum_test,
            "minimum_per_rating": self.minimum_per_rating,
            "minimum_per_state": self.minimum_per_state,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True, slots=True)
class GradeModelSelection:
    """The model to use plus the disclosure the caller must surface."""

    model: GradeModel
    mode: Literal["fallback", "personalized"]
    personalized: bool
    sufficient: bool
    sufficiency: CalibrationSufficiency
    report: CalibrationReport | None = None
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.mode not in ("fallback", "personalized"):
            raise ValueError("mode must be 'fallback' or 'personalized'")
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "mode": self.mode,
            "personalized": self.personalized,
            "sufficient": self.sufficient,
            "model_id": self.model.model_id,
            "model_version": self.model.model_version,
            "sufficiency": self.sufficiency.to_dict(),
            "report": None if self.report is None else self.report.to_dict(),
            "warnings": list(self.warnings),
        }


def _eligible_observations(
    observations: Iterable[ReviewObservation],
    *,
    exclude_post_reset: bool,
) -> tuple[ReviewObservation, ...]:
    rows = tuple(observations)
    if not exclude_post_reset:
        return rows
    episodes = split_reset_episodes(rows)
    return tuple(
        observation
        for episode in episodes
        if not episode.starts_at_reset
        for observation in episode.observations
    )


def assess_calibration_sufficiency(
    observations: Sequence[ReviewObservation],
    *,
    minimum_total: int = DEFAULT_MINIMUM_TOTAL,
    minimum_test: int = DEFAULT_MINIMUM_TEST,
    minimum_per_rating: int = DEFAULT_MINIMUM_PER_RATING,
    minimum_per_state: int = DEFAULT_MINIMUM_PER_STATE,
    train_fraction: float = 0.6,
    validation_fraction: float = 0.2,
    exclude_post_reset: bool = True,
) -> CalibrationSufficiency:
    """Assess whether the sample clears the personalization guardrail.

    The defaults are deliberately conservative: 300 eligible observations, a
    60-observation test split, 30 per rating, and 50 per state. They are a
    disclosure guardrail, not a claim that the fitted model is accurate at
    exactly these counts. Held-out metrics and their uncertainty remain the
    evidence.
    """
    if min(minimum_total, minimum_test, minimum_per_rating, minimum_per_state) < 1:
        raise ValueError("sufficiency thresholds must be positive")
    eligible = _eligible_observations(
        observations, exclude_post_reset=exclude_post_reset
    )
    rating_counts = Counter(observation.rating.name for observation in eligible)
    state_counts = Counter(
        observation.state_before.name for observation in eligible
    )
    try:
        split = chronological_split(
            eligible,
            train_fraction=train_fraction,
            validation_fraction=validation_fraction,
        )
        test_count = len(split.test)
    except InsufficientBehaviorData:
        test_count = 0

    reasons: list[str] = []
    total = len(eligible)
    if total < minimum_total:
        reasons.append(f"total observations {total} < {minimum_total}")
    if test_count < minimum_test:
        reasons.append(f"test observations {test_count} < {minimum_test}")
    for rating in Rating:
        count = rating_counts.get(rating.name, 0)
        if count < minimum_per_rating:
            reasons.append(
                f"rating {rating.name} observations {count} < {minimum_per_rating}"
            )
    for state in CardState:
        count = state_counts.get(state.name, 0)
        if count < minimum_per_state:
            reasons.append(
                f"state {state.name} observations {count} < {minimum_per_state}"
            )

    return CalibrationSufficiency(
        sufficient=not reasons,
        total_observations=total,
        test_observations=test_count,
        rating_counts={
            rating.name: rating_counts.get(rating.name, 0) for rating in Rating
        },
        state_counts={
            state.name: state_counts.get(state.name, 0) for state in CardState
        },
        minimum_total=minimum_total,
        minimum_test=minimum_test,
        minimum_per_rating=minimum_per_rating,
        minimum_per_state=minimum_per_state,
        reasons=tuple(reasons),
    )


def select_grade_model(
    observations: Sequence[ReviewObservation],
    *,
    personalized_opt_in: bool = False,
    minimum_observations: int = 50,
    minimum_total: int = DEFAULT_MINIMUM_TOTAL,
    minimum_test: int = DEFAULT_MINIMUM_TEST,
    minimum_per_rating: int = DEFAULT_MINIMUM_PER_RATING,
    minimum_per_state: int = DEFAULT_MINIMUM_PER_STATE,
) -> GradeModelSelection:
    """Choose the fallback or the real per-user model under explicit opt-in.

    - ``personalized_opt_in=False`` always returns the generic preset, even when
      the sample is large.
    - ``personalized_opt_in=True`` fits the real model. If the sample is below
      the sufficiency guardrail it still returns the model (the user opted in)
      and adds a ``small_sample_opt_in`` warning with the reasons.
    - If fitting is impossible (too few observations), it returns the fallback
      and a ``personalized_model_unavailable`` warning.
    """
    sufficiency = assess_calibration_sufficiency(
        observations,
        minimum_total=minimum_total,
        minimum_test=minimum_test,
        minimum_per_rating=minimum_per_rating,
        minimum_per_state=minimum_per_state,
    )
    fallback = ProfileGradeModel()
    if not personalized_opt_in:
        return GradeModelSelection(
            model=fallback,
            mode="fallback",
            personalized=False,
            sufficient=sufficiency.sufficient,
            sufficiency=sufficiency,
            warnings=(
                "personalized_model_not_opted_in: using the generic "
                "fsrs 6.6.2 simulation profile; personalized fitting is opt-in.",
            ),
        )

    try:
        model, report = calibrate_grade_model(
            observations,
            source="real",
            minimum_observations=minimum_observations,
        )
    except ExamOptimizerError as exc:
        return GradeModelSelection(
            model=fallback,
            mode="fallback",
            personalized=False,
            sufficient=sufficiency.sufficient,
            sufficiency=sufficiency,
            warnings=(
                "personalized_model_unavailable: "
                f"{type(exc).__name__}: {exc}; using the generic preset.",
            ),
        )

    warnings = list(report.warnings)
    if not sufficiency.sufficient:
        warnings.append(
            "small_sample_opt_in: personalized model enabled by explicit opt-in "
            "although the sample is below the sufficiency guardrail: "
            + "; ".join(sufficiency.reasons)
        )
    return GradeModelSelection(
        model=model,
        mode="personalized",
        personalized=True,
        sufficient=sufficiency.sufficient,
        sufficiency=sufficiency,
        report=report,
        warnings=tuple(warnings),
    )


__all__ = [
    "CalibrationSufficiency",
    "GradeModelSelection",
    "assess_calibration_sufficiency",
    "select_grade_model",
]
