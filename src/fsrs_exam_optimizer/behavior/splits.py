"""Chronological observation splits for model fitting."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..contracts.behavior import ReviewObservation
from ..contracts.errors import InsufficientBehaviorData, InvalidScenario


@dataclass(frozen=True, slots=True)
class ObservationSplit:
    train: tuple[ReviewObservation, ...]
    validation: tuple[ReviewObservation, ...]
    test: tuple[ReviewObservation, ...]


def chronological_split(
    observations: Sequence[ReviewObservation],
    *,
    train_fraction: float = 0.6,
    validation_fraction: float = 0.2,
) -> ObservationSplit:
    """Split by review time; never let later observations train the model."""
    if not 0 < train_fraction < 1:
        raise InvalidScenario("train_fraction must be between 0 and 1")
    if not 0 <= validation_fraction < 1:
        raise InvalidScenario("validation_fraction must be between 0 and 1")
    if train_fraction + validation_fraction >= 1:
        raise InvalidScenario("train and validation fractions must leave a test split")
    ordered = tuple(
        sorted(
            observations,
            key=lambda item: (
                item.review_time,
                item.card_id,
                int(item.rating),
                item.study_day,
            ),
        )
    )
    if len(ordered) < 3:
        raise InsufficientBehaviorData("at least three observations are required")
    train_end = max(1, int(len(ordered) * train_fraction))
    validation_end = max(
        train_end + 1,
        int(len(ordered) * (train_fraction + validation_fraction)),
    )
    if validation_end >= len(ordered):
        validation_end = len(ordered) - 1
    split = ObservationSplit(
        train=ordered[:train_end],
        validation=ordered[train_end:validation_end],
        test=ordered[validation_end:],
    )
    if not split.validation or not split.test:
        raise InsufficientBehaviorData(
            "the chronological split must leave non-empty validation and test sets"
        )
    return split
