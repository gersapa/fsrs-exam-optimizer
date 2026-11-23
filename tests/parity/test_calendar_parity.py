"""Calendar parity and DST hardening against ``fsrs_core`` 0.4.x."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from fsrs_core.kernel.study_calendar import StudyCalendar
from fsrs_core.kernel.study_day import StudyDay

from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar
from fsrs_exam_optimizer.contracts import InvalidScenario

ZONES = (
    "Europe/Berlin",
    "America/New_York",
    "Asia/Kathmandu",
    "Australia/Lord_Howe",
    "Pacific/Chatham",
    "America/Santiago",
)
HOURS = (0, 2, 4, 23)
DAYS = (
    date(2026, 1, 15),
    date(2026, 3, 8),
    date(2026, 3, 29),
    date(2026, 4, 5),
    date(2026, 9, 27),
    date(2026, 10, 4),
    date(2026, 10, 25),
    date(2026, 11, 1),
    date(2026, 12, 31),
)


def _instants() -> list[datetime]:
    instants: list[datetime] = []
    for day in DAYS:
        base = datetime(day.year, day.month, day.day, tzinfo=UTC)
        for hours in range(-6, 31, 3):
            instants.append(base + timedelta(hours=hours))
    return instants


@pytest.mark.parametrize("zone", ZONES)
@pytest.mark.parametrize("hour", HOURS)
def test_study_day_and_day_start_match_the_engine(zone: str, hour: int) -> None:
    raw = StudyCalendar.from_timezone(zone, hour)
    wrapped = FsrsCalendar(zone, hour)
    for instant in _instants():
        study_day = raw.study_day(instant)
        assert wrapped.study_day(instant) == study_day.value
        assert wrapped.day_start(study_day.value) == raw.day_start(study_day)


@pytest.mark.parametrize("zone", ZONES)
@pytest.mark.parametrize("hour", HOURS)
def test_elapsed_study_days_match_the_engine(zone: str, hour: int) -> None:
    raw = StudyCalendar.from_timezone(zone, hour)
    wrapped = FsrsCalendar(zone, hour)
    base = datetime(2026, 3, 1, tzinfo=UTC)
    for start_offset, end_offset in ((0, 0), (0, 1), (0, 25), (-1, 0), (5, 0), (0, 240)):
        start = base + timedelta(hours=start_offset)
        end = base + timedelta(hours=end_offset)
        assert wrapped.elapsed_study_days(start, end) == raw.elapsed_study_days(start, end)


@pytest.mark.parametrize("zone", ZONES)
@pytest.mark.parametrize("hour", HOURS)
def test_day_bounds_partition_every_study_day(zone: str, hour: int) -> None:
    raw = StudyCalendar.from_timezone(zone, hour)
    wrapped = FsrsCalendar(zone, hour)
    for day in DAYS:
        study_day = StudyDay(day)
        start = wrapped.day_start(day)
        end = raw.day_end(study_day)
        assert start == raw.day_start(study_day)
        assert start < end
        assert wrapped.study_day(start) == day
        assert wrapped.study_day(end - timedelta(microseconds=1)) == day
        assert wrapped.study_day(end) == day + timedelta(days=1)


def test_berlin_dst_days_are_23_and_25_hours() -> None:
    raw = StudyCalendar.from_timezone("Europe/Berlin", 4)
    spring = StudyDay(date(2026, 3, 28))
    autumn = StudyDay(date(2026, 10, 24))
    assert raw.day_end(spring) - raw.day_start(spring) == timedelta(hours=23)
    assert raw.day_end(autumn) - raw.day_start(autumn) == timedelta(hours=25)
    wrapped = FsrsCalendar("Europe/Berlin", 4)
    assert wrapped.study_day(raw.day_start(spring)) == date(2026, 3, 28)


def test_lord_howe_half_hour_dst_days() -> None:
    raw = StudyCalendar.from_timezone("Australia/Lord_Howe", 4)
    spring = StudyDay(date(2026, 10, 3))
    autumn = StudyDay(date(2026, 4, 4))
    assert raw.day_end(spring) - raw.day_start(spring) == timedelta(hours=23, minutes=30)
    assert raw.day_end(autumn) - raw.day_start(autumn) == timedelta(hours=24, minutes=30)


def test_dst_gap_boundary_is_the_first_real_instant() -> None:
    raw = StudyCalendar.from_timezone("Pacific/Chatham", 3)
    wrapped = FsrsCalendar("Pacific/Chatham", 3)
    day = date(2026, 9, 27)
    start = wrapped.day_start(day)
    assert start == datetime(2026, 9, 26, 14, 0, tzinfo=UTC)
    assert start == raw.day_start(StudyDay(day))
    assert wrapped.study_day(start) == day


def test_half_hour_offset_boundary() -> None:
    wrapped = FsrsCalendar("Asia/Kathmandu", 4)
    assert wrapped.study_day(datetime(2026, 10, 29, 22, 14, tzinfo=UTC)) == date(2026, 10, 29)
    assert wrapped.study_day(datetime(2026, 10, 29, 22, 15, tzinfo=UTC)) == date(2026, 10, 30)


def test_naive_datetime_is_rejected_as_a_typed_scenario_error() -> None:
    wrapped = FsrsCalendar("Europe/Berlin", 4)
    with pytest.raises(InvalidScenario):
        wrapped.study_day(datetime(2026, 10, 30, 9, 0))


def test_invalid_timezone_and_hour_are_rejected() -> None:
    with pytest.raises(InvalidScenario):
        FsrsCalendar("Not/AZone", 4)
    with pytest.raises(InvalidScenario):
        FsrsCalendar("Europe/Berlin", 24)
