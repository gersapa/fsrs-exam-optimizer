"""Fallback grade model built from ``fsrs-full``'s documented profile defaults.

This model is deliberately uncalibrated: it reproduces the generic learner
profile shipped by ``fsrs 6.6.2`` (via ``fsrs-full`` 0.4.x), with the REVIEW
fallback ``P(Again) = 1 - R`` and a Hard/Good/Easy split proportional to ``R``.
It is not a personalized behavior model and is labelled as such in results.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from fsrs_core import __version__ as fsrs_core_version
from fsrs_core.domain.simulation import SimulationProfile

from ..contracts.behavior import CalibrationLabel
from ..contracts.models import (
    CardMemoryState,
    CardState,
    PresetConfig,
    Rating,
)
from ..ports.memory import MemoryModel

RATING_ORDER = (Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY)


class ProfileGradeModel:
    """State-aware fallback probabilities from the engine's simulation profile."""

    model_id = "fsrs_profile_defaults"
    model_version = f"fsrs-6.6.2 defaults via fsrs-full {fsrs_core_version}"
    label = CalibrationLabel.FALLBACK
    personalized = False
    calibrated = False

    def __init__(self, profile: SimulationProfile | None = None) -> None:
        self._profile = profile if profile is not None else SimulationProfile()

    def probabilities(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
        memory_model: MemoryModel,
        previous_rating: Rating | None = None,
    ) -> Mapping[Rating, float]:
        if card.state is CardState.NEW:
            values = self._profile.first_rating_prob
        elif card.state is CardState.REVIEW:
            recall = memory_model.retrievability(card, at, preset)
            recall = min(1.0, max(0.0, recall))
            again = 1.0 - recall
            hard, good, easy = self._profile.review_rating_prob
            return {
                Rating.AGAIN: again,
                Rating.HARD: recall * hard,
                Rating.GOOD: recall * good,
                Rating.EASY: recall * easy,
            }
        else:
            matrix = (
                self._profile.relearning_step_transitions
                if card.state is CardState.RELEARNING
                else self._profile.learning_step_transitions
            )
            row = 0 if previous_rating is None else min(int(previous_rating) - 1, len(matrix) - 1)
            values = matrix[row]
        return {
            rating: float(value)
            for rating, value in zip(RATING_ORDER, values, strict=True)
        }
