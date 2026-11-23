"""Orchestration contracts: scenario comparison, workload frontier, allocation."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from hashlib import sha256
from types import MappingProxyType
from typing import Literal

from .errors import InvalidScenario
from .models import ScheduleStatus
from .policy import PolicyComparison
from .policy_ids import PolicyId, normalize_policy_id

ORCHESTRATION_SCHEMA_VERSION = "0.1.0"
TargetKind = Literal[
    "delta_expected_cards",
    "delta_fraction_of_regular",
    "final_expected_cards",
]


@dataclass(frozen=True, slots=True)
class ScenarioComparison:
    """One policy comparison per requested scenario, from one snapshot."""

    snapshot_fingerprint: str
    scenario_results: tuple[PolicyComparison, ...]
    warnings: tuple[str, ...] = ()
    schema_version: str = ORCHESTRATION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        results = tuple(self.scenario_results)
        ids = [result.scenario_id for result in results]
        if len(ids) != len(set(ids)):
            raise InvalidScenario("scenario_ids must be unique")
        object.__setattr__(self, "scenario_results", results)
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def result_for(self, scenario_id: str) -> PolicyComparison | None:
        for result in self.scenario_results:
            if result.scenario_id == scenario_id:
                return result
        return None

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "snapshot_fingerprint": self.snapshot_fingerprint,
            "scenario_results": [result.to_dict() for result in self.scenario_results],
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True, slots=True)
class WorkloadTarget:
    """The inverse-workload target; defaults to the optimizer-vs-regular delta."""

    kind: TargetKind = "delta_expected_cards"
    value: float = 0.0
    policy: PolicyId = PolicyId.FULLY_OPTIMIZED
    reference_policy: PolicyId = PolicyId.REGULAR_FSRS

    def __post_init__(self) -> None:
        if self.kind not in (
            "delta_expected_cards",
            "delta_fraction_of_regular",
            "final_expected_cards",
        ):
            raise InvalidScenario(f"unknown workload target kind: {self.kind!r}")
        object.__setattr__(self, "value", float(self.value))
        if not math.isfinite(self.value):
            raise InvalidScenario("target value must be finite")
        object.__setattr__(self, "policy", normalize_policy_id(self.policy))
        object.__setattr__(
            self, "reference_policy", normalize_policy_id(self.reference_policy)
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "value": self.value,
            "policy": self.policy.value,
            "reference_policy": self.reference_policy.value,
        }


@dataclass(frozen=True, slots=True)
class WorkloadSearchSpace:
    """Ascending daily-attempt grid; total capacity scales with allowed days."""

    min_daily_attempts: int = 0
    max_daily_attempts: int = 500
    step: int = 100

    def __post_init__(self) -> None:
        if self.min_daily_attempts < 0:
            raise InvalidScenario("min_daily_attempts must be non-negative")
        if self.max_daily_attempts < self.min_daily_attempts:
            raise InvalidScenario("max_daily_attempts must be at least the minimum")
        if self.step < 1:
            raise InvalidScenario("step must be at least one")

    def daily_values(self) -> tuple[int, ...]:
        values = list(range(self.min_daily_attempts, self.max_daily_attempts + 1, self.step))
        if not values or values[-1] != self.max_daily_attempts:
            values.append(self.max_daily_attempts)
        return tuple(values)


@dataclass(frozen=True, slots=True)
class WorkloadFrontierPoint:
    daily_attempt_cap: int
    total_attempt_cap: int
    policy_recalls: Mapping[str, float]
    target_value: float | None
    meets_target: bool

    def __post_init__(self) -> None:
        if self.daily_attempt_cap < 0 or self.total_attempt_cap < 0:
            raise InvalidScenario("workload caps must be non-negative")
        object.__setattr__(
            self, "policy_recalls", MappingProxyType(dict(self.policy_recalls))
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "daily_attempt_cap": self.daily_attempt_cap,
            "total_attempt_cap": self.total_attempt_cap,
            "policy_recalls": dict(sorted(self.policy_recalls.items())),
            "target_value": self.target_value,
            "meets_target": self.meets_target,
        }


@dataclass(frozen=True, slots=True)
class WorkloadFrontier:
    target: WorkloadTarget
    points: tuple[WorkloadFrontierPoint, ...]
    minimum_feasible: WorkloadFrontierPoint | None
    bracket_low: int | None
    bracket_high: int | None
    status: ScheduleStatus
    warnings: tuple[str, ...] = ()
    schema_version: str = ORCHESTRATION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "points", tuple(self.points))
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "target": self.target.to_dict(),
            "points": [point.to_dict() for point in self.points],
            "minimum_feasible": (
                self.minimum_feasible.to_dict() if self.minimum_feasible else None
            ),
            "bracket_low": self.bracket_low,
            "bracket_high": self.bracket_high,
            "status": self.status.value,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True, slots=True)
class AllocationResult:
    """New-card allocation is unsupported until a pool and first-learning model exist."""

    status: ScheduleStatus
    reason: str
    warnings: tuple[str, ...] = ()
    schema_version: str = ORCHESTRATION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise InvalidScenario("allocation reason must not be empty")
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "status": self.status.value,
            "reason": self.reason,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True, slots=True)
class ProgressLedger:
    """Actual completed reviews and consumed capacity supplied by the application.

    ``to_dict``/``from_dict`` support persistence at the orchestration schema
    version; unknown additive keys are ignored on read.
    """

    current_snapshot_fingerprint: str
    completed_review_ids: tuple[str, ...] = ()
    attempts_used_by_study_day: Mapping[date, int] = field(default_factory=dict)
    seconds_used_by_study_day: Mapping[date, float] = field(default_factory=dict)
    committed_new_cards_by_day: Mapping[date, int] = field(default_factory=dict)
    last_real_review_at: datetime | None = None
    existing_plan_id: str | None = None

    def __post_init__(self) -> None:
        if not self.current_snapshot_fingerprint.strip():
            raise InvalidScenario("current_snapshot_fingerprint must not be empty")
        completed = tuple(sorted(str(item) for item in self.completed_review_ids))
        if len(completed) != len(set(completed)):
            raise InvalidScenario("completed_review_ids must be unique")
        object.__setattr__(self, "completed_review_ids", completed)
        attempts = _non_negative_int_map(self.attempts_used_by_study_day, "attempts")
        seconds = _non_negative_float_map(self.seconds_used_by_study_day, "seconds")
        new_cards = _non_negative_int_map(
            self.committed_new_cards_by_day, "committed_new_cards"
        )
        object.__setattr__(self, "attempts_used_by_study_day", MappingProxyType(attempts))
        object.__setattr__(self, "seconds_used_by_study_day", MappingProxyType(seconds))
        object.__setattr__(self, "committed_new_cards_by_day", MappingProxyType(new_cards))
        if self.last_real_review_at is not None and (
            self.last_real_review_at.tzinfo is None
            or self.last_real_review_at.utcoffset() is None
        ):
            raise InvalidScenario("last_real_review_at must be timezone-aware")

    def fingerprint(self) -> str:
        payload = json.dumps(
            self.to_dict(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return sha256(payload.encode("utf-8")).hexdigest()[:16]

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> ProgressLedger:
        """Rebuild a persisted ledger; unknown additive keys are ignored."""
        if not isinstance(payload, Mapping):
            raise InvalidScenario("progress ledger payload must be a JSON object")
        version = payload.get("schema_version", ORCHESTRATION_SCHEMA_VERSION)
        if version != ORCHESTRATION_SCHEMA_VERSION:
            raise InvalidScenario(
                f"unsupported progress ledger schema_version {version!r}; "
                f"expected {ORCHESTRATION_SCHEMA_VERSION!r}"
            )
        fingerprint = payload.get("current_snapshot_fingerprint")
        if not isinstance(fingerprint, str):
            raise InvalidScenario(
                "current_snapshot_fingerprint must be a non-empty string"
            )
        completed = payload.get("completed_review_ids", [])
        if not isinstance(completed, (list, tuple)):
            raise InvalidScenario("completed_review_ids must be a JSON array")
        review_ids: list[str] = []
        for item in completed:
            if not isinstance(item, str) or not item:
                raise InvalidScenario(
                    "completed_review_ids entries must be non-empty strings"
                )
            review_ids.append(item)
        last_review_raw = payload.get("last_real_review_at")
        if last_review_raw is None:
            last_review = None
        elif isinstance(last_review_raw, str):
            try:
                last_review = datetime.fromisoformat(last_review_raw)
            except ValueError as exc:
                raise InvalidScenario(
                    "last_real_review_at must be an ISO-8601 timestamp"
                ) from exc
        else:
            raise InvalidScenario("last_real_review_at must be a string or null")
        existing_plan_id = payload.get("existing_plan_id")
        if existing_plan_id is not None and not isinstance(existing_plan_id, str):
            raise InvalidScenario("existing_plan_id must be a string or null")
        return cls(
            current_snapshot_fingerprint=fingerprint,
            completed_review_ids=tuple(review_ids),
            attempts_used_by_study_day=_int_map_from_payload(
                payload.get("attempts_used_by_study_day", {}),
                "attempts_used_by_study_day",
            ),
            seconds_used_by_study_day=_float_map_from_payload(
                payload.get("seconds_used_by_study_day", {}),
                "seconds_used_by_study_day",
            ),
            committed_new_cards_by_day=_int_map_from_payload(
                payload.get("committed_new_cards_by_day", {}),
                "committed_new_cards_by_day",
            ),
            last_real_review_at=last_review,
            existing_plan_id=existing_plan_id,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": ORCHESTRATION_SCHEMA_VERSION,
            "current_snapshot_fingerprint": self.current_snapshot_fingerprint,
            "completed_review_ids": list(self.completed_review_ids),
            "attempts_used_by_study_day": {
                day.isoformat(): count
                for day, count in sorted(self.attempts_used_by_study_day.items())
            },
            "seconds_used_by_study_day": {
                day.isoformat(): value
                for day, value in sorted(self.seconds_used_by_study_day.items())
            },
            "committed_new_cards_by_day": {
                day.isoformat(): count
                for day, count in sorted(self.committed_new_cards_by_day.items())
            },
            "last_real_review_at": (
                self.last_real_review_at.isoformat()
                if self.last_real_review_at is not None
                else None
            ),
            "existing_plan_id": self.existing_plan_id,
        }


def _non_negative_int_map(value: Mapping[date, int], label: str) -> dict[date, int]:
    result: dict[date, int] = {}
    for day, count in value.items():
        if isinstance(day, datetime) or not isinstance(day, date):
            raise InvalidScenario(f"{label} keys must be dates")
        if count < 0:
            raise InvalidScenario(f"{label} values must be non-negative")
        result[day] = int(count)
    return result


def _non_negative_float_map(value: Mapping[date, float], label: str) -> dict[date, float]:
    result: dict[date, float] = {}
    for day, number in value.items():
        if isinstance(day, datetime) or not isinstance(day, date):
            raise InvalidScenario(f"{label} keys must be dates")
        number = float(number)
        if not math.isfinite(number) or number < 0:
            raise InvalidScenario(f"{label} values must be finite and non-negative")
        result[day] = number
    return result


def _date_key(value: object, label: str) -> date:
    if not isinstance(value, str):
        raise InvalidScenario(f"{label} keys must be ISO-8601 date strings")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise InvalidScenario(
            f"{label} keys must be ISO-8601 date strings"
        ) from exc


def _int_map_from_payload(value: object, label: str) -> dict[date, int]:
    if not isinstance(value, Mapping):
        raise InvalidScenario(f"{label} must be a JSON object")
    result: dict[date, int] = {}
    for key, count in value.items():
        if isinstance(count, bool) or not isinstance(count, int):
            raise InvalidScenario(f"{label} values must be integers")
        result[_date_key(key, label)] = count
    return result


def _float_map_from_payload(value: object, label: str) -> dict[date, float]:
    if not isinstance(value, Mapping):
        raise InvalidScenario(f"{label} must be a JSON object")
    result: dict[date, float] = {}
    for key, number in value.items():
        if isinstance(number, bool) or not isinstance(number, (int, float)):
            raise InvalidScenario(f"{label} values must be numbers")
        result[_date_key(key, label)] = float(number)
    return result


__all__ = [
    "ORCHESTRATION_SCHEMA_VERSION",
    "AllocationResult",
    "ProgressLedger",
    "ScenarioComparison",
    "WorkloadFrontier",
    "WorkloadFrontierPoint",
    "WorkloadSearchSpace",
    "WorkloadTarget",
]
