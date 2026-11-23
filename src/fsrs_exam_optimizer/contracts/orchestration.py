"""Orchestration contracts: scenario comparison, workload frontier, allocation."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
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


__all__ = [
    "ORCHESTRATION_SCHEMA_VERSION",
    "AllocationResult",
    "ScenarioComparison",
    "WorkloadFrontier",
    "WorkloadFrontierPoint",
    "WorkloadSearchSpace",
    "WorkloadTarget",
]
