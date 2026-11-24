"""Map ``fsrs_cards`` ``review_logs`` rows to neutral observations (SLICE-07B).

This is the library-side, read-only reader for the application's active SQLite
database. It mirrors the application's own adapter
(``infrastructure/exam_optimizer/observations.py``) but reads SQLite directly so
the library tooling needs no app import:

- ``log_id`` BLOB -> lowercase hex string;
- ``review_time`` integer microseconds since the Unix epoch -> aware UTC datetime;
- ``study_day`` integer epoch days -> ``date``;
- ``state_before``/``state_after``/``rating`` integers -> contract enums.

No row is written, and no note text, tags, deck names, display names, emails, or
password hashes are read: only the numeric/identifier ``review_logs`` columns
needed for calibration. Callers must print or persist aggregate metrics only.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from fsrs_exam_optimizer import (
    CardState,
    Rating,
    ReviewObservation,
    sort_observations,
)

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_EPOCH_DATE = date(1970, 1, 1)
_SOURCE_KIND = "app_review_log"

_COLUMNS = (
    "log_id",
    "user_id",
    "card_id",
    "preset_version",
    "sequence",
    "parameters_hash",
    "rating",
    "review_time",
    "study_day",
    "timezone",
    "day_start_hour",
    "elapsed_study_days",
    "elapsed_engine_days",
    "effective_desired_retention",
    "state_before",
    "step_before",
    "stability_before",
    "difficulty_before",
    "state_after",
    "step_after",
    "stability_after",
    "difficulty_after",
    "scheduled_interval_days",
    "scheduled_interval_seconds",
    "duration_ms",
)


def _utc_from_micros(value: object) -> datetime:
    return _EPOCH + timedelta(microseconds=_int_value(value, "review_time"))


def _date_from_epoch_days(value: object) -> date:
    return _EPOCH_DATE + timedelta(days=_int_value(value, "study_day"))


def _hex_id(value: object) -> str:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    text = str(value).strip().lower().replace("-", "")
    if not text:
        raise ValueError("log_id must not be empty")
    return text


def _str_value(value: object, key: str) -> str:
    if value is None:
        raise ValueError(f"review log column {key!r} must not be null")
    return str(value)


def _optional_str(value: object, key: str) -> str | None:
    if value is None:
        return None
    return str(value)


def _int_value(value: object, key: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        return int(value)
    raise TypeError(f"review log column {key!r} is not an integer")


def _optional_int(value: object, key: str) -> int | None:
    if value is None:
        return None
    return _int_value(value, key)


def _float_value(value: object, key: str) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        return float(value)
    raise TypeError(f"review log column {key!r} is not a number")


def _optional_float(value: object, key: str) -> float | None:
    if value is None:
        return None
    return _float_value(value, key)


def _observation_from_row(row: sqlite3.Row) -> ReviewObservation:
    return ReviewObservation(
        card_id=_str_value(row["card_id"], "card_id"),
        review_time=_utc_from_micros(row["review_time"]),
        study_day=_date_from_epoch_days(row["study_day"]),
        rating=Rating(_int_value(row["rating"], "rating")),
        state_before=CardState(_int_value(row["state_before"], "state_before")),
        state_after=CardState(_int_value(row["state_after"], "state_after")),
        sequence=_int_value(row["sequence"], "sequence"),
        log_id=_hex_id(row["log_id"]),
        step_before=_optional_int(row["step_before"], "step_before"),
        step_after=_optional_int(row["step_after"], "step_after"),
        stability_before=_optional_float(row["stability_before"], "stability_before"),
        stability_after=_optional_float(row["stability_after"], "stability_after"),
        difficulty_before=_optional_float(row["difficulty_before"], "difficulty_before"),
        difficulty_after=_optional_float(row["difficulty_after"], "difficulty_after"),
        elapsed_study_days=_int_value(row["elapsed_study_days"], "elapsed_study_days"),
        elapsed_engine_days=_int_value(row["elapsed_engine_days"], "elapsed_engine_days"),
        scheduled_interval_days=_optional_int(
            row["scheduled_interval_days"], "scheduled_interval_days"
        ),
        scheduled_interval_seconds=_optional_int(
            row["scheduled_interval_seconds"], "scheduled_interval_seconds"
        ),
        duration_ms=_optional_int(row["duration_ms"], "duration_ms"),
        preset_version=_optional_int(row["preset_version"], "preset_version"),
        parameters_hash=_optional_str(row["parameters_hash"], "parameters_hash"),
        effective_desired_retention=_optional_float(
            row["effective_desired_retention"], "effective_desired_retention"
        ),
        timezone=_optional_str(row["timezone"], "timezone"),
        day_start_hour=_optional_int(row["day_start_hour"], "day_start_hour"),
        source_kind=_SOURCE_KIND,
    )


def _normalize_user_id(value: str) -> str:
    normalized = value.strip().lower().replace("-", "")
    if len(normalized) != 32 or any(
        character not in "0123456789abcdef" for character in normalized
    ):
        raise ValueError("user_id must be a 32-character UUID hex string")
    return normalized


def read_observations(
    database: str | Path,
    *,
    user_id: str | None = None,
) -> tuple[ReviewObservation, ...]:
    """Read one user's reset-safe review history from the app database.

    The SQLite file is opened read-only (``mode=ro``); WAL contents are included
    so an actively used database is read consistently. When ``user_id`` is
    given, only that user's rows are returned; otherwise every row is read (the
    local profile has a single user). Rows are returned in the canonical F-10
    ``(review_time, sequence, log_id)`` order.
    """

    path = Path(database)
    if not path.is_file():
        raise FileNotFoundError(f"database not found: {path}")

    query = f"select {', '.join(_COLUMNS)} from review_logs"
    params: tuple[object, ...] = ()
    if user_id is not None:
        query += " where user_id = ?"
        params = (_normalize_user_id(user_id),)
    query += " order by review_time, sequence, log_id"

    connection = sqlite3.connect(
        f"file:{path.as_posix()}?mode=ro",
        uri=True,
    )
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(query, params).fetchall()
    finally:
        connection.close()

    return sort_observations(_observation_from_row(row) for row in rows)


__all__ = ["read_observations"]
