"""Policy-comparison contracts (ADR-0029, POLICY-01, D5).

These DTOs use their own ``POLICY_SCHEMA_VERSION`` so the snapshot and schedule
contracts remain at ``0.1.0``. Policy selection is a ``compare_policies``
argument, not an ``ExamScenario`` field, so scenario serialization and legacy
run IDs are unchanged.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from types import MappingProxyType
from typing import Literal

from .errors import InvalidScenario
from .models import SCHEMA_VERSION, DailyPlan, ScheduleStatus
from .policy_ids import (
    ALL_POLICIES,
    PolicyId,
    canonical_policy_order,
    normalize_policy_id,
)

POLICY_SCHEMA_VERSION = "0.2.0"

ComparisonName = Literal[
    "regular_vs_none",
    "supplemental_vs_regular",
    "optimized_vs_regular",
    "optimized_vs_none",
    "optimized_vs_supplemental",
]

COMPARISON_NAMES: tuple[ComparisonName, ...] = (
    "regular_vs_none",
    "supplemental_vs_regular",
    "optimized_vs_regular",
    "optimized_vs_none",
    "optimized_vs_supplemental",
)

PairingMethod = Literal["paired_index", "independent", "keyed"]


def _finite(value: float, field_name: str, *, nonnegative: bool = False) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise InvalidScenario(f"{field_name} must be finite")
    if nonnegative and number < 0:
        raise InvalidScenario(f"{field_name} must be non-negative")
    return number


def _optional_finite(
    value: float | None, field_name: str, *, nonnegative: bool = False
) -> float | None:
    return None if value is None else _finite(value, field_name, nonnegative=nonnegative)


@dataclass(frozen=True, slots=True)
class PolicyUncertainty:
    """Sampling uncertainty for one policy or one paired difference."""

    method: Literal["none", "paired_index", "independent", "keyed"]
    sample_count: int = 0
    standard_error: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    level: float = 0.95
    paired: bool = False

    def __post_init__(self) -> None:
        if self.sample_count < 0:
            raise InvalidScenario("sample_count must be non-negative")
        if not 0.0 < self.level < 1.0:
            raise InvalidScenario("uncertainty level must be between 0 and 1")
        standard_error = _optional_finite(
            self.standard_error, "standard_error", nonnegative=True
        )
        object.__setattr__(self, "standard_error", standard_error)
        low = _optional_finite(self.ci_low, "ci_low")
        high = _optional_finite(self.ci_high, "ci_high")
        if (low is None) != (high is None):
            raise InvalidScenario("ci_low and ci_high must be provided together")
        if low is not None and high is not None and low > high:
            raise InvalidScenario("ci_low must not exceed ci_high")
        object.__setattr__(self, "ci_low", low)
        object.__setattr__(self, "ci_high", high)

    def to_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "sample_count": self.sample_count,
            "standard_error": self.standard_error,
            "ci_low": self.ci_low,
            "ci_high": self.ci_high,
            "level": self.level,
            "paired": self.paired,
        }


@dataclass(frozen=True, slots=True)
class PolicyProvenance:
    """Engine/model identifiers recorded with one policy result."""

    engine_id: str
    engine_version: str
    memory_model_id: str
    memory_model_version: str
    grade_model_id: str | None = None
    grade_model_version: str | None = None

    def __post_init__(self) -> None:
        for name in ("engine_id", "engine_version", "memory_model_id", "memory_model_version"):
            if not str(getattr(self, name)).strip():
                raise InvalidScenario(f"{name} must not be empty")
        if (self.grade_model_id is None) != (self.grade_model_version is None):
            raise InvalidScenario(
                "grade_model_id and grade_model_version must be provided together"
            )

    def to_dict(self) -> dict[str, object]:
        return {
            "engine_id": self.engine_id,
            "engine_version": self.engine_version,
            "memory_model_id": self.memory_model_id,
            "memory_model_version": self.memory_model_version,
            "grade_model_id": self.grade_model_id,
            "grade_model_version": self.grade_model_version,
        }


@dataclass(frozen=True, slots=True)
class PolicyResult:
    """One policy's recall, workload, uncertainty, and provenance."""

    policy: PolicyId
    status: ScheduleStatus
    weighted_recall: float
    unweighted_recall: float
    mean_terminal_recall: float
    attempts_used: int
    attempts_allowed: int | None
    uncertainty: PolicyUncertainty
    provenance: PolicyProvenance
    time_used_seconds: float | None = None
    time_allowed_seconds: float | None = None
    work_units_used: int | None = None
    work_units_allowed: int | None = None
    attempts_by_day: Mapping[date, int] = field(default_factory=dict)
    daily_schedule: tuple[DailyPlan, ...] = ()
    warnings: tuple[str, ...] = ()
    rollout_recalls: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.policy, PolicyId):
            object.__setattr__(self, "policy", normalize_policy_id(self.policy))
        for name in ("weighted_recall", "unweighted_recall", "mean_terminal_recall"):
            object.__setattr__(
                self, name, _finite(float(getattr(self, name)), name, nonnegative=True)
            )
        if self.attempts_used < 0:
            raise InvalidScenario("attempts_used must be non-negative")
        if self.attempts_allowed is not None and self.attempts_allowed < 0:
            raise InvalidScenario("attempts_allowed must be non-negative")
        if self.attempts_allowed is not None and self.attempts_used > self.attempts_allowed:
            raise InvalidScenario("attempts_used cannot exceed attempts_allowed")
        time_used = _optional_finite(
            self.time_used_seconds, "time_used_seconds", nonnegative=True
        )
        time_allowed = _optional_finite(
            self.time_allowed_seconds, "time_allowed_seconds", nonnegative=True
        )
        if (
            time_used is not None
            and time_allowed is not None
            and time_used > time_allowed
        ):
            raise InvalidScenario("time_used_seconds cannot exceed time_allowed_seconds")
        object.__setattr__(self, "time_used_seconds", time_used)
        object.__setattr__(self, "time_allowed_seconds", time_allowed)
        if self.work_units_used is not None and self.work_units_used < 0:
            raise InvalidScenario("work_units_used must be non-negative")
        if self.work_units_allowed is not None and self.work_units_allowed < 0:
            raise InvalidScenario("work_units_allowed must be non-negative")
        if (
            self.work_units_used is not None
            and self.work_units_allowed is not None
            and self.work_units_used > self.work_units_allowed
        ):
            raise InvalidScenario("work_units_used cannot exceed work_units_allowed")
        by_day = dict(self.attempts_by_day)
        if any(count < 0 for count in by_day.values()):
            raise InvalidScenario("attempts_by_day values must be non-negative")
        object.__setattr__(self, "attempts_by_day", MappingProxyType(by_day))
        object.__setattr__(self, "daily_schedule", tuple(self.daily_schedule))
        object.__setattr__(self, "warnings", tuple(self.warnings))
        if self.rollout_recalls is not None:
            recalls = tuple(
                _finite(value, "rollout recall", nonnegative=True)
                for value in self.rollout_recalls
            )
            if len(recalls) != self.uncertainty.sample_count:
                raise InvalidScenario(
                    "rollout_recalls length must match uncertainty.sample_count"
                )
            object.__setattr__(self, "rollout_recalls", recalls)

    def to_dict(self) -> dict[str, object]:
        return {
            "policy": self.policy.value,
            "status": self.status.value,
            "weighted_recall": self.weighted_recall,
            "unweighted_recall": self.unweighted_recall,
            "mean_terminal_recall": self.mean_terminal_recall,
            "attempts_used": self.attempts_used,
            "attempts_allowed": self.attempts_allowed,
            "time_used_seconds": self.time_used_seconds,
            "time_allowed_seconds": self.time_allowed_seconds,
            "work_units_used": self.work_units_used,
            "work_units_allowed": self.work_units_allowed,
            "attempts_by_day": {
                day.isoformat(): count
                for day, count in sorted(self.attempts_by_day.items())
            },
            "daily_schedule": [day.to_dict() for day in self.daily_schedule],
            "uncertainty": self.uncertainty.to_dict(),
            "provenance": self.provenance.to_dict(),
            "warnings": list(self.warnings),
            "rollout_recalls": (
                list(self.rollout_recalls) if self.rollout_recalls is not None else None
            ),
        }


@dataclass(frozen=True, slots=True)
class PolicyComparisonValue:
    """One signed policy difference, its denominator, and uncertainty."""

    name: ComparisonName
    left: PolicyId
    right: PolicyId
    difference: float
    denominator: PolicyId | None
    relative: float | None
    uncertainty: PolicyUncertainty

    def __post_init__(self) -> None:
        if self.name not in COMPARISON_NAMES:
            raise InvalidScenario(f"unknown comparison name: {self.name!r}")
        if not isinstance(self.left, PolicyId):
            object.__setattr__(self, "left", normalize_policy_id(self.left))
        if not isinstance(self.right, PolicyId):
            object.__setattr__(self, "right", normalize_policy_id(self.right))
        if self.denominator is not None and not isinstance(self.denominator, PolicyId):
            object.__setattr__(
                self, "denominator", normalize_policy_id(self.denominator)
            )
        object.__setattr__(self, "difference", _finite(self.difference, "difference"))
        object.__setattr__(
            self,
            "relative",
            _optional_finite(self.relative, "relative"),
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "left": self.left.value,
            "right": self.right.value,
            "difference": self.difference,
            "denominator": self.denominator.value if self.denominator else None,
            "relative": self.relative,
            "uncertainty": self.uncertainty.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class PolicyComparisonOptions:
    """Comparison-level sampling and pairing settings."""

    evaluation_rollouts: int = 100
    search_rollouts: int = 2
    search_seed: int | None = None
    evaluation_seed: int = 0
    pairing: PairingMethod = "paired_index"
    work_unit_budget: int | None = None
    deadline_seconds: float | None = None

    def __post_init__(self) -> None:
        if self.evaluation_rollouts < 1:
            raise InvalidScenario("evaluation_rollouts must be at least one")
        if self.search_rollouts < 1:
            raise InvalidScenario("search_rollouts must be at least one")
        if self.pairing not in ("paired_index", "independent", "keyed"):
            raise InvalidScenario(f"unknown pairing method: {self.pairing!r}")
        if self.search_seed is not None and self.search_seed < 0:
            raise InvalidScenario("search_seed must be non-negative")
        if self.evaluation_seed < 0:
            raise InvalidScenario("evaluation_seed must be non-negative")
        if self.work_unit_budget is not None and int(self.work_unit_budget) < 1:
            raise InvalidScenario("work_unit_budget must be at least one")
        if self.deadline_seconds is not None:
            _finite(self.deadline_seconds, "deadline_seconds")
            if self.deadline_seconds <= 0.0:
                raise InvalidScenario("deadline_seconds must be positive")

    def to_dict(self) -> dict[str, object]:
        return {
            "evaluation_rollouts": self.evaluation_rollouts,
            "search_rollouts": self.search_rollouts,
            "search_seed": self.search_seed,
            "evaluation_seed": self.evaluation_seed,
            "pairing": self.pairing,
            "work_unit_budget": self.work_unit_budget,
            "deadline_seconds": self.deadline_seconds,
        }


@dataclass(frozen=True, slots=True)
class PolicyComparison:
    """Four-policy results and the five required differences."""

    run_id: str
    scenario_id: str
    snapshot_fingerprint: str
    shared_conditions_fingerprint: str
    policy_results: tuple[PolicyResult, ...]
    comparisons: Mapping[ComparisonName, PolicyComparisonValue | None]
    search_seed: int | None
    evaluation_seed: int
    evaluation_rollouts: int
    search_rollouts: int
    pairing: PairingMethod
    fuzz_preview: bool = False
    fuzz_seed: int | None = None
    warnings: tuple[str, ...] = ()
    primary_comparison: ComparisonName = "optimized_vs_regular"
    schema_version: str = POLICY_SCHEMA_VERSION

    def __post_init__(self) -> None:
        results = tuple(self.policy_results)
        policies = canonical_policy_order(result.policy for result in results)
        if len(policies) != len(results):
            raise InvalidScenario("policy_results contain duplicates")
        object.__setattr__(self, "policy_results", results)
        comparisons = dict(self.comparisons)
        if set(comparisons) != set(COMPARISON_NAMES):
            raise InvalidScenario("comparisons must contain all five comparison names")
        object.__setattr__(self, "comparisons", MappingProxyType(comparisons))
        object.__setattr__(self, "warnings", tuple(self.warnings))
        if self.primary_comparison != "optimized_vs_regular":
            raise InvalidScenario(
                "the primary comparison is fixed as optimized_vs_regular"
            )
        if self.fuzz_seed is not None and self.fuzz_seed < 0:
            raise InvalidScenario("fuzz_seed must be non-negative")
        if self.fuzz_preview != (self.fuzz_seed is not None):
            raise InvalidScenario(
                "fuzz_preview and fuzz_seed must be supplied together"
            )

    @property
    def policies(self) -> tuple[PolicyId, ...]:
        return tuple(result.policy for result in self.policy_results)

    def result_for(self, policy: str | PolicyId) -> PolicyResult | None:
        canonical = normalize_policy_id(policy)
        for result in self.policy_results:
            if result.policy is canonical:
                return result
        return None

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "scenario_id": self.scenario_id,
            "snapshot_fingerprint": self.snapshot_fingerprint,
            "shared_conditions_fingerprint": self.shared_conditions_fingerprint,
            "policies": [policy.value for policy in self.policies],
            "policy_results": [result.to_dict() for result in self.policy_results],
            "comparisons": {
                name: (value.to_dict() if value is not None else None)
                for name, value in self.comparisons.items()
            },
            "primary_comparison": self.primary_comparison,
            "search_seed": self.search_seed,
            "evaluation_seed": self.evaluation_seed,
            "evaluation_rollouts": self.evaluation_rollouts,
            "search_rollouts": self.search_rollouts,
            "pairing": self.pairing,
            "fuzz_preview": self.fuzz_preview,
            "fuzz_seed": self.fuzz_seed,
            "warnings": list(self.warnings),
        }


def default_comparison_names() -> tuple[ComparisonName, ...]:
    """The fixed comparison set, in contract order."""
    return COMPARISON_NAMES


__all__ = [
    "ALL_POLICIES",
    "COMPARISON_NAMES",
    "POLICY_SCHEMA_VERSION",
    "SCHEMA_VERSION",
    "ComparisonName",
    "PairingMethod",
    "PolicyComparison",
    "PolicyComparisonOptions",
    "PolicyComparisonValue",
    "PolicyId",
    "PolicyProvenance",
    "PolicyResult",
    "PolicyUncertainty",
]
