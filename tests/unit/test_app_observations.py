"""Synthetic SQLite fixture tests for the app review-log reader (SLICE-07B)."""

from __future__ import annotations

import sqlite3
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from fsrs_exam_optimizer import CardState, Rating

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from app_observations_lib import read_observations  # noqa: E402

_USER_A = "a" * 32
_USER_B = "b" * 32
_CARD_A1 = "c" * 32
_CARD_A2 = "d" * 32
_CARD_B1 = "e" * 32
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

_SCHEMA = """
create table review_logs (
    log_id BLOB not null primary key,
    user_id CHAR(32) not null,
    card_id CHAR(32) not null,
    preset_id CHAR(32) not null,
    preset_version INTEGER not null,
    sequence INTEGER not null,
    parameters_hash VARCHAR(64) not null,
    rating INTEGER not null,
    review_time BIGINT not null,
    study_day INTEGER not null,
    timezone VARCHAR(64) not null,
    day_start_hour INTEGER not null,
    utc_offset_minutes INTEGER not null,
    elapsed_study_days INTEGER not null,
    elapsed_engine_days INTEGER not null,
    effective_desired_retention FLOAT not null,
    retention_source SMALLINT not null,
    state_before INTEGER not null,
    step_before INTEGER,
    stability_before FLOAT,
    difficulty_before FLOAT,
    state_after INTEGER not null,
    step_after INTEGER,
    stability_after FLOAT not null,
    difficulty_after FLOAT not null,
    scheduled_interval_days INTEGER not null,
    scheduled_interval_seconds INTEGER not null,
    duration_ms INTEGER,
    created_at BIGINT not null
)
"""


def _micros(value: datetime) -> int:
    delta = value - _EPOCH
    return delta.days * 86_400_000_000 + delta.seconds * 1_000_000 + delta.microseconds


def _epoch_days(value: date) -> int:
    return (value - date(1970, 1, 1)).days


def _row(
    *,
    log_id: bytes,
    user_id: str,
    card_id: str,
    sequence: int,
    rating: int,
    review_time: datetime,
    study_day: date,
    state_before: int,
    step_before: int | None,
    stability_before: float | None,
    difficulty_before: float | None,
    state_after: int,
    step_after: int | None,
    stability_after: float,
    difficulty_after: float,
    scheduled_interval_days: int,
    scheduled_interval_seconds: int,
    duration_ms: int | None,
    elapsed_study_days: int = 0,
    elapsed_engine_days: int = 0,
) -> tuple[object, ...]:
    return (
        log_id,
        user_id,
        card_id,
        "f" * 32,
        0,
        sequence,
        "0" * 64,
        rating,
        _micros(review_time),
        _epoch_days(study_day),
        "UTC",
        4,
        0,
        elapsed_study_days,
        elapsed_engine_days,
        0.9,
        2,
        state_before,
        step_before,
        stability_before,
        difficulty_before,
        state_after,
        step_after,
        stability_after,
        difficulty_after,
        scheduled_interval_days,
        scheduled_interval_seconds,
        duration_ms,
        _micros(review_time),
    )


def _database(path: Path) -> Path:
    con = sqlite3.connect(path)
    try:
        con.execute(_SCHEMA)
        day = date(2026, 11, 1)
        con.executemany(
            "insert into review_logs values ("
            + ", ".join(["?"] * 29)
            + ")",
            [
                _row(
                    log_id=bytes.fromhex("00" * 15 + "01"),
                    user_id=_USER_A,
                    card_id=_CARD_A1,
                    sequence=0,
                    rating=3,
                    review_time=datetime(2026, 11, 1, 8, 0, 0, 123456, tzinfo=UTC),
                    study_day=day,
                    state_before=0,
                    step_before=0,
                    stability_before=None,
                    difficulty_before=None,
                    state_after=1,
                    step_after=1,
                    stability_after=1.0,
                    difficulty_after=5.0,
                    scheduled_interval_days=0,
                    scheduled_interval_seconds=0,
                    duration_ms=None,
                ),
                _row(
                    log_id=bytes.fromhex("00" * 15 + "02"),
                    user_id=_USER_A,
                    card_id=_CARD_A1,
                    sequence=1,
                    rating=4,
                    review_time=datetime(2026, 11, 1, 8, 10, tzinfo=UTC),
                    study_day=day,
                    state_before=1,
                    step_before=1,
                    stability_before=1.0,
                    difficulty_before=5.0,
                    state_after=2,
                    step_after=None,
                    stability_after=3.0,
                    difficulty_after=5.0,
                    scheduled_interval_days=3,
                    scheduled_interval_seconds=259_200,
                    duration_ms=1_200,
                ),
                _row(
                    log_id=bytes.fromhex("00" * 15 + "03"),
                    user_id=_USER_A,
                    card_id=_CARD_A2,
                    sequence=0,
                    rating=1,
                    review_time=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
                    study_day=date(2026, 11, 2),
                    state_before=2,
                    step_before=None,
                    stability_before=3.0,
                    difficulty_before=5.0,
                    state_after=3,
                    step_after=0,
                    stability_after=2.0,
                    difficulty_after=6.0,
                    scheduled_interval_days=1,
                    scheduled_interval_seconds=86_400,
                    duration_ms=0,
                    elapsed_study_days=1,
                    elapsed_engine_days=1,
                ),
                _row(
                    log_id=bytes.fromhex("00" * 15 + "04"),
                    user_id=_USER_B,
                    card_id=_CARD_B1,
                    sequence=0,
                    rating=2,
                    review_time=datetime(2026, 11, 1, 8, 5, tzinfo=UTC),
                    study_day=day,
                    state_before=2,
                    step_before=None,
                    stability_before=2.0,
                    difficulty_before=4.0,
                    state_after=2,
                    step_after=None,
                    stability_after=4.0,
                    difficulty_after=4.0,
                    scheduled_interval_days=5,
                    scheduled_interval_seconds=432_000,
                    duration_ms=900,
                ),
            ],
        )
        con.commit()
    finally:
        con.close()
    return path


def test_read_observations_maps_app_revlog_columns(tmp_path: Path) -> None:
    database = _database(tmp_path / "library.sqlite")
    observations = read_observations(database)

    assert len(observations) == 4
    first = observations[0]
    assert first.card_id == _CARD_A1
    assert first.log_id == "00" * 15 + "01"
    assert first.review_time == datetime(
        2026, 11, 1, 8, 0, 0, 123456, tzinfo=UTC
    )
    assert first.review_time.tzinfo is UTC
    assert first.study_day == date(2026, 11, 1)
    assert first.rating is Rating.GOOD
    assert first.state_before is CardState.NEW
    assert first.state_after is CardState.LEARNING
    assert first.step_before == 0 and first.step_after == 1
    assert first.stability_before is None
    assert first.difficulty_after == 5.0
    assert first.duration_ms is None
    assert first.timezone == "UTC"
    assert first.day_start_hour == 4
    assert first.sequence == 0
    assert first.preset_version == 0
    assert first.parameters_hash == "0" * 64
    assert first.effective_desired_retention == 0.9
    assert all(item.source_kind == "app_review_log" for item in observations)


def test_read_observations_are_sorted_and_keep_numeric_fields(
    tmp_path: Path,
) -> None:
    database = _database(tmp_path / "library.sqlite")
    observations = read_observations(database)

    times = [item.review_time for item in observations]
    assert times == sorted(times)
    second = observations[1]  # user B row at 08:05 sorts before the 08:10 row
    assert second.card_id == _CARD_B1
    assert second.rating is Rating.HARD
    third = observations[2]
    assert third.scheduled_interval_days == 3
    assert third.scheduled_interval_seconds == 259_200
    assert third.duration_ms == 1_200
    assert third.stability_before == 1.0


def test_user_id_filter_is_optional_and_normalizes_dashes(
    tmp_path: Path,
) -> None:
    database = _database(tmp_path / "library.sqlite")
    only_a = read_observations(database, user_id=_USER_A)
    assert len(only_a) == 3
    assert {item.card_id for item in only_a} == {_CARD_A1, _CARD_A2}

    dashed = f"{_USER_B[0:8]}-{_USER_B[8:12]}-{_USER_B[12:16]}-{_USER_B[16:20]}-{_USER_B[20:]}"
    only_b = read_observations(database, user_id=dashed)
    assert len(only_b) == 1
    assert only_b[0].card_id == _CARD_B1


def test_invalid_user_id_is_rejected(tmp_path: Path) -> None:
    database = _database(tmp_path / "library.sqlite")
    with pytest.raises(ValueError):
        read_observations(database, user_id="not-a-uuid")


def test_missing_database_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_observations(tmp_path / "missing.sqlite")
