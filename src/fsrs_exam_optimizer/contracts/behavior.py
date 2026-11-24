"""Behavior-model contracts: observations and calibration reports.

These DTOs carry no application ORM types. The calibration label is declared by
the caller; the fitter refuses real-history fits until SLICE-07B gates them.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from enum import IntEnum, StrEnum
from types import MappingProxyType
from typing import Literal, TypeVar

from ..contracts.errors import InvalidScenario
from ..contracts.models import CardState, Rating

CALIBRATION_SCHEMA_VERSION = "0.1.0"
DURATION_SCHEMA_VERSION = "0.1.0"

_EnumT = TypeVar("_EnumT", bound=IntEnum)


def _payload_required(payload: Mapping[str, object], key: str) -> object:
    if key not in payload:
        raise InvalidScenario(f"observation is missing required field {key!r}")
    return payload[key]


def _payload_str(payload: Mapping[str, object], key: str) -> str:
    value = _payload_required(payload, key)
    if not isinstance(value, str):
        raise InvalidScenario(f"observation field {key!r} must be a string")
    return value


def _payload_optional_str(payload: Mapping[str, object], key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidScenario(f"observation field {key!r} must be a string or null")
    return value


def _payload_optional_int(payload: Mapping[str, object], key: str) -> int | None:
    value = payload.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidScenario(f"observation field {key!r} must be an integer or null")
    return value


def _payload_int_or_default(
    payload: Mapping[str, object], key: str, default: int
) -> int:
    value = payload.get(key)
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidScenario(f"observation field {key!r} must be an integer")
    return value


def _payload_optional_float(payload: Mapping[str, object], key: str) -> float | None:
    value = payload.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidScenario(f"observation field {key!r} must be a number or null")
    return float(value)


def _payload_datetime(payload: Mapping[str, object], key: str) -> datetime:
    value = _payload_required(payload, key)
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError as exc:
            raise InvalidScenario(
                f"observation field {key!r} must be an ISO-8601 timestamp"
            ) from exc
    raise InvalidScenario(f"observation field {key!r} must be an ISO-8601 timestamp")


def _payload_date(payload: Mapping[str, object], key: str) -> date:
    value = _payload_required(payload, key)
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise InvalidScenario(
                f"observation field {key!r} must be an ISO-8601 date"
            ) from exc
    raise InvalidScenario(f"observation field {key!r} must be an ISO-8601 date")


def _payload_enum(
    enum_type: type[_EnumT], payload: Mapping[str, object], key: str
) -> _EnumT:
    value = _payload_required(payload, key)
    if isinstance(value, str):
        try:
            return enum_type.__members__[value]
        except KeyError as exc:
            raise InvalidScenario(
                f"observation field {key!r} must be a {enum_type.__name__} name"
            ) from exc
    if isinstance(value, int) and not isinstance(value, bool):
        try:
            return enum_type(value)
        except ValueError as exc:
            raise InvalidScenario(
                f"observation field {key!r} must be a valid {enum_type.__name__}"
            ) from exc
    raise InvalidScenario(
        f"observation field {key!r} must be a {enum_type.__name__} name or value"
    )


class CalibrationLabel(StrEnum):
    SYNTHETIC = "synthetic_calibration"
    EXTERNAL = "external_corpus_calibration"
    PERSONALIZED = "personalized_calibration"
    FALLBACK = "fallback"


class DurationModelLabel(StrEnum):
    """Descriptive duration summaries; never a calibrated time budget."""

    EXPLORATORY = "exploratory_duration_model"


@dataclass(frozen=True, slots=True)
class ReviewObservation:
    """One historical review used for model fitting or calibration."""

    card_id: str
    review_time: datetime
    study_day: date
    rating: Rating
    state_before: CardState
    state_after: CardState
    sequence: int | None = None
    log_id: str | None = None
    step_before: int | None = None
    step_after: int | None = None
    stability_before: float | None = None
    stability_after: float | None = None
    difficulty_before: float | None = None
    difficulty_after: float | None = None
    elapsed_study_days: int = 0
    elapsed_engine_days: int = 0
    scheduled_interval_days: int | None = None
    scheduled_interval_seconds: int | None = None
    duration_ms: int | None = None
    preset_version: int | None = None
    parameters_hash: str | None = None
    effective_desired_retention: float | None = None
    timezone: str | None = None
    day_start_hour: int | None = None
    source_kind: str | None = None

    def __post_init__(self) -> None:
        if not self.card_id.strip():
            raise InvalidScenario("card_id must not be empty")
        if self.review_time.tzinfo is None or self.review_time.utcoffset() is None:
            raise InvalidScenario("review_time must be timezone-aware")
        if self.sequence is not None and self.sequence < 0:
            raise InvalidScenario("sequence must be non-negative")
        if self.log_id is not None and not self.log_id.strip():
            raise InvalidScenario("log_id must not be empty when supplied")
        if self.elapsed_study_days < 0 or self.elapsed_engine_days < 0:
            raise InvalidScenario("elapsed days must be non-negative")
        for name in (
            "scheduled_interval_days",
            "scheduled_interval_seconds",
            "duration_ms",
            "preset_version",
        ):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise InvalidScenario(f"{name} must be non-negative")
        if self.effective_desired_retention is not None and not (
            0 < self.effective_desired_retention < 1
        ):
            raise InvalidScenario("effective_desired_retention must be between 0 and 1")
        if self.day_start_hour is not None and not 0 <= self.day_start_hour <= 23:
            raise InvalidScenario("day_start_hour must be between 0 and 23")

    def to_dict(self) -> dict[str, object]:
        return {
            "card_id": self.card_id,
            "review_time": self.review_time.isoformat(),
            "study_day": self.study_day.isoformat(),
            "rating": self.rating.name,
            "state_before": self.state_before.name,
            "state_after": self.state_after.name,
            "sequence": self.sequence,
            "log_id": self.log_id,
            "step_before": self.step_before,
            "step_after": self.step_after,
            "stability_before": self.stability_before,
            "stability_after": self.stability_after,
            "difficulty_before": self.difficulty_before,
            "difficulty_after": self.difficulty_after,
            "elapsed_study_days": self.elapsed_study_days,
            "elapsed_engine_days": self.elapsed_engine_days,
            "scheduled_interval_days": self.scheduled_interval_days,
            "scheduled_interval_seconds": self.scheduled_interval_seconds,
            "duration_ms": self.duration_ms,
            "preset_version": self.preset_version,
            "parameters_hash": self.parameters_hash,
            "effective_desired_retention": self.effective_desired_retention,
            "timezone": self.timezone,
            "day_start_hour": self.day_start_hour,
            "source_kind": self.source_kind,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> ReviewObservation:
        """Rebuild an observation from the exact :meth:`to_dict` JSON shape.

        Enum fields accept their names (``"GOOD"``) or integer values. Unknown
        additive keys are ignored; ``__post_init__`` performs the invariant
        checks, including that ``review_time`` is timezone-aware.
        """
        if not isinstance(payload, Mapping):
            raise InvalidScenario("observation payload must be a mapping")
        return cls(
            card_id=_payload_str(payload, "card_id"),
            review_time=_payload_datetime(payload, "review_time"),
            study_day=_payload_date(payload, "study_day"),
            rating=_payload_enum(Rating, payload, "rating"),
            state_before=_payload_enum(CardState, payload, "state_before"),
            state_after=_payload_enum(CardState, payload, "state_after"),
            sequence=_payload_optional_int(payload, "sequence"),
            log_id=_payload_optional_str(payload, "log_id"),
            step_before=_payload_optional_int(payload, "step_before"),
            step_after=_payload_optional_int(payload, "step_after"),
            stability_before=_payload_optional_float(payload, "stability_before"),
            stability_after=_payload_optional_float(payload, "stability_after"),
            difficulty_before=_payload_optional_float(payload, "difficulty_before"),
            difficulty_after=_payload_optional_float(payload, "difficulty_after"),
            elapsed_study_days=_payload_int_or_default(
                payload, "elapsed_study_days", 0
            ),
            elapsed_engine_days=_payload_int_or_default(
                payload, "elapsed_engine_days", 0
            ),
            scheduled_interval_days=_payload_optional_int(
                payload, "scheduled_interval_days"
            ),
            scheduled_interval_seconds=_payload_optional_int(
                payload, "scheduled_interval_seconds"
            ),
            duration_ms=_payload_optional_int(payload, "duration_ms"),
            preset_version=_payload_optional_int(payload, "preset_version"),
            parameters_hash=_payload_optional_str(payload, "parameters_hash"),
            effective_desired_retention=_payload_optional_float(
                payload, "effective_desired_retention"
            ),
            timezone=_payload_optional_str(payload, "timezone"),
            day_start_hour=_payload_optional_int(payload, "day_start_hour"),
            source_kind=_payload_optional_str(payload, "source_kind"),
        )


@dataclass(frozen=True, slots=True)
class ObservationEpisode:
    """One uninterrupted history episode for one card.

    A new episode starts at an initial introduction or at a detected reset
    (``state_before == NEW`` after prior observations, or a restarted
    ``sequence``). Calibration must never train across an episode boundary.
    """

    card_id: str
    index: int
    observations: tuple[ReviewObservation, ...]
    starts_at_reset: bool = False

    def __post_init__(self) -> None:
        if not self.card_id.strip():
            raise InvalidScenario("card_id must not be empty")
        if self.index < 0:
            raise InvalidScenario("episode index must be non-negative")
        observations = tuple(self.observations)
        if not observations:
            raise InvalidScenario("an episode must contain observations")
        if any(item.card_id != self.card_id for item in observations):
            raise InvalidScenario("episode observations must share one card_id")
        object.__setattr__(self, "observations", observations)


@dataclass(frozen=True, slots=True)
class CalibrationBin:
    """One reliability bin for the binary Again probability."""

    index: int
    lower: float
    upper: float
    count: int
    mean_predicted: float
    observed_frequency: float

    def __post_init__(self) -> None:
        if self.index < 0 or not 0 <= self.lower <= self.upper <= 1:
            raise InvalidScenario("invalid calibration bin bounds")
        if self.count < 0:
            raise InvalidScenario("calibration bin count must be non-negative")
        if not 0 <= self.mean_predicted <= 1 or not 0 <= self.observed_frequency <= 1:
            raise InvalidScenario("calibration frequencies must be between 0 and 1")

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "lower": self.lower,
            "upper": self.upper,
            "count": self.count,
            "mean_predicted": self.mean_predicted,
            "observed_frequency": self.observed_frequency,
        }


@dataclass(frozen=True, slots=True)
class CalibrationReport:
    """Held-out calibration metrics for a fitted grade model."""

    label: CalibrationLabel
    source: Literal["synthetic", "real", "external"]
    personalized: bool
    model_id: str
    model_version: str
    artifact_hash: str
    train_count: int
    validation_count: int
    test_count: int
    validation_log_loss: float
    validation_brier: float
    test_log_loss: float
    test_brier: float
    bins: tuple[CalibrationBin, ...]
    coverage_by_state: Mapping[str, int]
    warnings: tuple[str, ...] = ()
    schema_version: str = CALIBRATION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if min(self.train_count, self.validation_count, self.test_count) < 0:
            raise InvalidScenario("split counts must be non-negative")
        for name in ("validation_log_loss", "validation_brier", "test_log_loss", "test_brier"):
            value = float(getattr(self, name))
            if not math.isfinite(value):
                raise InvalidScenario(f"{name} must be finite")
        object.__setattr__(self, "bins", tuple(self.bins))
        object.__setattr__(
            self, "coverage_by_state", MappingProxyType(dict(self.coverage_by_state))
        )
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "label": self.label.value,
            "source": self.source,
            "personalized": self.personalized,
            "model_id": self.model_id,
            "model_version": self.model_version,
            "artifact_hash": self.artifact_hash,
            "train_count": self.train_count,
            "validation_count": self.validation_count,
            "test_count": self.test_count,
            "validation_log_loss": self.validation_log_loss,
            "validation_brier": self.validation_brier,
            "test_log_loss": self.test_log_loss,
            "test_brier": self.test_brier,
            "bins": [item.to_dict() for item in self.bins],
            "coverage_by_state": dict(sorted(self.coverage_by_state.items())),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True, slots=True)
class DurationSummary:
    """Descriptive millisecond distribution for positive duration samples.

    ``mu_log``/``sigma_log`` describe ``ln(duration_ms)`` and are present only
    when at least two positive samples exist.
    """

    count: int
    mean_ms: float
    median_ms: float
    p90_ms: float
    mu_log: float | None = None
    sigma_log: float | None = None

    def __post_init__(self) -> None:
        if self.count < 1:
            raise InvalidScenario("a duration summary needs at least one sample")
        for name in ("mean_ms", "median_ms", "p90_ms"):
            value = float(getattr(self, name))
            if not math.isfinite(value) or value < 0:
                raise InvalidScenario(f"{name} must be finite and non-negative")
        if (self.mu_log is None) != (self.sigma_log is None):
            raise InvalidScenario("mu_log and sigma_log must be set together")
        if self.mu_log is not None and not math.isfinite(self.mu_log):
            raise InvalidScenario("mu_log must be finite")
        if self.sigma_log is not None and (
            not math.isfinite(self.sigma_log) or self.sigma_log < 0
        ):
            raise InvalidScenario("sigma_log must be finite and non-negative")

    def to_dict(self) -> dict[str, object]:
        return {
            "count": self.count,
            "mean_ms": self.mean_ms,
            "median_ms": self.median_ms,
            "p90_ms": self.p90_ms,
            "mu_log": self.mu_log,
            "sigma_log": self.sigma_log,
        }


@dataclass(frozen=True, slots=True)
class DurationCell:
    """One ``(state_before, rating)`` duration cell with fallback status."""

    state_before: CardState
    rating: Rating
    sample_count: int
    qualified: bool
    uses_global_fallback: bool
    summary: DurationSummary

    def __post_init__(self) -> None:
        if self.sample_count < 0:
            raise InvalidScenario("duration cell sample_count must be non-negative")
        if self.qualified == self.uses_global_fallback:
            raise InvalidScenario(
                "a qualified duration cell cannot use the global fallback"
            )
        if self.qualified and self.summary.count != self.sample_count:
            raise InvalidScenario(
                "a qualified duration cell summary must match its sample_count"
            )

    def to_dict(self) -> dict[str, object]:
        return {
            "state_before": self.state_before.name,
            "rating": self.rating.name,
            "sample_count": self.sample_count,
            "qualified": self.qualified,
            "uses_global_fallback": self.uses_global_fallback,
            "summary": self.summary.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class DurationModelReport:
    """Aggregate-only output of the exploratory duration model (ANKI-03).

    ``time_budget_supported`` is fixed to false: ADR-0015 keeps review-time
    caps unsupported, and this report must never be read as an admission rule.
    """

    label: DurationModelLabel
    source: Literal["synthetic", "external"]
    personalized: bool
    model_id: str
    model_version: str
    artifact_hash: str
    observation_count: int
    duration_count: int
    missing_duration_count: int
    nonpositive_duration_count: int
    minimum_samples: int
    global_summary: DurationSummary
    cells: tuple[DurationCell, ...]
    warnings: tuple[str, ...] = ()
    time_budget_supported: bool = False
    schema_version: str = DURATION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        for name in (
            "observation_count",
            "duration_count",
            "missing_duration_count",
            "nonpositive_duration_count",
        ):
            if getattr(self, name) < 0:
                raise InvalidScenario(f"{name} must be non-negative")
        if (
            self.duration_count
            + self.missing_duration_count
            + self.nonpositive_duration_count
            != self.observation_count
        ):
            raise InvalidScenario("duration counts must sum to observation_count")
        if self.minimum_samples < 1:
            raise InvalidScenario("minimum_samples must be at least 1")
        if self.time_budget_supported:
            raise InvalidScenario(
                "time admission is unsupported (ADR-0015); drop the duration "
                "report's time_budget_supported flag"
            )
        object.__setattr__(self, "cells", tuple(self.cells))
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "label": self.label.value,
            "source": self.source,
            "personalized": self.personalized,
            "model_id": self.model_id,
            "model_version": self.model_version,
            "artifact_hash": self.artifact_hash,
            "observation_count": self.observation_count,
            "duration_count": self.duration_count,
            "missing_duration_count": self.missing_duration_count,
            "nonpositive_duration_count": self.nonpositive_duration_count,
            "minimum_samples": self.minimum_samples,
            "global_summary": self.global_summary.to_dict(),
            "cells": [cell.to_dict() for cell in self.cells],
            "warnings": list(self.warnings),
            "time_budget_supported": self.time_budget_supported,
        }


__all__ = [
    "CALIBRATION_SCHEMA_VERSION",
    "DURATION_SCHEMA_VERSION",
    "CalibrationBin",
    "CalibrationLabel",
    "CalibrationReport",
    "DurationCell",
    "DurationModelLabel",
    "DurationModelReport",
    "DurationSummary",
    "ObservationEpisode",
    "ReviewObservation",
]
