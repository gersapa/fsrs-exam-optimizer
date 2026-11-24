"""Simple state/step-stratified grade model with additive smoothing.

This is a behavior-frequency model over state/learning-step buckets, not an
FSRS transition model. It can be fitted on synthetic, labelled external, or
the user's own reset-safe ``fsrs_cards`` history (SLICE-07B, ADR-0037). Real
fits are single-user and sample-size limited; they are never population-level
or FSRS transition calibration.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import datetime
from hashlib import sha256
from types import MappingProxyType

from ..contracts.behavior import CalibrationLabel, ReviewObservation
from ..contracts.errors import InsufficientBehaviorData, InvalidScenario
from ..contracts.models import CardMemoryState, CardState, PresetConfig, Rating
from ..ports.memory import MemoryModel

RATINGS = (Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY)
MODEL_ID = "fitted_state_rating_v1"
MODEL_VERSION = "0.1.0"

_PRIORS: Mapping[CardState, tuple[float, float, float, float]] = {
    CardState.NEW: (0.24, 0.094, 0.495, 0.171),
    CardState.LEARNING: (0.30, 0.10, 0.50, 0.10),
    CardState.REVIEW: (0.20, 0.20, 0.50, 0.10),
    CardState.RELEARNING: (0.25, 0.15, 0.50, 0.10),
}


def _step_key(state: CardState, step: int | None) -> str:
    if state in (CardState.LEARNING, CardState.RELEARNING):
        return f"{state.name}:{min(step or 0, 2)}"
    return state.name


def _observation_key(observation: ReviewObservation) -> str:
    return _step_key(observation.state_before, observation.step_before)


def _normalized(values: Sequence[float]) -> dict[Rating, float]:
    total = sum(values)
    if total <= 0:
        raise InvalidScenario("grade probabilities must have positive total")
    return {
        rating: float(value) / total
        for rating, value in zip(RATINGS, values, strict=True)
    }


class FittedGradeModel:
    """A state/step lookup table that conforms to the ``GradeModel`` port."""

    model_id = MODEL_ID
    model_version = MODEL_VERSION

    def __init__(
        self,
        *,
        by_key: Mapping[str, Mapping[Rating, float]],
        by_state: Mapping[str, Mapping[Rating, float]],
        global_probabilities: Mapping[Rating, float],
        counts: Mapping[str, Mapping[str, int]],
        label: CalibrationLabel,
        prior_strength: float,
        train_count: int,
    ) -> None:
        self._by_key = MappingProxyType(
            {
                key: MappingProxyType(dict(value))
                for key, value in by_key.items()
            }
        )
        self._by_state = MappingProxyType(
            {
                key: MappingProxyType(dict(value))
                for key, value in by_state.items()
            }
        )
        self._global = MappingProxyType(dict(global_probabilities))
        self._counts = MappingProxyType(
            {
                key: MappingProxyType(dict(value))
                for key, value in counts.items()
            }
        )
        self.label = label
        self.prior_strength = float(prior_strength)
        self.train_count = train_count

    def probabilities_for(
        self,
        state: CardState,
        step: int | None = None,
    ) -> Mapping[Rating, float]:
        key = _step_key(state, step)
        if key in self._by_key:
            return self._by_key[key]
        if state.name in self._by_state:
            return self._by_state[state.name]
        return self._global

    def probabilities(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
        memory_model: MemoryModel,
        previous_rating: Rating | None = None,
    ) -> Mapping[Rating, float]:
        return self.probabilities_for(card.state, card.step)

    @property
    def artifact_hash(self) -> str:
        payload = json.dumps(
            self.to_dict(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return sha256(payload.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, object]:
        return {
            "model_id": self.model_id,
            "model_version": self.model_version,
            "label": self.label.value,
            "prior_strength": self.prior_strength,
            "train_count": self.train_count,
            "by_key": {
                key: {rating.name: value for rating, value in sorted(probs.items())}
                for key, probs in sorted(self._by_key.items())
            },
            "by_state": {
                key: {rating.name: value for rating, value in sorted(probs.items())}
                for key, probs in sorted(self._by_state.items())
            },
            "global": {
                rating.name: value for rating, value in sorted(self._global.items())
            },
            "counts": {
                key: dict(sorted(counts.items()))
                for key, counts in sorted(self._counts.items())
            },
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> FittedGradeModel:
        def parse_probs(value: object) -> dict[str, dict[Rating, float]]:
            if not isinstance(value, Mapping):
                raise InvalidScenario("fitted model probabilities must be an object")
            parsed: dict[str, dict[Rating, float]] = {}
            for key, probs in value.items():
                if not isinstance(key, str) or not isinstance(probs, Mapping):
                    raise InvalidScenario("invalid fitted model probability entry")
                parsed[key] = {
                    Rating[rating_name]: float(prob)
                    for rating_name, prob in probs.items()
                }
            return parsed

        counts_value = payload.get("counts")
        if not isinstance(counts_value, Mapping):
            raise InvalidScenario("fitted model counts must be an object")
        counts = {
            str(key): {str(rating): int(count) for rating, count in value.items()}
            for key, value in counts_value.items()
            if isinstance(value, Mapping)
        }
        global_value = payload.get("global")
        if not isinstance(global_value, Mapping):
            raise InvalidScenario("fitted model global probabilities must be an object")
        global_probs = {
            Rating[name]: float(prob) for name, prob in global_value.items()
        }
        label_value = payload.get("label")
        try:
            label = CalibrationLabel(str(label_value))
        except ValueError as exc:
            raise InvalidScenario(f"unknown calibration label: {label_value!r}") from exc
        return cls(
            by_key=parse_probs(payload.get("by_key")),
            by_state=parse_probs(payload.get("by_state")),
            global_probabilities=global_probs,
            counts=counts,
            label=label,
            prior_strength=float(str(payload.get("prior_strength", 5.0))),
            train_count=int(str(payload.get("train_count", 0))),
        )


def fit_grade_model(
    observations: Sequence[ReviewObservation],
    *,
    source: str = "synthetic",
    prior_strength: float = 5.0,
    minimum_observations: int = 50,
) -> FittedGradeModel:
    """Fit the exploratory state/step frequency model.

    ``source="synthetic"`` fits synthetic observations. ``source="external"``
    fits a labelled same-user external corpus (for example Anki history).
    ``source="real"`` fits this user's reset-safe ``fsrs_cards`` history and is
    labelled personalized (SLICE-07B, ADR-0037). A real fit is single-user and
    sample-size limited; it is not a population model and not FSRS transition
    calibration.
    """
    if source not in ("synthetic", "external", "real"):
        raise InvalidScenario("source must be synthetic, external, or real")
    if source == "external":
        label = CalibrationLabel.EXTERNAL
    elif source == "real":
        label = CalibrationLabel.PERSONALIZED
    else:
        label = CalibrationLabel.SYNTHETIC
    if prior_strength < 0:
        raise InvalidScenario("prior_strength must be non-negative")
    if len(observations) < minimum_observations:
        raise InsufficientBehaviorData(
            f"at least {minimum_observations} observations are required"
        )
    counts: dict[str, dict[str, int]] = {}
    state_counts: dict[str, dict[str, int]] = {}
    global_counts: dict[str, int] = {rating.name: 0 for rating in RATINGS}
    for observation in observations:
        key = _observation_key(observation)
        key_counts = counts.setdefault(key, {rating.name: 0 for rating in RATINGS})
        key_counts[observation.rating.name] += 1
        state_key = observation.state_before.name
        state_counts.setdefault(state_key, {rating.name: 0 for rating in RATINGS})[
            observation.rating.name
        ] += 1
        global_counts[observation.rating.name] += 1

    def smoothed(counting: Mapping[str, int], prior_state: CardState) -> dict[Rating, float]:
        prior = _PRIORS[prior_state]
        total = sum(counting.values())
        if total == 0:
            return _normalized(prior)
        values = [
            counting.get(rating.name, 0) + prior_strength * prior_value
            for rating, prior_value in zip(RATINGS, prior, strict=True)
        ]
        return _normalized(values)

    by_key = {
        key: smoothed(value, _state_for_key(key))
        for key, value in counts.items()
    }
    by_state = {
        state.name: smoothed(state_counts.get(state.name, {}), state)
        for state in CardState
    }
    global_prob = _normalized(
        [
            global_counts[rating.name] + prior_strength * 0.25
            for rating in RATINGS
        ]
    )
    return FittedGradeModel(
        by_key=by_key,
        by_state=by_state,
        global_probabilities=global_prob,
        counts=counts,
        label=label,
        prior_strength=prior_strength,
        train_count=len(observations),
    )


def _state_for_key(key: str) -> CardState:
    state_name = key.split(":", 1)[0]
    return CardState[state_name]


__all__ = [
    "FittedGradeModel",
    "MODEL_ID",
    "MODEL_VERSION",
    "RATINGS",
    "fit_grade_model",
]
