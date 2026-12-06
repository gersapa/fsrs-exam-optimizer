"""Versioned neutral data-transfer objects for the public contracts.

These objects never contain application ORM types, database paths, card text, or
``fsrs_core`` values. Identifiers are the application's UUID strings. Timestamps
are timezone-aware and normalised to UTC on serialisation.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import IntEnum, StrEnum
from hashlib import sha256
from math import isfinite
from types import MappingProxyType
from typing import Final, Literal, cast
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import InvalidMemorySnapshot, InvalidScenario

SCHEMA_VERSION = "0.1.0"

NO_EXTRA_REVIEWS: Final[Literal["no_extra_reviews"]] = "no_extra_reviews"


class CardState(IntEnum):
    """Neutral mirror of the FSRS card state machine."""

    NEW = 0
    LEARNING = 1
    REVIEW = 2
    RELEARNING = 3


class Rating(IntEnum):
    """Submitted rating; exactly one attempt per rating."""

    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4


class ScheduleStatus(StrEnum):
    """Explicit result status; never a silently empty success."""

    FEASIBLE = "feasible"
    INFEASIBLE = "infeasible"
    PARTIAL = "partial"
    UNSUPPORTED = "unsupported"
    STALE = "stale"
    INSUFFICIENT_DATA = "insufficient_data"


def _uuid_text(value: str, field_name: str) -> str:
    try:
        parsed = UUID(value)
    except (AttributeError, TypeError, ValueError) as exc:
        raise InvalidMemorySnapshot(f"{field_name} must be a UUID string") from exc
    return str(parsed)


def _snapshot_time(value: datetime, field_name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidMemorySnapshot(f"{field_name} must be timezone-aware")
    return value.astimezone(UTC)


def _scenario_time(value: datetime, field_name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidScenario(f"{field_name} must be timezone-aware")
    return value.astimezone(UTC)


def _finite(value: float, field_name: str, error: type[Exception]) -> float:
    if not isfinite(value):
        raise error(f"{field_name} must be finite")
    return value


def _study_day(value: object, field_name: str) -> date:
    if isinstance(value, datetime) or not isinstance(value, date):
        raise InvalidScenario(f"{field_name} entries must be date values, not datetimes")
    return value


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.astimezone(UTC).isoformat()


def _mapping(value: object, field_name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise InvalidMemorySnapshot(f"{field_name} must be a JSON object")
    return cast(Mapping[str, object], value)


def _items(value: object, field_name: str) -> list[object]:
    if not isinstance(value, (list, tuple)):
        raise InvalidMemorySnapshot(f"{field_name} must be a JSON array")
    return list(value)


def _text(payload: Mapping[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise InvalidMemorySnapshot(f"{key} must be a non-empty string")
    return value


def _text_or_none(payload: Mapping[str, object], key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidMemorySnapshot(f"{key} must be a string or null")
    return value


def _rating_value(value: object, key: str) -> Rating:
    """Parse a rating name or integer; booleans are not ratings."""
    if isinstance(value, bool):
        raise InvalidMemorySnapshot(f"{key} must be a rating name or integer")
    if isinstance(value, str):
        try:
            return Rating[value]
        except KeyError as exc:
            raise InvalidMemorySnapshot(f"unknown rating: {value!r}") from exc
    if isinstance(value, int):
        try:
            return Rating(value)
        except ValueError as exc:
            raise InvalidMemorySnapshot(f"{key} must be between 1 and 4") from exc
    raise InvalidMemorySnapshot(f"{key} must be a rating name or integer")


def _rating_or_none(payload: Mapping[str, object], key: str) -> Rating | None:
    value = payload.get(key)
    return None if value is None else _rating_value(value, key)


def _int_value(value: object, key: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidMemorySnapshot(f"{key} must be an integer")
    return value


def _int_or_none(payload: Mapping[str, object], key: str) -> int | None:
    value = payload.get(key)
    return None if value is None else _int_value(value, key)


def _int_or_default(payload: Mapping[str, object], key: str, default: int) -> int:
    value = payload.get(key)
    return default if value is None else _int_value(value, key)


def _float_or_none(payload: Mapping[str, object], key: str) -> float | None:
    value = payload.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidMemorySnapshot(f"{key} must be a number or null")
    return float(value)


def _bool_or_default(payload: Mapping[str, object], key: str, default: bool) -> bool:
    value = payload.get(key)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise InvalidMemorySnapshot(f"{key} must be a boolean")
    return value


def _datetime_value(value: object, key: str) -> datetime:
    if not isinstance(value, str):
        raise InvalidMemorySnapshot(f"{key} must be an ISO-8601 string")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise InvalidMemorySnapshot(f"{key} is not a valid ISO-8601 timestamp") from exc


def _datetime_or_none(payload: Mapping[str, object], key: str) -> datetime | None:
    value = payload.get(key)
    return None if value is None else _datetime_value(value, key)


def _number_list(payload: Mapping[str, object], key: str) -> tuple[float, ...]:
    values = _items(payload.get(key), key)
    result: list[float] = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InvalidMemorySnapshot(f"{key} entries must be numbers")
        result.append(float(value))
    return tuple(result)


def _int_list(payload: Mapping[str, object], key: str) -> tuple[int, ...]:
    return tuple(_int_value(value, key) for value in _items(payload.get(key), key))


def _text_or_none_list(payload: Mapping[str, object], key: str) -> tuple[str, ...]:
    values = payload.get(key)
    if values is None:
        return ()
    items = _items(values, key)
    result: list[str] = []
    for value in items:
        if not isinstance(value, str):
            raise InvalidMemorySnapshot(f"{key} entries must be strings")
        result.append(value)
    return tuple(result)


@dataclass(frozen=True, slots=True)
class CardMemoryState:
    """One card's memory state plus selection metadata.

    ``NEW`` cards carry ``step == 0`` and no stability, difficulty, or last
    review, matching the authoritative engine's invariant. ``user_priority`` is
    the tier input: 1 = Vital, 2 = High-Yield, 3 = Testable; ``None`` means
    Tier C.
    """

    card_id: str
    preset_id: str
    state: CardState
    created_at: datetime
    deck_id: str | None = None
    tags: tuple[str, ...] = ()
    step: int | None = None
    stability: float | None = None
    difficulty: float | None = None
    due_at: datetime | None = None
    last_review_at: datetime | None = None
    last_rating: Rating | None = None
    reps: int = 0
    lapses: int = 0
    retention_override: float | None = None
    weight: float | None = None
    user_priority: int | None = None
    suspended: bool = False
    buried: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "card_id", _uuid_text(self.card_id, "card_id"))
        object.__setattr__(self, "preset_id", _uuid_text(self.preset_id, "preset_id"))
        object.__setattr__(self, "created_at", _snapshot_time(self.created_at, "created_at"))
        object.__setattr__(self, "tags", tuple(str(tag) for tag in self.tags))
        if self.due_at is not None:
            object.__setattr__(self, "due_at", _snapshot_time(self.due_at, "due_at"))
        if self.last_review_at is not None:
            object.__setattr__(
                self, "last_review_at", _snapshot_time(self.last_review_at, "last_review_at")
            )
        if self.last_rating is not None:
            object.__setattr__(
                self, "last_rating", _rating_value(self.last_rating, "last_rating")
            )
        if self.reps < 0:
            raise InvalidMemorySnapshot("reps must be non-negative")
        if self.lapses < 0 or self.lapses > self.reps:
            raise InvalidMemorySnapshot("lapses must be between 0 and reps")
        if self.stability is not None:
            _finite(self.stability, "stability", InvalidMemorySnapshot)
            if self.stability <= 0:
                raise InvalidMemorySnapshot("stability must be positive")
        if self.difficulty is not None:
            _finite(self.difficulty, "difficulty", InvalidMemorySnapshot)
            if not 1.0 <= self.difficulty <= 10.0:
                raise InvalidMemorySnapshot("difficulty must be between 1 and 10")
        if self.retention_override is not None and not 0 < self.retention_override < 1:
            raise InvalidMemorySnapshot("retention_override must be between 0 and 1")
        if self.weight is not None:
            weight = _finite(float(self.weight), "weight", InvalidMemorySnapshot)
            if weight < 0:
                raise InvalidMemorySnapshot("weight must be non-negative")
            object.__setattr__(self, "weight", weight)
        if self.user_priority is not None and self.user_priority not in (1, 2, 3):
            raise InvalidMemorySnapshot("user_priority must be 1, 2, or 3 (Vital, High-Yield, Testable)")
        self._validate_state()

    def _validate_state(self) -> None:
        if self.state is CardState.NEW:
            if self.step != 0:
                raise InvalidMemorySnapshot("a NEW card must have step 0")
            if self.stability is not None or self.difficulty is not None:
                raise InvalidMemorySnapshot("a NEW card must not have stability or difficulty")
            if self.last_review_at is not None:
                raise InvalidMemorySnapshot("a NEW card must not have a last review")
            if self.last_rating is not None:
                raise InvalidMemorySnapshot("a NEW card must not have a last rating")
            if self.reps != 0:
                raise InvalidMemorySnapshot("a NEW card must have reps == 0")
            return
        if self.last_review_at is None or self.stability is None or self.difficulty is None:
            raise InvalidMemorySnapshot(
                f"a {self.state.name} card requires last_review, stability, and difficulty"
            )
        if self.reps < 1:
            raise InvalidMemorySnapshot("a reviewed card must have reps >= 1")
        if self.state is CardState.REVIEW:
            if self.step is not None:
                raise InvalidMemorySnapshot("a REVIEW card must not have a learning step")
        elif self.step is None or self.step < 0:
            raise InvalidMemorySnapshot(
                f"a {self.state.name} card requires a non-negative learning step"
            )

    def terminal_eligible_weight(self) -> float:
        """The objective weight; zero means outside the objective."""
        return 1.0 if self.weight is None else self.weight

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "card_id": self.card_id,
            "preset_id": self.preset_id,
            "state": self.state.name,
            "step": self.step,
            "stability": self.stability,
            "difficulty": self.difficulty,
            "deck_id": self.deck_id,
            "tags": list(self.tags),
            "due_at": _iso(self.due_at),
            "last_review_at": _iso(self.last_review_at),
            "created_at": _iso(self.created_at),
            "reps": self.reps,
            "lapses": self.lapses,
            "retention_override": self.retention_override,
            "weight": self.weight,
            "user_priority": self.user_priority,
            "suspended": self.suspended,
            "buried": self.buried,
        }
        # Omitted when absent so legacy snapshots keep byte-identical fingerprints.
        if self.last_rating is not None:
            payload["last_rating"] = self.last_rating.name
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> CardMemoryState:
        """Parse one card from its canonical JSON object."""
        state_name = _text(payload, "state")
        try:
            state = CardState[state_name]
        except KeyError as exc:
            raise InvalidMemorySnapshot(f"unknown card state: {state_name!r}") from exc
        tags = _text_or_none_list(payload, "tags")
        return cls(
            card_id=_text(payload, "card_id"),
            preset_id=_text(payload, "preset_id"),
            state=state,
            created_at=_datetime_value(payload.get("created_at"), "created_at"),
            deck_id=_text_or_none(payload, "deck_id"),
            tags=tags,
            step=_int_or_none(payload, "step"),
            stability=_float_or_none(payload, "stability"),
            difficulty=_float_or_none(payload, "difficulty"),
            due_at=_datetime_or_none(payload, "due_at"),
            last_review_at=_datetime_or_none(payload, "last_review_at"),
            last_rating=_rating_or_none(payload, "last_rating"),
            reps=_int_or_default(payload, "reps", 0),
            lapses=_int_or_default(payload, "lapses", 0),
            retention_override=_float_or_none(payload, "retention_override"),
            weight=_float_or_none(payload, "weight"),
            user_priority=_int_or_none(payload, "user_priority"),
            suspended=_bool_or_default(payload, "suspended", False),
            buried=_bool_or_default(payload, "buried", False),
        )


@dataclass(frozen=True, slots=True)
class PresetConfig:
    """The FSRS-6 preset values the optimizer needs; no DB rows."""

    preset_id: str
    parameters: tuple[float, ...]
    desired_retention: float
    learning_steps_seconds: tuple[int, ...] = (60, 600)
    relearning_steps_seconds: tuple[int, ...] = (600,)
    maximum_interval_days: int = 36500
    enable_fuzzing: bool = True
    version: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "preset_id", _uuid_text(self.preset_id, "preset_id"))
        parameters = tuple(float(value) for value in self.parameters)
        if len(parameters) != 21:
            raise InvalidMemorySnapshot("FSRS-6 requires exactly 21 parameters")
        for value in parameters:
            _finite(value, "parameter", InvalidMemorySnapshot)
        object.__setattr__(self, "parameters", parameters)
        if not 0 < self.desired_retention < 1:
            raise InvalidMemorySnapshot("desired_retention must be between 0 and 1")
        learning = tuple(self.learning_steps_seconds)
        relearning = tuple(self.relearning_steps_seconds)
        if any(int(step) <= 0 for step in learning + relearning):
            raise InvalidMemorySnapshot("learning and relearning steps must be positive")
        object.__setattr__(self, "learning_steps_seconds", tuple(int(s) for s in learning))
        object.__setattr__(self, "relearning_steps_seconds", tuple(int(s) for s in relearning))
        if self.maximum_interval_days < 1:
            raise InvalidMemorySnapshot("maximum_interval_days must be at least one day")
        if self.version < 0:
            raise InvalidMemorySnapshot("preset version must be non-negative")

    @property
    def parameter_hash(self) -> str:
        """Short hash of the 21 weights, matching ``fsrs_core``'s convention."""
        payload = ",".join(f"{value:.17g}" for value in self.parameters)
        return sha256(payload.encode("utf-8")).hexdigest()[:16]

    @property
    def decay(self) -> float:
        """The negative FSRS-6 decay exponent, ``-w[20]``."""
        return -float(self.parameters[-1])

    def to_dict(self) -> dict[str, object]:
        return {
            "preset_id": self.preset_id,
            "parameters": list(self.parameters),
            "desired_retention": self.desired_retention,
            "learning_steps_seconds": list(self.learning_steps_seconds),
            "relearning_steps_seconds": list(self.relearning_steps_seconds),
            "maximum_interval_days": self.maximum_interval_days,
            "enable_fuzzing": self.enable_fuzzing,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> PresetConfig:
        """Parse one preset from its canonical JSON object."""
        retention = _float_or_none(payload, "desired_retention")
        if retention is None:
            raise InvalidMemorySnapshot("desired_retention is required")
        return cls(
            preset_id=_text(payload, "preset_id"),
            parameters=_number_list(payload, "parameters"),
            desired_retention=retention,
            learning_steps_seconds=(
                _int_list(payload, "learning_steps_seconds")
                if payload.get("learning_steps_seconds") is not None
                else (60, 600)
            ),
            relearning_steps_seconds=(
                _int_list(payload, "relearning_steps_seconds")
                if payload.get("relearning_steps_seconds") is not None
                else (600,)
            ),
            maximum_interval_days=_int_or_default(
                payload, "maximum_interval_days", 36500
            ),
            enable_fuzzing=_bool_or_default(payload, "enable_fuzzing", True),
            version=_int_or_default(payload, "version", 0),
        )


@dataclass(frozen=True, slots=True)
class MemorySnapshot:
    """Immutable inputs for one planning run."""

    snapshot_id: str
    subject_id: str
    created_at: datetime
    cards: tuple[CardMemoryState, ...]
    presets: Mapping[str, PresetConfig]
    source_fingerprint: str = ""
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not self.schema_version.strip():
            raise InvalidMemorySnapshot("schema_version must not be empty")
        object.__setattr__(self, "subject_id", _uuid_text(self.subject_id, "subject_id"))
        object.__setattr__(self, "created_at", _snapshot_time(self.created_at, "created_at"))
        cards = tuple(self.cards)
        seen: set[str] = set()
        for card in cards:
            if card.card_id in seen:
                raise InvalidMemorySnapshot(f"duplicate card_id: {card.card_id}")
            seen.add(card.card_id)
        object.__setattr__(self, "cards", cards)
        presets = dict(self.presets)
        for key, preset in presets.items():
            if key != preset.preset_id:
                raise InvalidMemorySnapshot(
                    f"preset key {key!r} does not match preset_id {preset.preset_id!r}"
                )
        for card in cards:
            if card.preset_id not in presets:
                raise InvalidMemorySnapshot(
                    f"card {card.card_id} references missing preset {card.preset_id}"
                )
        object.__setattr__(self, "presets", MappingProxyType(presets))

    @property
    def eligible_card_count(self) -> int:
        return len(self.cards)

    def fingerprint(self) -> str:
        """Stable SHA-256 over the canonical snapshot content."""
        payload = {
            "schema_version": self.schema_version,
            "snapshot_id": self.snapshot_id,
            "subject_id": self.subject_id,
            "created_at": _iso(self.created_at),
            "source_fingerprint": self.source_fingerprint,
            "cards": [card.to_dict() for card in sorted(self.cards, key=lambda c: c.card_id)],
            "presets": [
                preset.to_dict() for _, preset in sorted(self.presets.items())
            ],
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return sha256(encoded.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, object]:
        """Canonical JSON object for the snapshot contract."""
        return {
            "schema_version": self.schema_version,
            "snapshot_id": self.snapshot_id,
            "subject_id": self.subject_id,
            "created_at": _iso(self.created_at),
            "source_fingerprint": self.source_fingerprint,
            "cards": [card.to_dict() for card in self.cards],
            "presets": [preset.to_dict() for _, preset in sorted(self.presets.items())],
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> MemorySnapshot:
        """Parse and validate a snapshot payload.

        Only the exact ``SCHEMA_VERSION`` is accepted in v0; unknown top-level
        keys are ignored so additive minor fields do not break older readers.
        """
        schema_version = _text(payload, "schema_version")
        if schema_version != SCHEMA_VERSION:
            raise InvalidMemorySnapshot(
                f"unsupported snapshot schema_version {schema_version!r}; "
                f"expected {SCHEMA_VERSION!r}"
            )
        cards = tuple(
            CardMemoryState.from_dict(_mapping(item, "cards entry"))
            for item in _items(payload.get("cards"), "cards")
        )
        presets: dict[str, PresetConfig] = {}
        for item in _items(payload.get("presets"), "presets"):
            preset = PresetConfig.from_dict(_mapping(item, "presets entry"))
            if preset.preset_id in presets:
                raise InvalidMemorySnapshot(f"duplicate preset_id: {preset.preset_id}")
            presets[preset.preset_id] = preset
        return cls(
            snapshot_id=_text(payload, "snapshot_id"),
            subject_id=_text(payload, "subject_id"),
            created_at=_datetime_value(payload.get("created_at"), "created_at"),
            cards=cards,
            presets=presets,
            source_fingerprint=_text_or_none(payload, "source_fingerprint") or "",
            schema_version=schema_version,
        )


@dataclass(frozen=True, slots=True)
class Scope:
    """Explicit card selection; empty include sets mean 'all'."""

    include_decks: tuple[str, ...] = ()
    include_tags: tuple[str, ...] = ()
    include_card_ids: tuple[str, ...] = ()
    exclude_decks: tuple[str, ...] = ()
    exclude_tags: tuple[str, ...] = ()
    exclude_card_ids: tuple[str, ...] = ()
    exclude_suspended: bool = True
    exclude_buried: bool = True

    def to_dict(self) -> dict[str, object]:
        return {
            "include_decks": list(self.include_decks),
            "include_tags": list(self.include_tags),
            "include_card_ids": list(self.include_card_ids),
            "exclude_decks": list(self.exclude_decks),
            "exclude_tags": list(self.exclude_tags),
            "exclude_card_ids": list(self.exclude_card_ids),
            "exclude_suspended": self.exclude_suspended,
            "exclude_buried": self.exclude_buried,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> Scope:
        def _values(key: str) -> tuple[str, ...]:
            value = payload.get(key, [])
            if value is None:
                return ()
            if not isinstance(value, (list, tuple)):
                raise InvalidScenario(f"scope.{key} must be a JSON array")
            if any(not isinstance(item, str) for item in value):
                raise InvalidScenario(f"scope.{key} entries must be strings")
            return tuple(cast(list[str], list(value)))

        def _flag(key: str, default: bool) -> bool:
            value = payload.get(key, default)
            if not isinstance(value, bool):
                raise InvalidScenario(f"scope.{key} must be a boolean")
            return value

        return cls(
            include_decks=_values("include_decks"),
            include_tags=_values("include_tags"),
            include_card_ids=_values("include_card_ids"),
            exclude_decks=_values("exclude_decks"),
            exclude_tags=_values("exclude_tags"),
            exclude_card_ids=_values("exclude_card_ids"),
            exclude_suspended=_flag("exclude_suspended", True),
            exclude_buried=_flag("exclude_buried", True),
        )


@dataclass(frozen=True, slots=True)
class NewCardPolicy:
    """New-card admission policy explicitly selected by the caller."""

    mode: Literal["none", "capped", "optimizer_decides"]
    maximum_per_day: int
    candidate_pool_ref: str | None = None

    def __post_init__(self) -> None:
        if self.mode not in ("none", "capped", "optimizer_decides"):
            raise InvalidScenario(f"unknown new-card mode: {self.mode!r}")
        if type(self.maximum_per_day) is not int or self.maximum_per_day < 0:
            raise InvalidScenario("maximum_per_day must be non-negative")

    def to_dict(self) -> dict[str, object]:
        return {
            "mode": self.mode,
            "maximum_per_day": self.maximum_per_day,
            "candidate_pool_ref": self.candidate_pool_ref,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> NewCardPolicy:
        mode = payload.get("mode")
        if not isinstance(mode, str):
            raise InvalidScenario("new_card_policy.mode must be a string")
        maximum = payload.get("maximum_per_day", None if mode == "capped" else 0)
        if isinstance(maximum, bool) or not isinstance(maximum, int):
            raise InvalidScenario(
                "new_card_policy.maximum_per_day must be an integer"
            )
        pool = payload.get("candidate_pool_ref")
        if pool is not None and not isinstance(pool, str):
            raise InvalidScenario(
                "new_card_policy.candidate_pool_ref must be a string or null"
            )
        return cls(
            mode=cast(Literal["none", "capped", "optimizer_decides"], mode),
            maximum_per_day=maximum,
            candidate_pool_ref=pool,
        )


@dataclass(frozen=True, slots=True)
class Objective:
    """The objective and card weighting."""

    type: Literal["maximize_expected_recall"] = "maximize_expected_recall"
    default_card_weight: float = 1.0

    def __post_init__(self) -> None:
        if self.type != "maximize_expected_recall":
            raise InvalidScenario(f"unknown objective: {self.type!r}")
        _finite(self.default_card_weight, "default_card_weight", InvalidScenario)
        if self.default_card_weight < 0:
            raise InvalidScenario("default_card_weight must be non-negative")

    def to_dict(self) -> dict[str, object]:
        return {
            "type": self.type,
            "default_card_weight": self.default_card_weight,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> Objective:
        objective_type = payload.get("type", "maximize_expected_recall")
        if not isinstance(objective_type, str):
            raise InvalidScenario("objective.type must be a string")
        if objective_type != "maximize_expected_recall":
            raise InvalidScenario(f"unknown objective: {objective_type!r}")
        weight = payload.get("default_card_weight", 1.0)
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            raise InvalidScenario("objective.default_card_weight must be a number")
        return cls(
            type="maximize_expected_recall",
            default_card_weight=float(weight),
        )


@dataclass(frozen=True, slots=True)
class Replanning:
    """Declared caller workflow; it does not change one-shot planning."""

    mode: Literal["static", "rolling"] = "static"
    trigger: str = "after_actual_review"

    def __post_init__(self) -> None:
        if self.mode not in ("static", "rolling"):
            raise InvalidScenario(f"unknown replanning mode: {self.mode!r}")

    def to_dict(self) -> dict[str, object]:
        return {"mode": self.mode, "trigger": self.trigger}

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> Replanning:
        mode = payload.get("mode", "static")
        if mode not in ("static", "rolling"):
            raise InvalidScenario(f"unknown replanning mode: {mode!r}")
        trigger = payload.get("trigger", "after_actual_review")
        if not isinstance(trigger, str):
            raise InvalidScenario("replanning.trigger must be a string")
        return cls(mode=mode, trigger=trigger)


@dataclass(frozen=True, slots=True)
class OptimizerOptions:
    """Engine-neutral options. Unsupported keys are not silently ignored.

    ``work_unit_budget`` caps simulated review attempts per rollout and is
    deterministic. ``deadline_seconds`` is an optional wall-clock guard; a
    deadline-truncated result is machine-dependent and is labeled as partial.
    Both default to ``None`` (today's behavior).
    """

    seed: int | None = None
    search_rollouts: int = 1
    evaluation_rollouts: int = 3
    search_seed: int | None = None
    evaluation_seed: int | None = None
    work_unit_budget: int | None = None
    deadline_seconds: float | None = None

    def __post_init__(self) -> None:
        for name in ("search_rollouts", "evaluation_rollouts"):
            value = int(getattr(self, name))
            if value < 1:
                raise InvalidScenario(f"{name} must be at least one")
        for name in ("search_seed", "evaluation_seed"):
            value = getattr(self, name)
            if value is not None and value < 0:
                raise InvalidScenario(f"{name} must be non-negative")
        if self.work_unit_budget is not None and int(self.work_unit_budget) < 1:
            raise InvalidScenario("work_unit_budget must be at least one")
        if self.deadline_seconds is not None:
            _finite(self.deadline_seconds, "deadline_seconds", InvalidScenario)
            if self.deadline_seconds <= 0.0:
                raise InvalidScenario("deadline_seconds must be positive")

    def to_dict(self) -> dict[str, object]:
        return {
            "seed": self.seed,
            "search_rollouts": self.search_rollouts,
            "evaluation_rollouts": self.evaluation_rollouts,
            "search_seed": self.search_seed,
            "evaluation_seed": self.evaluation_seed,
            "work_unit_budget": self.work_unit_budget,
            "deadline_seconds": self.deadline_seconds,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> OptimizerOptions:
        def _optional_int(key: str) -> int | None:
            value = payload.get(key)
            if value is None:
                return None
            if isinstance(value, bool) or not isinstance(value, int):
                raise InvalidScenario(f"optimizer.{key} must be an integer or null")
            return value

        def _int_default(key: str, default: int) -> int:
            value = payload.get(key)
            if value is None:
                return default
            if isinstance(value, bool) or not isinstance(value, int):
                raise InvalidScenario(f"optimizer.{key} must be an integer")
            return value

        deadline = payload.get("deadline_seconds")
        if deadline is not None and (
            isinstance(deadline, bool) or not isinstance(deadline, (int, float))
        ):
            raise InvalidScenario("optimizer.deadline_seconds must be a number or null")
        return cls(
            seed=_optional_int("seed"),
            search_rollouts=_int_default("search_rollouts", 1),
            evaluation_rollouts=_int_default("evaluation_rollouts", 3),
            search_seed=_optional_int("search_seed"),
            evaluation_seed=_optional_int("evaluation_seed"),
            work_unit_budget=_optional_int("work_unit_budget"),
            deadline_seconds=None if deadline is None else float(deadline),
        )


@dataclass(frozen=True, slots=True)
class ExamScenario:
    """Exam instant, calendar, budgets, scope, and objective."""

    scenario_id: str
    exam_at: datetime
    plan_start_at: datetime
    time_zone: str
    day_start_hour: int = 4
    allowed_study_dates: tuple[date, ...] | None = None
    blackout_dates: tuple[date, ...] = ()
    daily_attempt_cap: int | None = None
    daily_attempt_caps: Mapping[date, int | None] | None = None
    total_attempt_cap: int | None = None
    daily_time_cap_seconds: int | None = None
    total_time_cap_seconds: int | None = None
    scope: Scope = field(default_factory=Scope)
    new_card_policy: NewCardPolicy = field(kw_only=True)
    objective: Objective = field(default_factory=Objective)
    baseline: Literal[
        "no_extra_reviews", "continue_standard_policy", "supplied_reference_policy"
    ] = NO_EXTRA_REVIEWS
    replanning: Replanning = field(default_factory=Replanning)
    optimizer: OptimizerOptions = field(default_factory=OptimizerOptions)

    def __post_init__(self) -> None:
        if not self.scenario_id.strip():
            raise InvalidScenario("scenario_id must not be empty")
        exam_at = _scenario_time(self.exam_at, "exam_at")
        plan_start_at = _scenario_time(self.plan_start_at, "plan_start_at")
        object.__setattr__(self, "exam_at", exam_at)
        object.__setattr__(self, "plan_start_at", plan_start_at)
        if exam_at <= plan_start_at:
            raise InvalidScenario("exam_at must be after plan_start_at")
        try:
            ZoneInfo(self.time_zone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise InvalidScenario(f"unknown time_zone: {self.time_zone!r}") from exc
        if not 0 <= self.day_start_hour <= 23:
            raise InvalidScenario("day_start_hour must be between 0 and 23")
        if self.allowed_study_dates is not None:
            if not self.allowed_study_dates:
                raise InvalidScenario("allowed_study_dates must not be empty when supplied")
            object.__setattr__(
                self,
                "allowed_study_dates",
                tuple(
                    sorted(
                        {
                            _study_day(day, "allowed_study_dates")
                            for day in self.allowed_study_dates
                        }
                    )
                ),
            )
        object.__setattr__(
            self,
            "blackout_dates",
            tuple(
                sorted(
                    {_study_day(day, "blackout_dates") for day in self.blackout_dates}
                )
            ),
        )
        if self.daily_attempt_cap is not None and self.daily_attempt_cap < 0:
            raise InvalidScenario("daily_attempt_cap must be non-negative")
        if self.daily_attempt_cap is not None and self.daily_attempt_caps is not None:
            raise InvalidScenario(
                "supply either daily_attempt_cap or daily_attempt_caps, not both"
            )
        if self.daily_attempt_caps is not None:
            caps = {
                _study_day(day, "daily_attempt_caps"): cap
                for day, cap in self.daily_attempt_caps.items()
            }
            for day, cap in caps.items():
                if cap is not None and (type(cap) is not int or cap < 0):
                    raise InvalidScenario(f"daily attempt cap for {day} must be a nonnegative integer or null")
            object.__setattr__(self, "daily_attempt_caps", MappingProxyType(caps))
        for label, value in (
            ("total_attempt_cap", self.total_attempt_cap),
            ("daily_time_cap_seconds", self.daily_time_cap_seconds),
            ("total_time_cap_seconds", self.total_time_cap_seconds),
        ):
            if value is not None and value < 0:
                raise InvalidScenario(f"{label} must be non-negative")
        if self.baseline not in (
            "no_extra_reviews",
            "continue_standard_policy",
            "supplied_reference_policy",
        ):
            raise InvalidScenario(f"unknown baseline: {self.baseline!r}")

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": SCHEMA_VERSION,
            "scenario_id": self.scenario_id,
            "exam_at": _iso(self.exam_at),
            "plan_start_at": _iso(self.plan_start_at),
            "time_zone": self.time_zone,
            "day_start_hour": self.day_start_hour,
            "allowed_study_dates": (
                None
                if self.allowed_study_dates is None
                else [day.isoformat() for day in self.allowed_study_dates]
            ),
            "blackout_dates": [day.isoformat() for day in self.blackout_dates],
            "daily_attempt_cap": self.daily_attempt_cap,
            "daily_attempt_caps": (
                None
                if self.daily_attempt_caps is None
                else {
                    day.isoformat(): cap
                    for day, cap in sorted(self.daily_attempt_caps.items())
                }
            ),
            "total_attempt_cap": self.total_attempt_cap,
            "daily_time_cap_seconds": self.daily_time_cap_seconds,
            "total_time_cap_seconds": self.total_time_cap_seconds,
            "scope": self.scope.to_dict(),
            "new_card_policy": self.new_card_policy.to_dict(),
            "objective": self.objective.to_dict(),
            "baseline": self.baseline,
            "replanning": self.replanning.to_dict(),
            "optimizer": self.optimizer.to_dict(),
            "seed": self.optimizer.seed,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> ExamScenario:
        """Rebuild a scenario from its canonical JSON object.

        Unknown additive keys are ignored. A ``schema_version`` is validated when
        present; payloads written before it was added remain readable.
        """
        if not isinstance(payload, Mapping):
            raise InvalidScenario("scenario payload must be a JSON object")
        version = payload.get("schema_version")
        if version is not None and version != SCHEMA_VERSION:
            raise InvalidScenario(
                f"unsupported scenario schema_version {version!r}; "
                f"expected {SCHEMA_VERSION!r}"
            )

        def _text_field(key: str) -> str:
            value = payload.get(key)
            if not isinstance(value, str) or not value:
                raise InvalidScenario(f"{key} must be a non-empty string")
            return value

        def _time_field(key: str) -> datetime:
            value = payload.get(key)
            if not isinstance(value, str):
                raise InvalidScenario(f"{key} must be an ISO-8601 string")
            try:
                return datetime.fromisoformat(value)
            except ValueError as exc:
                raise InvalidScenario(f"{key} is not a valid ISO-8601 timestamp") from exc

        def _optional_int(key: str) -> int | None:
            value = payload.get(key)
            if value is None:
                return None
            if isinstance(value, bool) or not isinstance(value, int):
                raise InvalidScenario(f"{key} must be an integer or null")
            return value

        def _int_default(key: str, default: int) -> int:
            value = payload.get(key)
            if value is None:
                return default
            if isinstance(value, bool) or not isinstance(value, int):
                raise InvalidScenario(f"{key} must be an integer")
            return value

        def _mapping_field(key: str) -> Mapping[str, object]:
            value = payload.get(key)
            if value is None:
                return {}
            if not isinstance(value, Mapping):
                raise InvalidScenario(f"{key} must be a JSON object")
            return cast(Mapping[str, object], value)

        def _date_list(key: str, *, optional: bool) -> tuple[date, ...] | None:
            value = payload.get(key)
            if value is None:
                return None if optional else ()
            if not isinstance(value, (list, tuple)):
                raise InvalidScenario(f"{key} must be a JSON array")
            result: list[date] = []
            for item in value:
                if not isinstance(item, str):
                    raise InvalidScenario(f"{key} entries must be ISO date strings")
                try:
                    result.append(date.fromisoformat(item))
                except ValueError as exc:
                    raise InvalidScenario(
                        f"{key} contains an invalid ISO date"
                    ) from exc
            return tuple(result)

        def _cap_map(key: str) -> dict[date, int | None] | None:
            value = payload.get(key)
            if value is None:
                return None
            if not isinstance(value, Mapping):
                raise InvalidScenario(f"{key} must be a JSON object")
            result: dict[date, int | None] = {}
            for day_text, cap in value.items():
                if not isinstance(day_text, str):
                    raise InvalidScenario(f"{key} keys must be ISO date strings")
                if cap is not None and type(cap) is not int:
                    raise InvalidScenario(f"{key} values must be integers or null")
                try:
                    result[date.fromisoformat(day_text)] = cap
                except ValueError as exc:
                    raise InvalidScenario(
                        f"{key} contains an invalid ISO date"
                    ) from exc
            return result

        baseline = payload.get("baseline", NO_EXTRA_REVIEWS)
        if not isinstance(baseline, str):
            raise InvalidScenario("baseline must be a string")

        optimizer_payload = _mapping_field("optimizer")
        if not optimizer_payload and payload.get("seed") is not None:
            # Legacy payloads carried only a top-level seed.
            optimizer_payload = {"seed": payload.get("seed")}

        return cls(
            scenario_id=_text_field("scenario_id"),
            exam_at=_time_field("exam_at"),
            plan_start_at=_time_field("plan_start_at"),
            time_zone=_text_field("time_zone"),
            day_start_hour=_int_default("day_start_hour", 4),
            allowed_study_dates=_date_list("allowed_study_dates", optional=True),
            blackout_dates=_date_list("blackout_dates", optional=False) or (),
            daily_attempt_cap=_optional_int("daily_attempt_cap"),
            daily_attempt_caps=_cap_map("daily_attempt_caps"),
            total_attempt_cap=_optional_int("total_attempt_cap"),
            daily_time_cap_seconds=_optional_int("daily_time_cap_seconds"),
            total_time_cap_seconds=_optional_int("total_time_cap_seconds"),
            scope=Scope.from_dict(_mapping_field("scope")),
            new_card_policy=NewCardPolicy.from_dict(
                _mapping_field("new_card_policy")
            ),
            objective=Objective.from_dict(_mapping_field("objective")),
            baseline=cast(
                Literal[
                    "no_extra_reviews",
                    "continue_standard_policy",
                    "supplied_reference_policy",
                ],
                baseline,
            ),
            replanning=Replanning.from_dict(_mapping_field("replanning")),
            optimizer=OptimizerOptions.from_dict(optimizer_payload),
        )


@dataclass(frozen=True, slots=True)
class Transition:
    """One simulated rating outcome, independent of persistence."""

    rating: Rating
    state_before: CardState
    step_before: int | None
    stability_before: float | None
    difficulty_before: float | None
    state_after: CardState
    step_after: int | None
    stability_after: float
    difficulty_after: float
    due_at: datetime
    interval_days: int
    interval_seconds: int
    elapsed_study_days: int
    elapsed_engine_days: int


@dataclass(frozen=True, slots=True)
class PlannedAction:
    """One intended rating submission; advisory, not a guarantee."""

    card_id: str
    action_type: Literal["review"] = "review"
    priority: int = 1
    estimated_marginal_gain: float | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "card_id": self.card_id,
            "action_type": self.action_type,
            "priority": self.priority,
            "estimated_marginal_gain": self.estimated_marginal_gain,
        }


@dataclass(frozen=True, slots=True)
class DailyPlan:
    """Ordered intended actions for one local study day."""

    study_date: date
    planned_actions: tuple[PlannedAction, ...]
    expected_attempts: int
    attempt_cap: int | None
    remaining_budget: int | None
    contingency: str = (
        "On an unexpected Again, replan or reserve attempts for relearning; "
        "later actions may be displaced."
    )

    def to_dict(self) -> dict[str, object]:
        return {
            "study_date": self.study_date.isoformat(),
            "planned_actions": [action.to_dict() for action in self.planned_actions],
            "expected_attempts": self.expected_attempts,
            "attempt_cap": self.attempt_cap,
            "remaining_budget": self.remaining_budget,
            "contingency": self.contingency,
        }


@dataclass(frozen=True, slots=True)
class Predictions:
    """Baseline and optimized estimates with their exact denominator."""

    estimate_kind: Literal[
        "deterministic_good_proxy", "expected_gain_proxy", "monte_carlo"
    ]
    baseline: Literal["no_extra_reviews"]
    denominator: Literal["all_eligible_cards"]
    no_extra_review_weighted_recall: float
    no_extra_review_unweighted_recall: float
    optimized_weighted_recall: float
    optimized_unweighted_recall: float
    delta_weighted_recall: float
    delta_fraction_of_baseline: float | None
    mean_terminal_recall: float
    eligible_cards: int
    unlearned_cards: int
    cards_not_selected: int

    def to_dict(self) -> dict[str, object]:
        return {
            "estimate_kind": self.estimate_kind,
            "baseline": self.baseline,
            "denominator": self.denominator,
            "no_extra_review_weighted_recall": self.no_extra_review_weighted_recall,
            "no_extra_review_unweighted_recall": self.no_extra_review_unweighted_recall,
            "optimized_weighted_recall": self.optimized_weighted_recall,
            "optimized_unweighted_recall": self.optimized_unweighted_recall,
            "delta_weighted_recall": self.delta_weighted_recall,
            "delta_fraction_of_baseline": self.delta_fraction_of_baseline,
            "mean_terminal_recall": self.mean_terminal_recall,
            "eligible_cards": self.eligible_cards,
            "unlearned_cards": self.unlearned_cards,
            "cards_not_selected": self.cards_not_selected,
        }


@dataclass(frozen=True, slots=True)
class ScheduleResult:
    """One plan plus provenance, status, and conservative warnings."""

    run_id: str
    scenario_id: str
    snapshot_fingerprint: str
    status: ScheduleStatus
    engine_id: str
    engine_version: str
    memory_model_id: str
    memory_model_version: str
    seed: int | None
    exam_at: datetime
    daily_plan: tuple[DailyPlan, ...]
    predictions: Predictions
    warnings: tuple[str, ...]
    diagnostics: Mapping[str, object]
    quality: Mapping[str, object] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "exam_at", _scenario_time(self.exam_at, "exam_at"))
        object.__setattr__(self, "warnings", tuple(self.warnings))
        object.__setattr__(self, "diagnostics", MappingProxyType(dict(self.diagnostics)))
        object.__setattr__(self, "quality", MappingProxyType(dict(self.quality)))

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "scenario_id": self.scenario_id,
            "snapshot_fingerprint": self.snapshot_fingerprint,
            "status": self.status.value,
            "engine_id": self.engine_id,
            "engine_version": self.engine_version,
            "memory_model_id": self.memory_model_id,
            "memory_model_version": self.memory_model_version,
            "seed": self.seed,
            "exam_at": _iso(self.exam_at),
            "daily_plan": [day.to_dict() for day in self.daily_plan],
            "predictions": self.predictions.to_dict(),
            "warnings": list(self.warnings),
            "diagnostics": dict(self.diagnostics),
            "quality": dict(self.quality),
        }


@dataclass(frozen=True, slots=True)
class SimulationResult:
    """One stochastic simulation of a policy, with realized attempt usage."""

    run_id: str
    scenario_id: str
    snapshot_fingerprint: str
    seed: int
    status: ScheduleStatus
    engine_id: str
    engine_version: str
    memory_model_id: str
    memory_model_version: str
    grade_model_id: str
    grade_model_version: str
    policy_id: str
    weighted_recall: float
    unweighted_recall: float
    mean_terminal_recall: float
    eligible_cards: int
    unlearned_cards: int
    incomplete_learning_cards: int
    total_attempts: int
    attempts_by_day: Mapping[date, int]
    grade_counts: Mapping[str, int]
    per_card_recall: Mapping[str, float]
    warnings: tuple[str, ...]
    termination_reason: Literal["completed", "work_unit_budget", "deadline"] = "completed"
    truncated: bool = False
    work_units_used: int = 0
    fuzz_preview: bool = False
    fuzz_seed: int | None = None
    actions_by_day: Mapping[date, tuple[str, ...]] = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.work_units_used < 0:
            raise InvalidScenario("work_units_used must be non-negative")
        if self.work_units_used > self.total_attempts:
            raise InvalidScenario("work_units_used cannot exceed total_attempts")
        if self.truncated and self.termination_reason == "completed":
            raise InvalidScenario("a truncated result needs a termination reason")
        if not self.truncated and self.termination_reason != "completed":
            raise InvalidScenario("a completed result cannot report a stop reason")
        if self.fuzz_seed is not None and self.fuzz_seed < 0:
            raise InvalidScenario("fuzz_seed must be non-negative")
        if self.fuzz_preview != (self.fuzz_seed is not None):
            raise InvalidScenario(
                "fuzz_preview and fuzz_seed must be supplied together"
            )
        object.__setattr__(
            self, "attempts_by_day", MappingProxyType(dict(self.attempts_by_day))
        )
        object.__setattr__(
            self, "grade_counts", MappingProxyType(dict(self.grade_counts))
        )
        object.__setattr__(
            self, "per_card_recall", MappingProxyType(dict(self.per_card_recall))
        )
        object.__setattr__(
            self,
            "actions_by_day",
            MappingProxyType(
                {
                    day: tuple(card_ids)
                    for day, card_ids in self.actions_by_day.items()
                }
            ),
        )
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "scenario_id": self.scenario_id,
            "snapshot_fingerprint": self.snapshot_fingerprint,
            "seed": self.seed,
            "status": self.status.value,
            "engine_id": self.engine_id,
            "engine_version": self.engine_version,
            "memory_model_id": self.memory_model_id,
            "memory_model_version": self.memory_model_version,
            "grade_model_id": self.grade_model_id,
            "grade_model_version": self.grade_model_version,
            "policy_id": self.policy_id,
            "weighted_recall": self.weighted_recall,
            "unweighted_recall": self.unweighted_recall,
            "mean_terminal_recall": self.mean_terminal_recall,
            "eligible_cards": self.eligible_cards,
            "unlearned_cards": self.unlearned_cards,
            "incomplete_learning_cards": self.incomplete_learning_cards,
            "total_attempts": self.total_attempts,
            "attempts_by_day": {
                day.isoformat(): count
                for day, count in sorted(self.attempts_by_day.items())
            },
            "grade_counts": dict(sorted(self.grade_counts.items())),
            "per_card_recall": dict(sorted(self.per_card_recall.items())),
            "actions_by_day": {
                day.isoformat(): list(card_ids)
                for day, card_ids in sorted(self.actions_by_day.items())
            },
            "warnings": list(self.warnings),
            "termination_reason": self.termination_reason,
            "truncated": self.truncated,
            "work_units_used": self.work_units_used,
            "fuzz_preview": self.fuzz_preview,
            "fuzz_seed": self.fuzz_seed,
        }


@dataclass(frozen=True, slots=True)
class BaselineForecast:
    """No-extra-review projection with full provenance.

    The baseline is explicitly ``no_extra_reviews``: present states are frozen
    until the exam and due cards are **not** assumed to be reviewed. NEW cards
    contribute ``0.0`` and remain in the denominator, reported as unlearned.
    """

    run_id: str
    scenario_id: str
    snapshot_id: str
    snapshot_fingerprint: str
    source_fingerprint: str
    exam_at: datetime
    status: ScheduleStatus
    baseline: Literal["no_extra_reviews"]
    denominator: Literal["all_eligible_cards"]
    engine_id: str
    engine_version: str
    memory_model_id: str
    memory_model_version: str
    parameter_hashes: tuple[tuple[str, str], ...]
    weighted_recall: float
    unweighted_recall: float
    mean_terminal_recall: float
    eligible_cards: int
    unlearned_cards: int
    per_card_recall: Mapping[str, float]
    counts_by_state: Mapping[str, int]
    warnings: tuple[str, ...]
    schema_version: str = SCHEMA_VERSION

    def __post_init__(self) -> None:
        object.__setattr__(self, "exam_at", _scenario_time(self.exam_at, "exam_at"))
        object.__setattr__(
            self, "per_card_recall", MappingProxyType(dict(self.per_card_recall))
        )
        object.__setattr__(
            self, "counts_by_state", MappingProxyType(dict(self.counts_by_state))
        )
        object.__setattr__(self, "parameter_hashes", tuple(self.parameter_hashes))
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "scenario_id": self.scenario_id,
            "snapshot_id": self.snapshot_id,
            "snapshot_fingerprint": self.snapshot_fingerprint,
            "source_fingerprint": self.source_fingerprint,
            "exam_at": _iso(self.exam_at),
            "status": self.status.value,
            "baseline": self.baseline,
            "denominator": self.denominator,
            "engine_id": self.engine_id,
            "engine_version": self.engine_version,
            "memory_model_id": self.memory_model_id,
            "memory_model_version": self.memory_model_version,
            "parameter_hashes": dict(sorted(self.parameter_hashes)),
            "weighted_recall": self.weighted_recall,
            "unweighted_recall": self.unweighted_recall,
            "mean_terminal_recall": self.mean_terminal_recall,
            "eligible_cards": self.eligible_cards,
            "unlearned_cards": self.unlearned_cards,
            "per_card_recall": dict(sorted(self.per_card_recall.items())),
            "counts_by_state": dict(sorted(self.counts_by_state.items())),
            "warnings": list(self.warnings),
        }
