"""Revision simulator contracts: synthetic collection, options, and requests.

These DTOs describe the inputs of the adaptive revision planner. The synthetic
collection replaces application data: tier A/B/C card counts, FSRS preset values,
and mock deck weights are supplied explicitly so a plan can be produced without a
database. They are not a substitute for an application-built ``MemorySnapshot``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, cast

from .errors import InvalidScenario
from .models import ExamScenario, PresetConfig
from .policy_ids import PolicyId, normalize_policy_id

REVISION_SCHEMA_VERSION = "0.1.0"

RevisionMode = Literal["protect_a", "protect_ab", "protect_ab_maximize_c"]
AbsencePattern = Literal["none", "scattered", "final", "both"]
TimingSearch = Literal["soo", "full_scan"]
RevisionSearchGoal = Literal["workload", "start", "catch_up", "intake", "frontier"]
PreRevisionBasis = Literal["no_study", "regular_fsrs"]

REVISION_MODES: tuple[RevisionMode, ...] = (
    "protect_a",
    "protect_ab",
    "protect_ab_maximize_c",
)
ABSENCE_PATTERNS: tuple[AbsencePattern, ...] = ("none", "scattered", "final", "both")
TIMING_SEARCHES: tuple[TimingSearch, ...] = ("soo", "full_scan")
REVISION_SEARCH_GOALS: tuple[RevisionSearchGoal, ...] = (
    "workload",
    "start",
    "catch_up",
    "intake",
    "frontier",
)
PRE_REVISION_BASES: tuple[PreRevisionBasis, ...] = ("no_study", "regular_fsrs")

DEFAULT_REVISION_STRATEGIES: tuple[PolicyId, ...] = (
    PolicyId.NO_REVIEWS,
    PolicyId.REGULAR_FSRS,
    PolicyId.FSRS_PLUS_OPTIMIZED,
    PolicyId.FULLY_OPTIMIZED,
)
REQUIRED_CARD_COMPARISON_STRATEGIES: tuple[PolicyId, ...] = (
    PolicyId.REGULAR_FSRS,
    PolicyId.FULLY_OPTIMIZED,
)
_TIER_FIELDS: tuple[str, ...] = (
    "studied",
    "unseen",
    "stability_days",
    "difficulty",
    "importance_weight",
    "recall_target",
    "new_recall_goal",
    "coverage_goal",
    "allow_extra_new",
)
_OPTION_FIELDS: tuple[str, ...] = (
    "mode",
    "missed_fraction",
    "pattern",
    "minimum_joint_success",
    "attempt_seconds",
    "search_rollouts",
    "validation_rollouts",
    "seed",
    "regular_new_per_day",
    "additional_new_tiers",
    "new_minimum_recalls",
    "coverage_minimum_recalls",
    "allowed_new_tiers",
    "fixed_protection_quota",
    "timing_search",
)

def _integer(value: object, label: str, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidScenario(f"{label} must be an integer")
    if value < minimum or (maximum is not None and value > maximum):
        bounds = f"from {minimum} to {maximum}" if maximum is not None else f"at least {minimum}"
        raise InvalidScenario(f"{label} must be {bounds}")
    return value


def _number(
    value: object, label: str, minimum: float, maximum: float | None = None
) -> float:
    if isinstance(value, bool):
        raise InvalidScenario(f"{label} must be a number")
    try:
        number = float(cast(float, value))
    except (TypeError, ValueError) as exc:
        raise InvalidScenario(f"{label} must be a number") from exc
    if not math.isfinite(number):
        raise InvalidScenario(f"{label} must be finite")
    if number < minimum or (maximum is not None and number > maximum):
        bounds = f"from {minimum} to {maximum}" if maximum is not None else f"at least {minimum}"
        raise InvalidScenario(f"{label} must be {bounds}")
    return number


def _boolean(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        raise InvalidScenario(f"{label} must be a boolean")
    return value


def _choice(value: object, options: Sequence[str], label: str) -> str:
    if not isinstance(value, str):
        raise InvalidScenario(f"{label} must be a string")
    text = value.strip()
    if text not in options:
        raise InvalidScenario(f"unknown {label}: {value!r}")
    return text


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise InvalidScenario(f"{label} must be a JSON object")
    for key in value:
        if not isinstance(key, str):
            raise InvalidScenario(f"{label} keys must be strings")
    return cast(Mapping[str, object], value)


def _sequence(value: object, label: str) -> Sequence[object]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise InvalidScenario(f"{label} must be a JSON array")
    return value


def _required(data: Mapping[str, object], key: str, label: str) -> object:
    if key not in data:
        raise InvalidScenario(f"missing required {label} field: {key}")
    return data[key]


def _require_all(
    data: Mapping[str, object], keys: Sequence[str], label: str
) -> None:
    """Name every absent field at once, so one round trip is enough to fix a payload."""
    missing = [key for key in keys if key not in data]
    if missing:
        fields = "field" if len(missing) == 1 else "fields"
        raise InvalidScenario(
            f"missing required {label} {fields}: {', '.join(missing)}"
        )


def _tier_list(value: object) -> list[object]:
    tiers = list(_sequence(value, "collection.tiers"))
    if len(tiers) != 3:
        raise InvalidScenario("collection.tiers must contain exactly three tiers")
    return tiers


@dataclass(frozen=True, slots=True)
class RevisionTierSpec:
    """One protection tier: its card population, memory profile, and recall goal."""

    studied: int
    unseen: int
    stability_days: float
    difficulty: float
    importance_weight: float
    recall_target: float | None
    new_recall_goal: float
    coverage_goal: float
    allow_extra_new: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "studied", _integer(self.studied, "studied", 0))
        object.__setattr__(self, "unseen", _integer(self.unseen, "unseen", 0))
        object.__setattr__(
            self, "stability_days", _number(self.stability_days, "stability_days", 0.0)
        )
        if self.stability_days == 0:
            raise InvalidScenario("stability_days must be positive")
        object.__setattr__(self, "difficulty", _number(self.difficulty, "difficulty", 1.0, 10.0))
        object.__setattr__(
            self,
            "importance_weight",
            _number(self.importance_weight, "importance_weight", 1e-6),
        )
        if self.importance_weight == 1e-6:
            raise InvalidScenario("importance_weight must exceed 0.000001")
        if self.recall_target is not None:
            object.__setattr__(
                self, "recall_target", _number(self.recall_target, "recall_target", 0.0, 1.0)
            )
        object.__setattr__(
            self, "new_recall_goal", _number(self.new_recall_goal, "new_recall_goal", 0.0)
        )
        object.__setattr__(
            self, "coverage_goal", _number(self.coverage_goal, "coverage_goal", 0.0)
        )
        object.__setattr__(
            self, "allow_extra_new", _boolean(self.allow_extra_new, "allow_extra_new")
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "studied": self.studied,
            "unseen": self.unseen,
            "stability_days": self.stability_days,
            "difficulty": self.difficulty,
            "importance_weight": self.importance_weight,
            "recall_target": self.recall_target,
            "new_recall_goal": self.new_recall_goal,
            "coverage_goal": self.coverage_goal,
            "allow_extra_new": self.allow_extra_new,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> RevisionTierSpec:
        data = _mapping(payload, "tier")
        _require_all(data, _TIER_FIELDS, "tier")
        target = _required(data, "recall_target", "tier")
        return cls(
            studied=cast(int, _required(data, "studied", "tier")),
            unseen=cast(int, _required(data, "unseen", "tier")),
            stability_days=cast(float, _required(data, "stability_days", "tier")),
            difficulty=cast(float, _required(data, "difficulty", "tier")),
            importance_weight=cast(float, _required(data, "importance_weight", "tier")),
            recall_target=None if target is None else cast(float, target),
            new_recall_goal=cast(float, _required(data, "new_recall_goal", "tier")),
            coverage_goal=cast(float, _required(data, "coverage_goal", "tier")),
            allow_extra_new=cast(bool, _required(data, "allow_extra_new", "tier")),
        )


@dataclass(frozen=True, slots=True)
class SyntheticRevisionCollection:
    """Three tiers, one FSRS preset, and the two deck ids and their weights."""

    tiers: tuple[RevisionTierSpec, RevisionTierSpec, RevisionTierSpec]
    preset: PresetConfig
    subject_id: str
    deck_ids: tuple[str, str]
    deck_weights: tuple[float, float]

    def __post_init__(self) -> None:
        tiers = tuple(self.tiers)
        if len(tiers) != 3:
            raise InvalidScenario("collection.tiers must contain exactly three tiers")
        if any(not isinstance(tier, RevisionTierSpec) for tier in tiers):
            raise InvalidScenario("collection.tiers must contain RevisionTierSpec values")
        object.__setattr__(self, "tiers", tiers)
        if not isinstance(self.preset, PresetConfig):
            raise InvalidScenario("collection.preset must be a PresetConfig")
        if not str(self.subject_id).strip():
            raise InvalidScenario("collection.subject_id must not be empty")
        object.__setattr__(self, "subject_id", str(self.subject_id))
        deck_ids = tuple(str(deck_id) for deck_id in self.deck_ids)
        if len(deck_ids) != 2:
            raise InvalidScenario("collection.deck_ids must contain two deck ids")
        if any(not deck_id.strip() for deck_id in deck_ids):
            raise InvalidScenario("collection.deck_ids must not be empty")
        if deck_ids[0] == deck_ids[1]:
            raise InvalidScenario("collection.deck_ids must be distinct")
        object.__setattr__(self, "deck_ids", deck_ids)
        weights = tuple(
            _number(weight, "deck_weights", 0.0, 10.0) for weight in self.deck_weights
        )
        if len(weights) != 2:
            raise InvalidScenario("collection.deck_weights must contain two weights")
        if not any(weights):
            raise InvalidScenario("at least one mock deck weight must be above zero")
        object.__setattr__(self, "deck_weights", weights)

    @property
    def size(self) -> int:
        return sum(tier.studied + tier.unseen for tier in self.tiers)

    @property
    def studied_sizes(self) -> tuple[int, int, int]:
        return (self.tiers[0].studied, self.tiers[1].studied, self.tiers[2].studied)

    @property
    def unseen_sizes(self) -> tuple[int, int, int]:
        return (self.tiers[0].unseen, self.tiers[1].unseen, self.tiers[2].unseen)

    @property
    def importance_weights(self) -> tuple[float, float, float]:
        return (
            self.tiers[0].importance_weight,
            self.tiers[1].importance_weight,
            self.tiers[2].importance_weight,
        )

    @property
    def deck_factors(self) -> tuple[tuple[str, float], ...]:
        total = sum(self.deck_weights)
        return tuple(
            (deck_id, weight * 2 / total)
            for deck_id, weight in zip(self.deck_ids, self.deck_weights, strict=True)
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "tiers": [tier.to_dict() for tier in self.tiers],
            "preset": self.preset.to_dict(),
            "subject_id": self.subject_id,
            "deck_ids": list(self.deck_ids),
            "deck_weights": list(self.deck_weights),
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> SyntheticRevisionCollection:
        data = _mapping(payload, "collection")
        _require_all(
            data,
            ("tiers", "preset", "subject_id", "deck_ids", "deck_weights"),
            "collection",
        )
        tiers = tuple(
            RevisionTierSpec.from_dict(_mapping(item, "tier"))
            for item in _tier_list(data.get("tiers"))
        )
        preset_payload = _mapping(data.get("preset"), "collection.preset")
        weights = _sequence(
            _required(data, "deck_weights", "collection"), "collection.deck_weights"
        )
        deck_ids = _sequence(
            _required(data, "deck_ids", "collection"), "collection.deck_ids"
        )
        return cls(
            tiers=cast(tuple[RevisionTierSpec, RevisionTierSpec, RevisionTierSpec], tiers),
            preset=PresetConfig.from_dict(preset_payload),
            subject_id=cast(str, _required(data, "subject_id", "collection")),
            deck_ids=(cast(str, deck_ids[0]), cast(str, deck_ids[1])),
            deck_weights=(cast(float, weights[0]), cast(float, weights[1])),
        )


@dataclass(frozen=True, slots=True)
class RevisionOptions:
    """Protection mode, absence model, search effort, and new-card controls."""

    # Decided by the application settings; the library supplies no value.
    mode: RevisionMode
    missed_fraction: float
    pattern: AbsencePattern
    minimum_joint_success: float
    attempt_seconds: int
    search_rollouts: int
    validation_rollouts: int
    seed: int
    regular_new_per_day: int
    additional_new_tiers: tuple[int, ...]
    new_minimum_recalls: tuple[float, float, float]
    coverage_minimum_recalls: tuple[float, float, float]
    allowed_new_tiers: tuple[int, ...] | None
    fixed_protection_quota: float | None
    timing_search: TimingSearch
    # A None sentinel is an explicit choice, not an invented value.
    missed_days: int | None = None
    # Solver-internal flag set by the new-intake search, never by a caller.
    maximize_new_starts: bool = False
    # Opt-in capabilities, inert unless the caller enables them.
    reassess_vital_relearning: bool | None = None
    vital_relearning_after: int | None = None
    reassess_high_yield_relearning: bool | None = None
    high_yield_relearning_after: int | None = None

    def __post_init__(self) -> None:
        mode = _choice(self.mode, REVISION_MODES, "revision mode")
        object.__setattr__(self, "mode", mode)
        object.__setattr__(
            self, "pattern", _choice(self.pattern, ABSENCE_PATTERNS, "absence pattern")
        )
        object.__setattr__(
            self, "timing_search", _choice(self.timing_search, TIMING_SEARCHES, "timing search")
        )
        object.__setattr__(
            self, "missed_fraction", _number(self.missed_fraction, "missed_fraction", 0.0, 1.0)
        )
        if self.missed_days is not None:
            object.__setattr__(
                self, "missed_days", _integer(self.missed_days, "missed_days", 0)
            )
        object.__setattr__(
            self,
            "minimum_joint_success",
            _number(self.minimum_joint_success, "minimum_joint_success", 1e-9, 1.0),
        )
        for name, minimum in (
            ("attempt_seconds", 1),
            ("search_rollouts", 1),
            ("validation_rollouts", 1),
            ("seed", 0),
            ("regular_new_per_day", 0),
        ):
            object.__setattr__(self, name, _integer(getattr(self, name), name, minimum))
        _boolean(self.maximize_new_starts, "maximize_new_starts")
        for tier in ("vital", "high_yield"):
            flag = f"reassess_{tier}_relearning"
            threshold = f"{tier}_relearning_after"
            enabled = getattr(self, flag)
            attempts = getattr(self, threshold)
            if enabled is not None:
                _boolean(enabled, flag)
            if attempts is not None:
                _integer(attempts, threshold, 0)
        for name in ("additional_new_tiers", "allowed_new_tiers"):
            value = getattr(self, name)
            if value is None:
                continue
            tiers = tuple(_integer(tier, name, 1, 3) for tier in value)
            if len(tiers) != len(set(tiers)):
                raise InvalidScenario(f"{name} must not repeat a tier")
            object.__setattr__(self, name, tiers)
        for name in ("new_minimum_recalls", "coverage_minimum_recalls"):
            values = tuple(
                _number(goal, name, 0.0) for goal in cast(Sequence[float], getattr(self, name))
            )
            if len(values) != 3:
                raise InvalidScenario(f"{name} must contain three tier goals")
            object.__setattr__(self, name, values)
        if self.fixed_protection_quota is not None:
            object.__setattr__(
                self,
                "fixed_protection_quota",
                _number(self.fixed_protection_quota, "fixed_protection_quota", 0.0, 1.0),
            )

    @property
    def relearning_thresholds(self) -> Mapping[int, int]:
        thresholds: dict[int, int] = {}
        for tier, enabled, attempts, old_default in (
            (1, self.reassess_vital_relearning, self.vital_relearning_after, 3),
            (2, self.reassess_high_yield_relearning, self.high_yield_relearning_after, 1),
        ):
            if tier == 2 and self.mode == "protect_a":
                continue
            # An explicit legacy true preserves immediate reassessment at zero.
            if enabled is True:
                thresholds[tier] = old_default if attempts is None else attempts
            elif enabled is None and attempts is not None and attempts > 0:
                thresholds[tier] = attempts
        return thresholds

    def to_dict(self) -> dict[str, object]:
        return {
            "mode": self.mode,
            "missed_fraction": self.missed_fraction,
            "missed_days": self.missed_days,
            "pattern": self.pattern,
            "minimum_joint_success": self.minimum_joint_success,
            "attempt_seconds": self.attempt_seconds,
            "search_rollouts": self.search_rollouts,
            "validation_rollouts": self.validation_rollouts,
            "seed": self.seed,
            "additional_new_tiers": list(self.additional_new_tiers),
            "regular_new_per_day": self.regular_new_per_day,
            "new_minimum_recalls": list(self.new_minimum_recalls),
            "coverage_minimum_recalls": list(self.coverage_minimum_recalls),
            "maximize_new_starts": self.maximize_new_starts,
            "allowed_new_tiers": (
                None if self.allowed_new_tiers is None else list(self.allowed_new_tiers)
            ),
            "fixed_protection_quota": self.fixed_protection_quota,
            "reassess_vital_relearning": self.reassess_vital_relearning,
            "vital_relearning_after": self.vital_relearning_after,
            "reassess_high_yield_relearning": self.reassess_high_yield_relearning,
            "high_yield_relearning_after": self.high_yield_relearning_after,
            "timing_search": self.timing_search,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> RevisionOptions:
        data = _mapping(payload, "options")
        _require_all(data, _OPTION_FIELDS, "options")

        def _numbers(key: str) -> tuple[float, float, float]:
            values = _sequence(_required(data, key, "options"), f"options.{key}")
            if len(values) != 3:
                raise InvalidScenario(f"options.{key} must contain three tier values")
            return (cast(float, values[0]), cast(float, values[1]), cast(float, values[2]))

        def _tiers(key: str) -> tuple[int, ...]:
            return tuple(
                cast(int, tier)
                for tier in _sequence(_required(data, key, "options"), f"options.{key}")
            )

        missed_days = data.get("missed_days")
        quota = _required(data, "fixed_protection_quota", "options")
        allowed = _required(data, "allowed_new_tiers", "options")
        return cls(
            mode=cast(RevisionMode, _required(data, "mode", "options")),
            missed_fraction=cast(float, _required(data, "missed_fraction", "options")),
            missed_days=None if missed_days is None else cast(int, missed_days),
            pattern=cast(AbsencePattern, _required(data, "pattern", "options")),
            minimum_joint_success=cast(
                float, _required(data, "minimum_joint_success", "options")
            ),
            attempt_seconds=cast(int, _required(data, "attempt_seconds", "options")),
            search_rollouts=cast(int, _required(data, "search_rollouts", "options")),
            validation_rollouts=cast(int, _required(data, "validation_rollouts", "options")),
            seed=cast(int, _required(data, "seed", "options")),
            additional_new_tiers=_tiers("additional_new_tiers"),
            regular_new_per_day=cast(int, _required(data, "regular_new_per_day", "options")),
            new_minimum_recalls=_numbers("new_minimum_recalls"),
            coverage_minimum_recalls=_numbers("coverage_minimum_recalls"),
            maximize_new_starts=cast(bool, data.get("maximize_new_starts", False)),
            allowed_new_tiers=(
                None
                if allowed is None
                else tuple(cast(int, tier) for tier in _sequence(allowed, "allowed_new_tiers"))
            ),
            fixed_protection_quota=None if quota is None else cast(float, quota),
            reassess_vital_relearning=cast(bool | None, data.get("reassess_vital_relearning")),
            vital_relearning_after=cast(int | None, data.get("vital_relearning_after")),
            reassess_high_yield_relearning=cast(
                bool | None, data.get("reassess_high_yield_relearning")
            ),
            high_yield_relearning_after=cast(
                int | None, data.get("high_yield_relearning_after")
            ),
            timing_search=cast(TimingSearch, _required(data, "timing_search", "options")),
        )


@dataclass(frozen=True, slots=True)
class RevisionSearchRequest:
    """One backward-planning goal and the integer grids it searches."""

    goal: RevisionSearchGoal
    daily_caps: tuple[int, ...]
    days_before_exam: tuple[int, ...]
    new_caps: tuple[int, ...]
    pre_revision: PreRevisionBasis
    as_of: date | None = None
    missed_dates: tuple[date, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "goal",
            _choice(self.goal, REVISION_SEARCH_GOALS, "reverse search goal"),
        )
        object.__setattr__(
            self,
            "pre_revision",
            _choice(self.pre_revision, PRE_REVISION_BASES, "pre-revision basis"),
        )
        for name in ("daily_caps", "days_before_exam", "new_caps"):
            values = tuple(
                _integer(value, name, 0) for value in cast(Sequence[int], getattr(self, name))
            )
            if not values:
                raise InvalidScenario(f"{name} must contain at least one candidate")
            if len(values) != len(set(values)):
                raise InvalidScenario(f"{name} must not repeat a candidate")
            object.__setattr__(self, name, sorted(values))
        if self.goal in ("start", "frontier") and any(
            value < 1 for value in self.days_before_exam
        ):
            raise InvalidScenario("days_before_exam candidates must be at least one day")
        if self.as_of is not None and not isinstance(self.as_of, date):
            raise InvalidScenario("as_of must be a date or null")
        missed = tuple(
            day if isinstance(day, date) else date.fromisoformat(str(day))
            for day in self.missed_dates
        )
        object.__setattr__(self, "missed_dates", tuple(sorted(set(missed))))

    def to_dict(self) -> dict[str, object]:
        return {
            "goal": self.goal,
            "daily_caps": list(self.daily_caps),
            "days_before_exam": list(self.days_before_exam),
            "new_caps": list(self.new_caps),
            "pre_revision": self.pre_revision,
            "as_of": None if self.as_of is None else self.as_of.isoformat(),
            "missed_dates": [day.isoformat() for day in self.missed_dates],
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> RevisionSearchRequest:
        data = _mapping(payload, "reverse")
        _require_all(
            data,
            ("goal", "daily_caps", "days_before_exam", "new_caps", "pre_revision"),
            "reverse",
        )
        as_of = data.get("as_of")

        def _grid(key: str) -> tuple[int, ...]:
            return tuple(
                cast(int, v)
                for v in _sequence(_required(data, key, "reverse"), f"reverse.{key}")
            )

        return cls(
            goal=cast(RevisionSearchGoal, _required(data, "goal", "reverse")),
            daily_caps=_grid("daily_caps"),
            days_before_exam=_grid("days_before_exam"),
            new_caps=_grid("new_caps"),
            pre_revision=cast(
                PreRevisionBasis, _required(data, "pre_revision", "reverse")
            ),
            as_of=None if as_of is None else date.fromisoformat(str(as_of)),
            missed_dates=tuple(
                date.fromisoformat(str(day))
                for day in _sequence(data.get("missed_dates", []), "reverse.missed_dates")
            ),
        )


@dataclass(frozen=True, slots=True)
class RevisionRequest:
    """Everything one revision simulation needs, with no application data."""

    scenario: ExamScenario
    collection: SyntheticRevisionCollection
    options: RevisionOptions
    strategies: tuple[PolicyId, ...]
    recall_at: datetime | None
    card_sample_per_tier: int
    reverse: RevisionSearchRequest | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.scenario, ExamScenario):
            raise InvalidScenario("revision request requires an ExamScenario")
        if not isinstance(self.collection, SyntheticRevisionCollection):
            raise InvalidScenario("revision request requires a synthetic collection")
        if not isinstance(self.options, RevisionOptions):
            raise InvalidScenario("revision request requires RevisionOptions")
        strategies = tuple(normalize_policy_id(policy) for policy in self.strategies)
        if not strategies and self.reverse is None:
            raise InvalidScenario("at least one strategy is required")
        if len(strategies) != len(set(strategies)):
            raise InvalidScenario("strategies must not repeat")
        if self.reverse is not None:
            if not isinstance(self.reverse, RevisionSearchRequest):
                raise InvalidScenario("reverse must be a RevisionSearchRequest or null")
            if self.reverse.goal == "intake" and not self.options.allowed_new_tiers:
                raise InvalidScenario(
                    "enable new starts for at least one tier before searching intake"
                )
        object.__setattr__(self, "strategies", strategies)
        if self.recall_at is not None:
            if not isinstance(self.recall_at, datetime) or self.recall_at.tzinfo is None:
                raise InvalidScenario("recall_at must be an aware instant or null")
            if self.reverse is None and self.recall_at < self.scenario.plan_start_at:
                raise InvalidScenario(
                    "the no-study projection date must be on or after revision start"
                )
        object.__setattr__(
            self,
            "card_sample_per_tier",
            _integer(self.card_sample_per_tier, "card_sample_per_tier", 0, 100),
        )
        if self.reverse is None and (
            PolicyId.REGULAR_FSRS not in strategies or PolicyId.FULLY_OPTIMIZED not in strategies
        ) and self.card_sample_per_tier:
            raise InvalidScenario(
                "card comparison requires the REGULAR_FSRS and FULLY_OPTIMIZED strategies"
            )
        self._validate_protection()

    @property
    def protect_c(self) -> bool:
        """Tier C is protected exactly when its target is set; there is no separate flag."""
        return self.collection.tiers[2].recall_target is not None

    def _validate_protection(self) -> None:
        tiers = self.collection.tiers
        options = self.options
        if tiers[0].recall_target is None:
            raise InvalidScenario("Tier A requires a recall target")
        if options.mode != "protect_a" and tiers[1].recall_target is None:
            raise InvalidScenario("Tier B requires a recall target")
        if self.protect_c:
            if tiers[2].recall_target is None:
                raise InvalidScenario("protecting Tier C requires a target")
            if not tiers[2].studied:
                raise InvalidScenario("a protected tier must contain cards already in study")
        if options.mode == "protect_ab" and options.additional_new_tiers:
            raise InvalidScenario(
                "minimum-work mode does not allocate discretionary new starts"
            )
        if not tiers[0].studied:
            raise InvalidScenario("a protected tier must contain cards already in study")
        if options.mode != "protect_a" and not tiers[1].studied:
            raise InvalidScenario("a protected tier must contain cards already in study")
        if self.scenario.new_card_policy.mode == "none" and any(
            options.new_minimum_recalls
        ):
            raise InvalidScenario("new-card recall goals require an enabled new-card policy")
        for index, goal in enumerate(options.new_minimum_recalls, 1):
            if goal and options.allowed_new_tiers is not None and index not in (
                options.allowed_new_tiers
            ):
                raise InvalidScenario(
                    "enable new cards in every tier with a required new-card recall goal"
                )

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": REVISION_SCHEMA_VERSION,
            "scenario": self.scenario.to_dict(),
            "collection": self.collection.to_dict(),
            "options": self.options.to_dict(),
            "strategies": [policy.value for policy in self.strategies],
            "reverse": None if self.reverse is None else self.reverse.to_dict(),
            "recall_at": None if self.recall_at is None else self.recall_at.isoformat(),
            "card_sample_per_tier": self.card_sample_per_tier,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> RevisionRequest:
        data = _mapping(payload, "revision request")
        _require_all(
            data,
            (
                "scenario",
                "collection",
                "options",
                "strategies",
                "recall_at",
                "card_sample_per_tier",
            ),
            "request",
        )
        reverse_payload = data.get("reverse")
        strategies = tuple(
            normalize_policy_id(cast(str, policy))
            for policy in _sequence(_required(data, "strategies", "request"), "strategies")
        )
        recall_at = _required(data, "recall_at", "request")
        return cls(
            scenario=ExamScenario.from_dict(_mapping(data.get("scenario"), "scenario")),
            collection=SyntheticRevisionCollection.from_dict(
                _mapping(data.get("collection"), "collection")
            ),
            options=RevisionOptions.from_dict(_mapping(data.get("options"), "options")),
            strategies=strategies,
            reverse=(
                None
                if reverse_payload is None
                else RevisionSearchRequest.from_dict(_mapping(reverse_payload, "reverse"))
            ),
            recall_at=(
                None if recall_at is None else datetime.fromisoformat(str(recall_at))
            ),
            card_sample_per_tier=cast(
                int, _required(data, "card_sample_per_tier", "request")
            ),
        )


@dataclass(frozen=True, slots=True)
class RevisionPolicy:
    """A protection start day, reserve fraction, and workload fraction."""

    protection_start: int
    reserve_fraction: float = 1.0
    workload_fraction: float = 1.0
    b_protection_start: int | None = None

    def __post_init__(self) -> None:
        starts = (
            (self.protection_start,)
            if self.b_protection_start is None
            else (self.protection_start, self.b_protection_start)
        )
        for start in starts:
            _integer(start, "protection_start", 1)
        object.__setattr__(
            self, "reserve_fraction", _number(self.reserve_fraction, "reserve_fraction", 0.0, 1.0)
        )
        object.__setattr__(
            self,
            "workload_fraction",
            _number(self.workload_fraction, "workload_fraction", 1e-9, 1.0),
        )
        if self.b_protection_start is not None:
            object.__setattr__(
                self,
                "b_protection_start",
                _integer(self.b_protection_start, "b_protection_start", 1),
            )

    def to_dict(self) -> dict[str, object]:
        return {
            "protection_start": self.protection_start,
            "reserve_fraction": self.reserve_fraction,
            "workload_fraction": self.workload_fraction,
            "b_protection_start": self.b_protection_start,
        }


@dataclass(frozen=True, slots=True)
class RevisionCohortForecast:
    """Expected recall for one cohort against its target, with pass status."""

    cards: float
    expected_recalls: float
    target_cards: float | None
    shortfall_cards: float | None
    success_fraction: float | None
    status: str

    def to_dict(self) -> dict[str, object]:
        return {
            "cards": self.cards,
            "expected_recalls": self.expected_recalls,
            "target_cards": self.target_cards,
            "shortfall_cards": self.shortfall_cards,
            "success_fraction": self.success_fraction,
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class RevisionTierForecast:
    """One tier's existing and newly started cohorts plus optional goals."""

    existing: RevisionCohortForecast
    new: RevisionCohortForecast
    untouched_cards: float
    eligible_cards: int
    existing_protected: bool
    new_requirement: RevisionCohortForecast | None = None
    coverage_requirement: RevisionCohortForecast | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "existing": self.existing.to_dict(),
            "new": self.new.to_dict(),
            "untouched_cards": self.untouched_cards,
            "eligible_cards": self.eligible_cards,
            "existing_protected": self.existing_protected,
            "new_requirement": (
                None if self.new_requirement is None else self.new_requirement.to_dict()
            ),
            "coverage_requirement": (
                None
                if self.coverage_requirement is None
                else self.coverage_requirement.to_dict()
            ),
        }


@dataclass(frozen=True, slots=True)
class RevisionForecast:
    """One absence pattern's paired-rollout forecast."""

    pattern: str
    extra_misses: int
    rollouts: int
    recalls: tuple[float, ...]
    attempts: float
    joint_success: float
    shortfalls: tuple[float, ...]
    tiers: tuple[RevisionTierForecast, ...] = ()
    weighted_recalls: tuple[float, ...] = ()
    weighted_new_recalls: tuple[float, ...] = ()
    rollout_recalls: tuple[tuple[float, ...], ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "pattern": self.pattern,
            "extra_misses": self.extra_misses,
            "rollouts": self.rollouts,
            "recalls": list(self.recalls),
            "attempts": self.attempts,
            "joint_success": self.joint_success,
            "shortfalls": list(self.shortfalls),
            "tiers": [tier.to_dict() for tier in self.tiers],
            "weighted_recalls": list(self.weighted_recalls),
            "weighted_new_recalls": list(self.weighted_new_recalls),
            "rollout_recalls": [list(run) for run in self.rollout_recalls],
        }


@dataclass(frozen=True, slots=True)
class RevisionAlternative:
    """One protection policy with its forecasts across absence patterns."""

    policy: RevisionPolicy
    forecasts: tuple[RevisionForecast, ...]
    passed_validation: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "policy": self.policy.to_dict(),
            "forecasts": [forecast.to_dict() for forecast in self.forecasts],
            "passed_validation": self.passed_validation,
        }


@dataclass(frozen=True, slots=True)
class RevisionPlan:
    """The chosen protection policy, the day-one baseline, and provenance."""

    adaptive: RevisionAlternative
    day_one: RevisionAlternative
    eligible_days: tuple[date, ...]
    initial_miss_allowance: int
    remaining_miss_allowance: int
    tier_sizes: tuple[int, ...]
    snapshot_fingerprint: str
    candidates_evaluated: int
    memory_version: str
    grade_model_id: str
    grade_model_version: str

    def to_dict(self) -> dict[str, object]:
        return {
            "adaptive": self.adaptive.to_dict(),
            "day_one": self.day_one.to_dict(),
            "eligible_days": [day.isoformat() for day in self.eligible_days],
            "initial_miss_allowance": self.initial_miss_allowance,
            "remaining_miss_allowance": self.remaining_miss_allowance,
            "tier_sizes": list(self.tier_sizes),
            "snapshot_fingerprint": self.snapshot_fingerprint,
            "candidates_evaluated": self.candidates_evaluated,
            "memory_version": self.memory_version,
            "grade_model_id": self.grade_model_id,
            "grade_model_version": self.grade_model_version,
        }


@dataclass(frozen=True, slots=True)
class RevisionProgress:
    """Committed revision work since the original start; drives replanning."""

    missed: frozenset[date] = frozenset()
    attended: frozenset[date] = frozenset()
    attempts_today: int = 0
    starts_today: int = 0
    seconds_today: int = 0
    attempts_before_today: int = 0
    seconds_before_today: int = 0
    seen_today: frozenset[str] = frozenset()
    attempts_by_tier_today: tuple[int, int, int] = (0, 0, 0)
    newly_started_ids: frozenset[str] = frozenset()
    revision_attempt_counts: tuple[tuple[str, int], ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "missed": sorted(day.isoformat() for day in self.missed),
            "attended": sorted(day.isoformat() for day in self.attended),
            "attempts_today": self.attempts_today,
            "starts_today": self.starts_today,
            "seconds_today": self.seconds_today,
            "attempts_before_today": self.attempts_before_today,
            "seconds_before_today": self.seconds_before_today,
            "seen_today": sorted(self.seen_today),
            "attempts_by_tier_today": list(self.attempts_by_tier_today),
            "newly_started_ids": sorted(self.newly_started_ids),
            "revision_attempt_counts": [
                [card_id, count] for card_id, count in self.revision_attempt_counts
            ],
        }


@dataclass(frozen=True, slots=True)
class RevisionStrategyLift:
    """Optimizer-minus-regular recall for one absence pattern, with paired spread."""

    pattern: str
    extra_misses: int
    by_tier: tuple[float, ...]
    total: float
    paired_sd: float | None

    def to_dict(self) -> dict[str, object]:
        return {
            "pattern": self.pattern,
            "extra_misses": self.extra_misses,
            "by_tier": list(self.by_tier),
            "total": self.total,
            "paired_sd": self.paired_sd,
        }


@dataclass(frozen=True, slots=True)
class RevisionStrategyComparison:
    """The four strategies under one full-cap policy and paired seed streams."""

    results: tuple[tuple[PolicyId, RevisionAlternative], ...]
    optimizer_lift_by_tier: tuple[float, ...]
    optimizer_lift: float
    daily_caps: tuple[tuple[date, int | None], ...]
    total_cap: int | None
    daily_time_cap_seconds: int | None
    total_time_cap_seconds: int | None
    lifts: tuple[RevisionStrategyLift, ...]

    def alternative_for(self, policy: PolicyId) -> RevisionAlternative | None:
        for name, alternative in self.results:
            if name == policy:
                return alternative
        return None

    def to_dict(self) -> dict[str, object]:
        return {
            "results": [
                {"policy": name.value, "alternative": alternative.to_dict()}
                for name, alternative in self.results
            ],
            "optimizer_lift_by_tier": list(self.optimizer_lift_by_tier),
            "optimizer_lift": self.optimizer_lift,
            "daily_caps": [[day.isoformat(), cap] for day, cap in self.daily_caps],
            "total_cap": self.total_cap,
            "daily_time_cap_seconds": self.daily_time_cap_seconds,
            "total_time_cap_seconds": self.total_time_cap_seconds,
            "lifts": [lift.to_dict() for lift in self.lifts],
        }


@dataclass(frozen=True, slots=True)
class RevisionSearchPoint:
    """One tested candidate: its plan, or the reason no plan exists."""

    value: int | date
    plan: RevisionPlan | None
    usable_days: int
    calendar_days_before_exam: int
    daily_cap: int | None
    unavailable_reason: str | None = None

    @property
    def passed(self) -> bool:
        return self.plan is not None and self.plan.adaptive.passed_validation

    @property
    def expected_attempts_per_day(self) -> float | None:
        if not self.plan or not self.usable_days:
            return None
        return self.plan.adaptive.forecasts[0].attempts / self.usable_days

    @property
    def expected_new_starts(self) -> float | None:
        if not self.plan:
            return None
        return float(
            sum(tier.new.cards for tier in self.plan.adaptive.forecasts[0].tiers)
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "value": self.value.isoformat() if isinstance(self.value, date) else self.value,
            "plan": None if self.plan is None else self.plan.to_dict(),
            "usable_days": self.usable_days,
            "calendar_days_before_exam": self.calendar_days_before_exam,
            "daily_cap": self.daily_cap,
            "unavailable_reason": self.unavailable_reason,
            "passed": self.passed,
            "expected_attempts_per_day": self.expected_attempts_per_day,
            "expected_new_starts": self.expected_new_starts,
        }


@dataclass(frozen=True, slots=True)
class RevisionReverseSearch:
    """Every tested candidate plus the best passing one and a search status."""

    requested: tuple[int | date, ...]
    points: tuple[RevisionSearchPoint, ...]
    best: RevisionSearchPoint | None
    status: str
    pre_revision: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "requested": [
                value.isoformat() if isinstance(value, date) else value
                for value in self.requested
            ],
            "points": [point.to_dict() for point in self.points],
            "best": None if self.best is None else self.best.to_dict(),
            "status": self.status,
            "pre_revision": self.pre_revision,
        }


@dataclass(frozen=True, slots=True)
class RevisionCatchUpWorkload:
    """A workload search plus the additional daily capacity it implies."""

    search: RevisionReverseSearch
    prior_daily_cap: int | None
    additional_daily_capacity: int | None

    def to_dict(self) -> dict[str, object]:
        return {
            "search": self.search.to_dict(),
            "prior_daily_cap": self.prior_daily_cap,
            "additional_daily_capacity": self.additional_daily_capacity,
        }


@dataclass(frozen=True, slots=True)
class RevisionTimelineAttempt:
    """One rating in a sampled card's recall timeline."""

    at: str
    rating: str
    state: str
    before: float
    after: float

    def to_dict(self) -> dict[str, object]:
        return {
            "at": self.at,
            "rating": self.rating,
            "state": self.state,
            "before": self.before,
            "after": self.after,
        }


@dataclass(frozen=True, slots=True)
class RevisionCardTimeline:
    """Dense daily recall points plus the exact attempts that moved them."""

    points: tuple[tuple[str, float], ...]
    attempts: tuple[RevisionTimelineAttempt, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "points": [[at, recall] for at, recall in self.points],
            "attempts": [attempt.to_dict() for attempt in self.attempts],
        }


@dataclass(frozen=True, slots=True)
class RevisionCardStrategyTrace:
    """One sampled card's outcome under one strategy."""

    recall: float
    attempts: float
    days_since_review: float
    timeline: RevisionCardTimeline

    def to_dict(self) -> dict[str, object]:
        return {
            "recall": self.recall,
            "attempts": self.attempts,
            "days_since_review": self.days_since_review,
            "timeline": self.timeline.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class RevisionCardSnapshot:
    """One sampled card's starting memory state and per-strategy traces."""

    card_id: str
    tier: int
    starting_recall: float
    stability_days: float | None
    difficulty: float | None
    original_due: str | None
    strategies: tuple[tuple[PolicyId, RevisionCardStrategyTrace], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "card_id": self.card_id,
            "tier": self.tier,
            "starting_recall": self.starting_recall,
            "stability_days": self.stability_days,
            "difficulty": self.difficulty,
            "original_due": self.original_due,
            "strategies": [
                {"policy": policy.value, "trace": trace.to_dict()}
                for policy, trace in self.strategies
            ],
        }


@dataclass(frozen=True, slots=True)
class RevisionTierTraceSummary:
    """Per-strategy sampled-card expectations and mean tier attempts."""

    summaries: tuple[tuple[PolicyId, float, float, float], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "summaries": [
                {
                    "policy": policy.value,
                    "cards": cards,
                    "expected_recalls": recalls,
                    "attempts": attempts,
                }
                for policy, cards, recalls, attempts in self.summaries
            ]
        }


@dataclass(frozen=True, slots=True)
class RevisionCardComparisonResult:
    """Sampled per-card evidence behind a strategy comparison."""

    sample_seed: int
    example_seed: int | None
    rollouts: int
    start: str
    exam: str
    cards: tuple[RevisionCardSnapshot, ...]
    tiers: tuple[RevisionTierTraceSummary, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "sample_seed": self.sample_seed,
            "example_seed": self.example_seed,
            "rollouts": self.rollouts,
            "start": self.start,
            "exam": self.exam,
            "cards": [card.to_dict() for card in self.cards],
            "tiers": [tier.to_dict() for tier in self.tiers],
        }


@dataclass(frozen=True, slots=True)
class RevisionRecallProjection:
    """Expected exam-day recall by tier at one instant, with card counts."""

    at: str
    expected_recalls: tuple[float, ...]
    reviewed_cards: tuple[int, ...]
    scheduling_target: float | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "at": self.at,
            "expected_recalls": list(self.expected_recalls),
            "reviewed_cards": list(self.reviewed_cards),
            "scheduling_target": self.scheduling_target,
        }


@dataclass(frozen=True, slots=True)
class RevisionSearchOutcome:
    """The reverse-search result for one goal."""

    goal: str
    search: RevisionReverseSearch | None = None
    catch_up: RevisionCatchUpWorkload | None = None
    frontier: tuple[tuple[int, RevisionReverseSearch], ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "goal": self.goal,
            "search": None if self.search is None else self.search.to_dict(),
            "catch_up": None if self.catch_up is None else self.catch_up.to_dict(),
            "frontier": [
                {"daily_cap": cap, "search": search.to_dict()}
                for cap, search in self.frontier
            ],
        }


@dataclass(frozen=True, slots=True)
class RevisionSimulationResult:
    """One complete revision simulation with provenance and conservative warnings."""

    run_id: str
    scenario_id: str
    snapshot_fingerprint: str
    source_fingerprint: str
    engine_id: str
    engine_version: str
    memory_model_id: str
    memory_model_version: str
    grade_model_id: str
    grade_model_version: str
    seed: int
    study_days: tuple[date, ...]
    strategies: tuple[tuple[PolicyId, RevisionAlternative], ...]
    starting_recall: RevisionRecallProjection
    no_study_projection: RevisionRecallProjection
    plan: RevisionPlan | None = None
    reverse: RevisionSearchOutcome | None = None
    card_comparison: RevisionCardComparisonResult | None = None
    warnings: tuple[str, ...] = ()
    schema_version: str = REVISION_SCHEMA_VERSION

    def alternative_for(self, policy: PolicyId) -> RevisionAlternative | None:
        for name, alternative in self.strategies:
            if name == policy:
                return alternative
        return None

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "scenario_id": self.scenario_id,
            "snapshot_fingerprint": self.snapshot_fingerprint,
            "source_fingerprint": self.source_fingerprint,
            "engine_id": self.engine_id,
            "engine_version": self.engine_version,
            "memory_model_id": self.memory_model_id,
            "memory_model_version": self.memory_model_version,
            "grade_model_id": self.grade_model_id,
            "grade_model_version": self.grade_model_version,
            "seed": self.seed,
            "study_days": [day.isoformat() for day in self.study_days],
            "strategies": [
                {"policy": policy.value, "alternative": alternative.to_dict()}
                for policy, alternative in self.strategies
            ],
            "plan": None if self.plan is None else self.plan.to_dict(),
            "reverse": None if self.reverse is None else self.reverse.to_dict(),
            "starting_recall": self.starting_recall.to_dict(),
            "no_study_projection": self.no_study_projection.to_dict(),
            "card_comparison": (
                None if self.card_comparison is None else self.card_comparison.to_dict()
            ),
            "warnings": list(self.warnings),
        }
