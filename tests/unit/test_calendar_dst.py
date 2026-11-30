"""Calendar projection across DST: allowed days, instants, and blackouts."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar
from fsrs_exam_optimizer.contracts import ExamScenario
from fsrs_exam_optimizer.contracts.models import NewCardPolicy
from fsrs_exam_optimizer.domain import effective_study_days, review_instant

PLAN_START = datetime(2026, 10, 30, 12, 0, tzinfo=UTC)
EXAM_AT = datetime(2026, 11, 4, 12, 0, tzinfo=UTC)


def _scenario(**overrides: object) -> ExamScenario:
    values: dict[str, object] = {
        "scenario_id": "dst-scenario",
        "exam_at": EXAM_AT,
        "plan_start_at": PLAN_START,
        "time_zone": "America/New_York",
        "day_start_hour": 4,
        "allowed_study_dates": None,
        "blackout_dates": (),
    }
    values.update(overrides)
    values.setdefault("new_card_policy", NewCardPolicy("none", 0))
    return ExamScenario(**values)  # type: ignore[arg-type]


def test_derived_days_across_the_fall_back_week() -> None:
    calendar = FsrsCalendar("America/New_York", 4)
    days = effective_study_days(_scenario(), calendar)
    assert days == (
        date(2026, 10, 30),
        date(2026, 10, 31),
        date(2026, 11, 1),
        date(2026, 11, 2),
        date(2026, 11, 3),
    )
    assert date(2026, 11, 4) not in days


def test_review_instants_are_strictly_increasing_across_dst() -> None:
    calendar = FsrsCalendar("America/New_York", 4)
    scenario = _scenario()
    instants = [review_instant(scenario, calendar, day) for day in effective_study_days(scenario, calendar)]
    assert instants == sorted(instants)
    assert len(set(instants)) == len(instants)
    for day, instant in zip(effective_study_days(scenario, calendar), instants, strict=True):
        assert calendar.study_day(instant) == day
        assert instant < EXAM_AT


def test_the_25_hour_day_is_one_study_day() -> None:
    calendar = FsrsCalendar("America/New_York", 4)
    start = datetime(2026, 10, 31, 8, 0, tzinfo=UTC)  # 04:00 EDT, Oct 31
    end = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)  # 04:00 EST, Nov 1
    assert end - start == timedelta(hours=25)
    assert calendar.study_day(start) == date(2026, 10, 31)
    assert calendar.study_day(end - timedelta(seconds=1)) == date(2026, 10, 31)
    assert calendar.elapsed_study_days(start, end - timedelta(seconds=1)) == 0
    assert calendar.elapsed_study_days(start, end) == 1


def test_blackout_on_the_dst_day_is_removed() -> None:
    calendar = FsrsCalendar("America/New_York", 4)
    scenario = _scenario(blackout_dates=(date(2026, 11, 1),))
    days = effective_study_days(scenario, calendar)
    assert date(2026, 11, 1) not in days
    assert len(days) == 4


def test_explicit_days_across_dst_are_canonical() -> None:
    calendar = FsrsCalendar("America/New_York", 4)
    scenario = _scenario(
        allowed_study_dates=(date(2026, 11, 1), date(2026, 10, 31), date(2026, 11, 1))
    )
    assert effective_study_days(scenario, calendar) == (
        date(2026, 10, 31),
        date(2026, 11, 1),
    )


def test_day_start_hour_zero_and_23_remain_valid() -> None:
    scenario_midnight = _scenario(day_start_hour=0)
    scenario_late = _scenario(day_start_hour=23)
    for scenario in (scenario_midnight, scenario_late):
        calendar = FsrsCalendar("America/New_York", scenario.day_start_hour)
        days = effective_study_days(scenario, calendar)
        assert days
        assert all(calendar.day_start(day) < EXAM_AT for day in days)
        assert all(review_instant(scenario, calendar, day) < EXAM_AT for day in days)


def test_plan_start_after_the_day_boundary_uses_the_plan_instant() -> None:
    calendar = FsrsCalendar("America/New_York", 4)
    scenario = _scenario()
    first = review_instant(scenario, calendar, date(2026, 10, 30))
    assert first == PLAN_START
    assert first + timedelta(0) == PLAN_START
