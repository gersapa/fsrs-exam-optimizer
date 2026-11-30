"""Calendar projection: allowed study days and their review instants."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from ..contracts.errors import InvalidScenario
from ..contracts.models import ExamScenario
from ..ports.calendar import CalendarPort


def effective_study_days(
    scenario: ExamScenario,
    calendar: CalendarPort,
) -> tuple[date, ...]:
    """Canonical allowed study days, blackouts removed and exam-day excluded.

    When ``allowed_study_dates`` is omitted, every study day from the plan-start
    day up to the day before the exam study day is allowed. A day is only
    usable when it is before the exam's study day, its start instant is
    strictly before ``exam_at``, and it is not in the past.
    """
    start_day = calendar.study_day(scenario.plan_start_at)
    exam_day = calendar.study_day(scenario.exam_at)
    if scenario.allowed_study_dates is not None:
        candidates = list(scenario.allowed_study_dates)
    else:
        span = max(0, (exam_day - start_day).days)
        candidates = [start_day + timedelta(days=offset) for offset in range(span)]

    blackouts = set(scenario.blackout_dates)
    usable: list[date] = []
    for day in sorted(set(candidates)):
        if day in blackouts or day < start_day or day >= exam_day:
            continue
        if calendar.day_start(day) >= scenario.exam_at:
            continue
        usable.append(day)
    return tuple(usable)


def review_instant(
    scenario: ExamScenario,
    calendar: CalendarPort,
    day: date,
) -> datetime:
    """The instant at which a planned action on ``day`` is submitted.

    The study-day start is the deterministic choice; when planning starts later
    than that boundary, the plan instant is used so an action is never placed in
    the past.
    """
    at = calendar.day_start(day)
    if at < scenario.plan_start_at:
        at = scenario.plan_start_at
    if at >= scenario.exam_at:
        raise InvalidScenario(f"study day {day.isoformat()} starts at or after the exam")
    return at


def daily_cap(scenario: ExamScenario, day: date) -> int | None:
    """The per-day attempt cap, or ``None`` when the day is uncapped."""
    if scenario.daily_attempt_caps is not None:
        if day not in scenario.daily_attempt_caps:
            raise InvalidScenario(
                f"daily_attempt_caps has no entry for allowed study day {day.isoformat()}"
            )
        return scenario.daily_attempt_caps[day]
    return scenario.daily_attempt_cap


def total_attempt_capacity(
    scenario: ExamScenario,
    calendar: CalendarPort,
) -> int | None:
    """Total attempts allowed over the horizon, or ``None`` if unbounded.

    A total cap wins. Otherwise the daily caps are summed; a missing daily cap
    makes the total unbounded.
    """
    if scenario.total_attempt_cap is not None:
        return scenario.total_attempt_cap
    caps = [daily_cap(scenario, day) for day in effective_study_days(scenario, calendar)]
    if any(cap is None for cap in caps):
        return None
    return sum(cap for cap in caps if cap is not None)
