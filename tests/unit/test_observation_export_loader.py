"""Loader tests for the app's exam calibration observations export (schema 1)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from typing import Any, cast

import pytest

from fsrs_exam_optimizer import CardState, InvalidScenario, Rating, ReviewObservation
from fsrs_exam_optimizer.behavior.export import (
    CALIBRATION_OBSERVATIONS_SCHEMA,
    load_calibration_observations,
)

_BASE = datetime(2026, 11, 17, 12, 0, tzinfo=UTC)
_USER_ID = "user-secret-0000"
_CARD_ID = "card-secret-1111"


def _observation(index: int = 0, **overrides: object) -> ReviewObservation:
    fields: dict[str, Any] = {
        "card_id": _CARD_ID,
        "review_time": _BASE + timedelta(minutes=index),
        "study_day": date(2026, 11, 17),
        "rating": Rating.GOOD,
        "state_before": CardState.REVIEW,
        "state_after": CardState.REVIEW,
        "sequence": index,
        "log_id": f"log-{index}",
        "stability_before": 8.0,
        "stability_after": 10.0,
        "difficulty_before": 5.0,
        "difficulty_after": 5.0,
        "elapsed_study_days": 5,
        "elapsed_engine_days": 5,
        "scheduled_interval_days": 10,
        "scheduled_interval_seconds": 864000,
        "timezone": "America/Denver",
        "day_start_hour": 4,
        "source_kind": "normal",
    }
    fields.update(overrides)
    return ReviewObservation(**fields)


def _export_payload(
    observations: list[ReviewObservation],
    *,
    include_post_reset: bool = False,
    total_count: int | None = None,
    eligible_count: int | None = None,
    excluded_post_reset: int | None = None,
    count: int | None = None,
    rows: list[dict[str, object]] | None = None,
    schema: object = CALIBRATION_OBSERVATIONS_SCHEMA,
    source: object = "real",
    personalized: object = False,
) -> dict[str, object]:
    payload_rows = (
        rows if rows is not None else [item.to_dict() for item in observations]
    )
    total = len(observations) if total_count is None else total_count
    excluded = 0 if excluded_post_reset is None else excluded_post_reset
    eligible = total - excluded if eligible_count is None else eligible_count
    included = len(payload_rows) if count is None else count
    return {
        "schema": schema,
        "generated_at": "2026-11-18T00:00:00+00:00",
        "source": source,
        "personalized": personalized,
        "user_id": _USER_ID,
        "window": {"since": None, "until": None},
        "include_post_reset": include_post_reset,
        "count": included,
        "eligible_count": eligible,
        "total_count": total,
        "excluded_post_reset": excluded,
        "minimum_data": {
            "minimum_observations": 50,
            "eligible_observations": eligible,
            "meets_minimum": eligible >= 50,
        },
        "observations": payload_rows,
        "reset_boundaries": [],
        "real_fitting": {"gated": True, "statement": "gated"},
        "warnings": [],
    }


def _first_row(payload: dict[str, object]) -> dict[str, object]:
    rows = cast("list[dict[str, object]]", payload["observations"])
    return rows[0]


def _reset_rows() -> tuple[ReviewObservation, ReviewObservation]:
    first = _observation(0)
    reset = _observation(
        1,
        sequence=1,
        state_before=CardState.NEW,
        state_after=CardState.LEARNING,
    )
    return first, reset


def test_round_trip_from_to_dict() -> None:
    observation = _observation(0)
    payload = _export_payload([observation])

    observations, metadata = load_calibration_observations(payload)

    assert len(observations) == 1
    assert observations[0].to_dict() == observation.to_dict()
    assert metadata.to_dict() == {
        "schema": CALIBRATION_OBSERVATIONS_SCHEMA,
        "source": "real",
        "personalized": False,
        "total_count": 1,
        "eligible_count": 1,
        "included_count": 1,
        "excluded_post_reset": 0,
        "window": {"since": None, "until": None},
        "reset_boundary_count": 0,
        "warnings": [],
    }


def test_enum_integer_values_are_tolerated() -> None:
    payload = _export_payload([_observation(0)])
    row = _first_row(payload)
    row["rating"] = int(Rating.EASY)
    row["state_before"] = int(CardState.LEARNING)

    observations, _ = load_calibration_observations(payload)

    assert observations[0].rating is Rating.EASY
    assert observations[0].state_before is CardState.LEARNING


def test_unknown_additive_keys_are_ignored() -> None:
    payload = _export_payload([_observation(0)])
    _first_row(payload)["card_text"] = "never read"

    observations, _ = load_calibration_observations(payload)

    assert not hasattr(observations[0], "card_text")


def test_wrong_schema_is_rejected() -> None:
    payload = _export_payload([_observation(0)])
    payload["schema"] = "exam_calibration_observations/2"

    with pytest.raises(InvalidScenario):
        load_calibration_observations(payload)


def test_wrong_source_is_rejected() -> None:
    payload = _export_payload([_observation(0)])
    payload["source"] = "synthetic"

    with pytest.raises(InvalidScenario):
        load_calibration_observations(payload)


def test_personalized_true_is_rejected() -> None:
    payload = _export_payload([_observation(0)], personalized=True)

    with pytest.raises(InvalidScenario):
        load_calibration_observations(payload)


def test_post_reset_rows_are_rejected_by_default() -> None:
    first, reset = _reset_rows()
    payload = _export_payload(
        [first, reset], include_post_reset=True, excluded_post_reset=1
    )

    with pytest.raises(InvalidScenario):
        load_calibration_observations(payload)


def test_post_reset_rows_are_allowed_with_the_flag() -> None:
    first, reset = _reset_rows()
    payload = _export_payload(
        [first, reset], include_post_reset=True, excluded_post_reset=1
    )
    payload["reset_boundaries"] = [
        {
            "card_id": _CARD_ID,
            "episode_index": 1,
            "starts_at": reset.review_time.isoformat(),
            "observation_count": 1,
            "preceding_observation_at": first.review_time.isoformat(),
        }
    ]

    observations, metadata = load_calibration_observations(
        payload, allow_post_reset=True
    )

    assert len(observations) == 2
    assert metadata.excluded_post_reset == 1
    assert metadata.reset_boundary_count == 1


def test_count_mismatch_is_rejected() -> None:
    payload = _export_payload([_observation(0)])
    payload["count"] = 5

    with pytest.raises(InvalidScenario):
        load_calibration_observations(payload)


def test_inconsistent_totals_are_rejected() -> None:
    payload = _export_payload([_observation(0)], total_count=3)

    with pytest.raises(InvalidScenario):
        load_calibration_observations(payload)


@pytest.mark.parametrize(
    "value", ["not-a-timestamp", "2026-11-17T12:00:00"]
)
def test_invalid_timestamp_is_rejected(value: str) -> None:
    payload = _export_payload([_observation(0)])
    _first_row(payload)["review_time"] = value

    with pytest.raises(InvalidScenario):
        load_calibration_observations(payload)


def test_empty_history_is_accepted() -> None:
    payload = _export_payload([])

    observations, metadata = load_calibration_observations(payload)

    assert observations == ()
    assert metadata.total_count == 0
    assert metadata.eligible_count == 0
    assert metadata.included_count == 0


def test_metadata_omits_user_id_and_card_content() -> None:
    payload = _export_payload([_observation(0)])

    _, metadata = load_calibration_observations(payload)
    metadata_dict = metadata.to_dict()
    serialized = json.dumps(metadata_dict)

    assert "user_id" not in metadata_dict
    assert "observations" not in metadata_dict
    assert _USER_ID not in serialized
    assert _CARD_ID not in serialized
