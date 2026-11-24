"""Load the application's calibration observations export (schema 1).

The app emits a local-only ``exam_calibration_observations/1`` artifact from its
append-only review log (app ADR 0187). This module parses that artifact back
into neutral :class:`ReviewObservation` values and a small, content-free
metadata summary. It never logs or prints the user id, card ids, or row content.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import cast

from ..contracts.behavior import ReviewObservation
from ..contracts.errors import InvalidScenario
from .observations import sort_observations, split_reset_episodes

CALIBRATION_OBSERVATIONS_SCHEMA = "exam_calibration_observations/1"
CALIBRATION_OBSERVATIONS_SOURCE = "real"


@dataclass(frozen=True, slots=True)
class CalibrationExportMetadata:
    """Content-free provenance summary of a loaded export.

    ``to_dict()`` deliberately omits the app's ``user_id``, every card id, and
    every per-review row: only schema/version provenance, window bounds, and
    aggregate counts survive.
    """

    schema: str
    source: str
    personalized: bool
    total_count: int
    eligible_count: int
    included_count: int
    excluded_post_reset: int
    since: datetime | None = None
    until: datetime | None = None
    reset_boundary_count: int = 0
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.schema != CALIBRATION_OBSERVATIONS_SCHEMA:
            raise InvalidScenario(
                f"schema must be {CALIBRATION_OBSERVATIONS_SCHEMA!r}"
            )
        if self.source != CALIBRATION_OBSERVATIONS_SOURCE:
            raise InvalidScenario(
                f"source must be {CALIBRATION_OBSERVATIONS_SOURCE!r}"
            )
        if self.personalized:
            raise InvalidScenario("an observations export is not a personalized model")
        for name in (
            "total_count",
            "eligible_count",
            "included_count",
            "excluded_post_reset",
            "reset_boundary_count",
        ):
            if getattr(self, name) < 0:
                raise InvalidScenario(f"{name} must be non-negative")
        if self.total_count != self.eligible_count + self.excluded_post_reset:
            raise InvalidScenario(
                "total_count must equal eligible_count + excluded_post_reset"
            )
        for name in ("since", "until"):
            value = getattr(self, name)
            if value is not None and (
                value.tzinfo is None or value.utcoffset() is None
            ):
                raise InvalidScenario(f"window {name} must be timezone-aware")
        object.__setattr__(self, "warnings", tuple(self.warnings))

    def to_dict(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "source": self.source,
            "personalized": self.personalized,
            "total_count": self.total_count,
            "eligible_count": self.eligible_count,
            "included_count": self.included_count,
            "excluded_post_reset": self.excluded_post_reset,
            "window": {
                "since": None if self.since is None else self.since.isoformat(),
                "until": None if self.until is None else self.until.isoformat(),
            },
            "reset_boundary_count": self.reset_boundary_count,
            "warnings": list(self.warnings),
        }


def load_calibration_observations(
    payload: Mapping[str, object],
    *,
    allow_post_reset: bool = False,
) -> tuple[tuple[ReviewObservation, ...], CalibrationExportMetadata]:
    """Parse the app's ``exam_calibration_observations/1`` export.

    The schema, ``source``, and non-personalized label are enforced. Rows are
    parsed through :meth:`ReviewObservation.from_dict` and returned in the
    canonical F-10 order. Post-reset rows are rejected unless
    ``allow_post_reset`` is set, which is diagnostics-only (F-10/ADR-0180).
    Aggregate counts must be internally consistent and match the payload.
    """
    if not isinstance(payload, Mapping):
        raise InvalidScenario("calibration export payload must be a mapping")

    schema = payload.get("schema")
    if schema != CALIBRATION_OBSERVATIONS_SCHEMA:
        raise InvalidScenario(
            f"unsupported observations export schema: expected "
            f"{CALIBRATION_OBSERVATIONS_SCHEMA!r}"
        )

    source = payload.get("source")
    if source != CALIBRATION_OBSERVATIONS_SOURCE:
        raise InvalidScenario(
            f"observations export source must be {CALIBRATION_OBSERVATIONS_SOURCE!r}"
        )

    if payload.get("personalized") is not False:
        raise InvalidScenario(
            "observations export must declare personalized=false; it is not a model"
        )

    include_post_reset = payload.get("include_post_reset", False)
    if not isinstance(include_post_reset, bool):
        raise InvalidScenario("include_post_reset must be a boolean")

    raw_observations = payload.get("observations")
    if not isinstance(raw_observations, list):
        raise InvalidScenario("observations must be a list")

    parsed = tuple(
        ReviewObservation.from_dict(_as_mapping(item, "observation"))
        for item in raw_observations
    )
    observations = sort_observations(parsed)

    total_count = _count(payload, "total_count")
    eligible_count = _count(payload, "eligible_count")
    excluded_post_reset = _count(payload, "excluded_post_reset")
    included_count = _count(payload, "count")

    episodes = split_reset_episodes(observations)
    post_reset_count = sum(
        len(episode.observations)
        for episode in episodes
        if episode.starts_at_reset
    )
    computed_boundaries = sum(1 for episode in episodes if episode.starts_at_reset)
    reset_boundary_count = _boundary_count(payload, computed_boundaries)

    if total_count != eligible_count + excluded_post_reset:
        raise InvalidScenario(
            "observations export counts are inconsistent: total_count must equal "
            "eligible_count + excluded_post_reset"
        )
    if len(observations) != included_count:
        raise InvalidScenario(
            "observations export 'count' must match the number of observations"
        )
    if include_post_reset:
        if included_count != total_count:
            raise InvalidScenario(
                "an include_post_reset export must include total_count observations"
            )
        if post_reset_count != excluded_post_reset:
            raise InvalidScenario(
                "observations export post-reset counts are inconsistent"
            )
    elif included_count != eligible_count or post_reset_count:
        raise InvalidScenario(
            "an eligible-only export must include eligible_count observations and "
            "no post-reset rows"
        )

    if post_reset_count and not allow_post_reset:
        raise InvalidScenario(
            f"observations export contains {post_reset_count} post-reset "
            "observation(s); pass allow_post_reset=True for diagnostics only"
        )

    since, until = _window(payload)
    metadata = CalibrationExportMetadata(
        schema=CALIBRATION_OBSERVATIONS_SCHEMA,
        source=CALIBRATION_OBSERVATIONS_SOURCE,
        personalized=False,
        total_count=total_count,
        eligible_count=eligible_count,
        included_count=included_count,
        excluded_post_reset=excluded_post_reset,
        since=since,
        until=until,
        reset_boundary_count=reset_boundary_count,
        warnings=_warnings(payload.get("warnings")),
    )
    return observations, metadata


def _as_mapping(value: object, name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise InvalidScenario(f"{name} must be an object")
    return cast("Mapping[str, object]", value)


def _count(payload: Mapping[str, object], key: str) -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidScenario(f"{key} must be a non-negative integer")
    if value < 0:
        raise InvalidScenario(f"{key} must be a non-negative integer")
    return value


def _boundary_count(payload: Mapping[str, object], computed: int) -> int:
    value = payload.get("reset_boundaries")
    if value is None:
        return computed
    if not isinstance(value, list):
        raise InvalidScenario("reset_boundaries must be a list")
    for item in value:
        _as_mapping(item, "reset boundary")
    return len(value)


def _window(payload: Mapping[str, object]) -> tuple[datetime | None, datetime | None]:
    value = payload.get("window")
    if value is None:
        return None, None
    window = _as_mapping(value, "window")
    return (
        _optional_datetime(window.get("since"), "window.since"),
        _optional_datetime(window.get("until"), "window.until"),
    )


def _optional_datetime(value: object, name: str) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as exc:
            raise InvalidScenario(f"{name} must be an ISO-8601 timestamp") from exc
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise InvalidScenario(f"{name} must be an ISO-8601 timestamp")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise InvalidScenario(f"{name} must be timezone-aware")
    return parsed


def _warnings(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise InvalidScenario("warnings must be a list")
    result: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise InvalidScenario("warnings must contain only strings")
        result.append(item)
    return tuple(result)


__all__ = [
    "CALIBRATION_OBSERVATIONS_SCHEMA",
    "CALIBRATION_OBSERVATIONS_SOURCE",
    "CalibrationExportMetadata",
    "load_calibration_observations",
]
