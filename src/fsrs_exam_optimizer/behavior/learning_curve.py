"""Empirical learning curve for the state/step grade model (LEARNING-CURVE-01).

The fixed sufficiency guardrail in :mod:`fsrs_exam_optimizer.behavior.selection`
answers "has the sample cleared a conservative threshold?". This module answers a
different question: "at what amount of history do held-out metrics stop
improving?". It fits the grade model on growing chronological prefixes and scores
each fit on the contiguous block immediately after that prefix.

The curve is descriptive evidence, not a statistical proof. Every point is a
single held-out estimate with no interval, and the history is single-user. The
baseline is a transparent empirical state/rating prior fitted on the same prefix;
it is intentionally *not* the ``ProfileGradeModel`` (which would require a
memory model and snapshot) and is labelled ``empirical_prior`` in the result.

Nothing here changes scheduling, selection, or the calibration pipeline.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from ..contracts.behavior import ReviewObservation
from ..contracts.errors import InsufficientBehaviorData, InvalidScenario
from ..contracts.models import CardState, Rating
from .model import RATINGS, FittedGradeModel, fit_grade_model
from .observations import sort_observations, split_reset_episodes

_EPSILON = 1e-12
BASELINE_LABEL = "empirical_prior"

DEFAULT_MINIMUM_TRAIN = 50
DEFAULT_MINIMUM_EVALUATION = 20
DEFAULT_TOLERANCE = 0.01
DEFAULT_PLATEAU_WINDOW = 3

PointStatus = Literal[
    "evaluated",
    "skipped_train_too_small",
    "skipped_evaluation_too_small",
]


@dataclass(frozen=True, slots=True)
class LearningCurvePoint:
    """One training-prefix / held-out-block measurement.

    ``delta_log_loss`` is ``log_loss - baseline_log_loss``: a **negative** value
    means the fitted model beats the empirical-prior baseline. Skipped points
    carry ``None`` metrics and a ``skipped_*`` status.
    """

    train_count: int
    evaluation_count: int
    log_loss: float | None
    brier: float | None
    baseline_log_loss: float | None
    baseline_brier: float | None
    delta_log_loss: float | None
    status: PointStatus

    def __post_init__(self) -> None:
        if self.train_count < 0 or self.evaluation_count < 0:
            raise InvalidScenario("learning-curve counts must be non-negative")
        metrics = (
            self.log_loss,
            self.brier,
            self.baseline_log_loss,
            self.baseline_brier,
            self.delta_log_loss,
        )
        if self.status == "evaluated":
            if any(value is None for value in metrics):
                raise InvalidScenario("an evaluated point must carry every metric")
            assert self.log_loss is not None
            assert self.baseline_log_loss is not None
            assert self.delta_log_loss is not None
            for name, value in zip(
                ("log_loss", "brier", "baseline_log_loss", "baseline_brier"),
                metrics[:4],
                strict=True,
            ):
                assert value is not None
                if not math.isfinite(value) or value < 0:
                    raise InvalidScenario(f"{name} must be finite and non-negative")
            if not math.isclose(
                self.delta_log_loss,
                self.log_loss - self.baseline_log_loss,
                rel_tol=1e-9,
                abs_tol=1e-12,
            ):
                raise InvalidScenario(
                    "delta_log_loss must equal log_loss - baseline_log_loss"
                )
        elif any(value is not None for value in metrics):
            raise InvalidScenario("a skipped point must not carry metrics")

    def to_dict(self) -> dict[str, object]:
        return {
            "train_count": self.train_count,
            "evaluation_count": self.evaluation_count,
            "log_loss": self.log_loss,
            "brier": self.brier,
            "baseline_log_loss": self.baseline_log_loss,
            "baseline_brier": self.baseline_brier,
            "delta_log_loss": self.delta_log_loss,
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class LearningCurve:
    """Aggregate learning-curve result with a deterministic plateau flag.

    ``plateau`` is true when the trailing ``plateau_window`` evaluated points have
    a log-loss range within ``tolerance``. ``plateau_train_count`` is the start of
    that trailing window, i.e. the smallest train count the plateau covers.
    """

    total_eligible: int
    excluded_post_reset: int
    train_sizes: tuple[int, ...]
    fractions: tuple[float, ...]
    minimum_train: int
    minimum_evaluation: int
    evaluation_block: int | None
    prior_strength: float
    tolerance: float
    plateau_window: int
    points: tuple[LearningCurvePoint, ...]
    plateau: bool
    plateau_train_count: int | None
    baseline: str = BASELINE_LABEL
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.total_eligible < 0 or self.excluded_post_reset < 0:
            raise InvalidScenario("learning-curve counts must be non-negative")
        if self.minimum_train < 1 or self.minimum_evaluation < 1:
            raise InvalidScenario("minimum train/evaluation counts must be positive")
        if self.plateau_window < 2:
            raise InvalidScenario("plateau_window must be at least 2")
        if self.tolerance < 0:
            raise InvalidScenario("tolerance must be non-negative")
        object.__setattr__(self, "train_sizes", tuple(self.train_sizes))
        object.__setattr__(self, "fractions", tuple(self.fractions))
        object.__setattr__(self, "points", tuple(self.points))
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "baseline": self.baseline,
            "total_eligible": self.total_eligible,
            "excluded_post_reset": self.excluded_post_reset,
            "train_sizes": list(self.train_sizes),
            "fractions": list(self.fractions),
            "minimum_train": self.minimum_train,
            "minimum_evaluation": self.minimum_evaluation,
            "evaluation_block": self.evaluation_block,
            "prior_strength": self.prior_strength,
            "tolerance": self.tolerance,
            "plateau_window": self.plateau_window,
            "points": [point.to_dict() for point in self.points],
            "plateau": self.plateau,
            "plateau_train_count": self.plateau_train_count,
            "warnings": list(self.warnings),
        }


def _normalized(values: Sequence[float]) -> dict[Rating, float]:
    total = sum(values)
    if total <= 0:
        raise InvalidScenario("empirical prior probabilities must have positive total")
    return {
        rating: float(value) / total
        for rating, value in zip(RATINGS, values, strict=True)
    }


def _fit_empirical_prior(
    train: Sequence[ReviewObservation],
    *,
    prior_strength: float,
) -> dict[CardState, Mapping[Rating, float]]:
    """A transparent state/rating frequency table with the model's smoothing.

    Each state's rating counts receive ``prior_strength * 0.25`` of uniform mass,
    matching the global smoothing in ``fit_grade_model``. An unobserved state
    falls back to the uniform distribution. This is deliberately simple and is
    **not** a ``ProfileGradeModel``.
    """

    counts: dict[CardState, dict[Rating, int]] = {}
    for observation in train:
        bucket = counts.setdefault(
            observation.state_before, {rating: 0 for rating in RATINGS}
        )
        bucket[observation.rating] += 1

    prior: dict[CardState, Mapping[Rating, float]] = {}
    for state in CardState:
        state_counts = counts.get(state)
        if not state_counts:
            prior[state] = {rating: 1.0 / len(RATINGS) for rating in RATINGS}
            continue
        prior[state] = _normalized(
            [state_counts[rating] + prior_strength * 0.25 for rating in RATINGS]
        )
    return prior


def _log_loss_and_brier(
    observations: Sequence[ReviewObservation],
    probabilities_for: ProbabilityLookup,
) -> tuple[float, float]:
    if not observations:
        raise InsufficientBehaviorData(
            "learning-curve evaluation block must not be empty"
        )
    log_loss = 0.0
    brier = 0.0
    for observation in observations:
        probabilities = probabilities_for(observation)
        observed = observation.rating
        log_loss -= math.log(max(probabilities[observed], _EPSILON))
        brier += sum(
            (probabilities[rating] - (1.0 if rating is observed else 0.0)) ** 2
            for rating in Rating
        )
    count = len(observations)
    return log_loss / count, brier / count


ProbabilityLookup = Callable[[ReviewObservation], Mapping[Rating, float]]


def _model_lookup(model: FittedGradeModel) -> ProbabilityLookup:
    def lookup(observation: ReviewObservation) -> Mapping[Rating, float]:
        return model.probabilities_for(
            observation.state_before, observation.step_before
        )

    return lookup


def _prior_lookup(
    prior: Mapping[CardState, Mapping[Rating, float]],
) -> ProbabilityLookup:
    def lookup(observation: ReviewObservation) -> Mapping[Rating, float]:
        return prior[observation.state_before]

    return lookup


def _eligible(
    observations: Sequence[ReviewObservation],
    *,
    exclude_post_reset: bool,
) -> tuple[tuple[ReviewObservation, ...], int]:
    ordered = sort_observations(observations)
    if not exclude_post_reset:
        return ordered, 0
    episodes = split_reset_episodes(ordered)
    eligible = tuple(
        observation
        for episode in episodes
        if not episode.starts_at_reset
        for observation in episode.observations
    )
    return eligible, len(ordered) - len(eligible)


def _resolve_train_sizes(
    total: int,
    *,
    train_sizes: Sequence[int] | None,
    fractions: Sequence[float] | None,
) -> tuple[tuple[int, ...], tuple[float, ...]]:
    if train_sizes is not None and fractions is not None:
        raise InvalidScenario("pass either train_sizes or fractions, not both")
    if train_sizes is None and fractions is None:
        raise InvalidScenario("train_sizes or fractions is required")
    if train_sizes is not None:
        if not train_sizes:
            raise InvalidScenario("train_sizes must not be empty")
        resolved = set()
        for size in train_sizes:
            if size < 1 or size > total:
                raise InvalidScenario(
                    "each train size must be between 1 and the eligible count"
                )
            resolved.add(size)
        return tuple(sorted(resolved)), ()
    assert fractions is not None
    if not fractions:
        raise InvalidScenario("fractions must not be empty")
    resolved = set()
    for fraction in fractions:
        if not 0 < fraction < 1:
            raise InvalidScenario("each fraction must be between 0 and 1")
        resolved.add(max(1, int(total * fraction)))
    return tuple(sorted(resolved)), tuple(fractions)


def plateau_reached(
    points: Sequence[LearningCurvePoint],
    *,
    tolerance: float = DEFAULT_TOLERANCE,
    window: int = DEFAULT_PLATEAU_WINDOW,
) -> bool:
    """True when the trailing ``window`` evaluated log losses stay within tolerance.

    The check is the range ``max - min`` of the trailing window, so it is
    order-independent, deterministic, and needs no trend fit. Skipped points are
    ignored. Fewer than ``window`` evaluated points is never a plateau.
    """

    if tolerance < 0:
        raise InvalidScenario("tolerance must be non-negative")
    if window < 2:
        raise InvalidScenario("window must be at least 2")
    evaluated = [
        point.log_loss
        for point in points
        if point.status == "evaluated" and point.log_loss is not None
    ]
    if len(evaluated) < window:
        return False
    trailing = evaluated[-window:]
    return (max(trailing) - min(trailing)) <= tolerance


def evaluate_learning_curve(
    observations: Sequence[ReviewObservation],
    *,
    train_sizes: Sequence[int] | None = None,
    fractions: Sequence[float] | None = None,
    minimum_train: int = DEFAULT_MINIMUM_TRAIN,
    minimum_evaluation: int = DEFAULT_MINIMUM_EVALUATION,
    evaluation_block: int | None = None,
    prior_strength: float = 5.0,
    tolerance: float = DEFAULT_TOLERANCE,
    plateau_window: int = DEFAULT_PLATEAU_WINDOW,
    exclude_post_reset: bool = True,
) -> LearningCurve:
    """Fit growing prefixes and score each on the next contiguous block.

    Observations are ordered by the canonical F-10 key. Post-reset episodes are
    excluded by default (``split_reset_episodes``). For train size ``n`` the model
    is fitted on ``ordered[:n]`` and evaluated on the block immediately after it:
    ``ordered[n:n + block]``, where ``block`` is ``evaluation_block`` when given
    and otherwise every remaining observation. No observation trains and
    evaluates in the same point.

    A point is ``skipped_train_too_small`` when ``n < minimum_train`` and
    ``skipped_evaluation_too_small`` when the evaluation block is shorter than
    ``minimum_evaluation``. Empty history raises ``InsufficientBehaviorData``;
    short-but-nonempty history returns skipped points, never fabricated metrics.

    ``delta_log_loss`` is fitted-minus-baseline, so negative beats the baseline.
    """

    if minimum_train < 1 or minimum_evaluation < 1:
        raise InvalidScenario("minimum train/evaluation counts must be positive")
    if evaluation_block is not None and evaluation_block < 1:
        raise InvalidScenario("evaluation_block must be positive when supplied")
    if prior_strength < 0:
        raise InvalidScenario("prior_strength must be non-negative")
    if plateau_window < 2:
        raise InvalidScenario("plateau_window must be at least 2")

    eligible, excluded = _eligible(
        observations, exclude_post_reset=exclude_post_reset
    )
    if not eligible:
        raise InsufficientBehaviorData("no eligible observations for a learning curve")
    total = len(eligible)
    sizes, fraction_values = _resolve_train_sizes(
        total, train_sizes=train_sizes, fractions=fractions
    )

    points: list[LearningCurvePoint] = []
    for train_count in sizes:
        remaining = total - train_count
        block = remaining if evaluation_block is None else min(evaluation_block, remaining)
        evaluation = eligible[train_count : train_count + block]
        if train_count < minimum_train:
            points.append(
                LearningCurvePoint(
                    train_count=train_count,
                    evaluation_count=len(evaluation),
                    log_loss=None,
                    brier=None,
                    baseline_log_loss=None,
                    baseline_brier=None,
                    delta_log_loss=None,
                    status="skipped_train_too_small",
                )
            )
            continue
        if len(evaluation) < minimum_evaluation:
            points.append(
                LearningCurvePoint(
                    train_count=train_count,
                    evaluation_count=len(evaluation),
                    log_loss=None,
                    brier=None,
                    baseline_log_loss=None,
                    baseline_brier=None,
                    delta_log_loss=None,
                    status="skipped_evaluation_too_small",
                )
            )
            continue

        train = eligible[:train_count]
        model = fit_grade_model(
            train, source="real", prior_strength=prior_strength, minimum_observations=1
        )
        prior = _fit_empirical_prior(train, prior_strength=prior_strength)
        log_loss, brier = _log_loss_and_brier(evaluation, _model_lookup(model))
        baseline_log_loss, baseline_brier = _log_loss_and_brier(
            evaluation, _prior_lookup(prior)
        )
        points.append(
            LearningCurvePoint(
                train_count=train_count,
                evaluation_count=len(evaluation),
                log_loss=log_loss,
                brier=brier,
                baseline_log_loss=baseline_log_loss,
                baseline_brier=baseline_brier,
                delta_log_loss=log_loss - baseline_log_loss,
                status="evaluated",
            )
        )

    point_tuple = tuple(points)
    plateau = plateau_reached(
        point_tuple, tolerance=tolerance, window=plateau_window
    )
    evaluated = [point for point in point_tuple if point.status == "evaluated"]
    plateau_train_count = (
        evaluated[-plateau_window].train_count if plateau else None
    )
    warnings = [
        "learning_curve: descriptive only; each point is a single held-out "
        "estimate without an interval and the history is single-user.",
        f"baseline: {BASELINE_LABEL} state/rating smoothing, not ProfileGradeModel "
        "and not an FSRS transition baseline.",
        "held_out_window: the evaluation block is the contiguous remainder after "
        "each prefix, so it shrinks as the prefix grows and mixes training size "
        "with a changing held-out segment; pass evaluation_block to hold its "
        "width fixed.",
    ]
    if excluded:
        warnings.append(
            f"reset_boundaries_detected: {excluded} post-reset observation(s) "
            "excluded (F-01/F-10)."
        )

    return LearningCurve(
        total_eligible=total,
        excluded_post_reset=excluded,
        train_sizes=sizes,
        fractions=fraction_values,
        minimum_train=minimum_train,
        minimum_evaluation=minimum_evaluation,
        evaluation_block=evaluation_block,
        prior_strength=prior_strength,
        tolerance=tolerance,
        plateau_window=plateau_window,
        points=point_tuple,
        plateau=plateau,
        plateau_train_count=plateau_train_count,
        warnings=tuple(warnings),
    )


__all__ = [
    "BASELINE_LABEL",
    "DEFAULT_MINIMUM_EVALUATION",
    "DEFAULT_MINIMUM_TRAIN",
    "DEFAULT_PLATEAU_WINDOW",
    "DEFAULT_TOLERANCE",
    "LearningCurve",
    "LearningCurvePoint",
    "evaluate_learning_curve",
    "plateau_reached",
]
