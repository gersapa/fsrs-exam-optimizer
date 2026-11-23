"""Calendar projection tests: allowed days, blackouts, instants."""

from __future__ import annotations

from datetime import date

import pytest

from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar
from fsrs_exam_optimizer.contracts import InvalidScenario
from fsrs_exam_optimizer.domain import daily_cap, effective_study_days, review_instant
from tests.support import (
    ALLOWED_DATES,
    DAY_START_HOUR,
    EXAM_AT,
    PLAN_START,
    TIME_ZONE,
    make_scenario,
)


@pytest.fixture
def calendar() -> FsrsCalendar:
    return FsrsCalendar(TIME_ZONE, DAY_START_HOUR)


def test_explicit_allowed_days_are_kept(calendar: FsrsCalendar) -> None:
    assert effective_study_days(make_scenario(), calendar) == ALLOWED_DATES


def test_derived_days_stop_before_the_exam(calendar: FsrsCalendar) -> None:
    scenario = make_scenario(allowed_study_dates=None, blackout_dates=())
    days = effective_study_days(scenario, calendar)
    assert len(days) == 12
    assert days[0] == date(2026, 11, 22)
    assert days[-1] == date(2026, 12, 3)
    assert all(calendar.day_start(day) < EXAM_AT for day in days)


def test_blackouts_are_removed(calendar: FsrsCalendar) -> None:
    scenario = make_scenario(allowed_study_dates=None)
    days = effective_study_days(scenario, calendar)
    assert date(2026, 12, 2) not in days
    assert date(2026, 12, 3) not in days
    assert len(days) == 10


def test_past_and_exam_day_are_excluded(calendar: FsrsCalendar) -> None:
    scenario = make_scenario(
        allowed_study_dates=(date(2026, 11, 21), date(2026, 12, 4)),
        blackout_dates=(),
    )
    assert effective_study_days(scenario, calendar) == ()


def test_review_instant_is_never_in_the_past(calendar: FsrsCalendar) -> None:
    scenario = make_scenario()
    first = review_instant(scenario, calendar, ALLOWED_DATES[0])
    assert first >= PLAN_START
    assert first < EXAM_AT


def test_daily_cap_map_must_cover_every_day(calendar: FsrsCalendar) -> None:
    scenario = make_scenario(
        daily_attempt_cap=None,
        daily_attempt_caps={ALLOWED_DATES[0]: 10},
    )
    assert daily_cap(scenario, ALLOWED_DATES[0]) == 10
    with pytest.raises(InvalidScenario):
        daily_cap(scenario, ALLOWED_DATES[1])
