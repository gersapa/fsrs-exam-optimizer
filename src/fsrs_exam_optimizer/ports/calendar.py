"""Studied-day calendar port.

The core asks the calendar, never the wall clock, for day labels and elapsed
counts. Implementations delegate to ``fsrs_core``'s study calendar.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class CalendarPort(Protocol):
    """Study-day arithmetic with an explicit timezone and day-start hour."""

    def study_day(self, at: datetime) -> date:
        """The local study-day label containing ``at``."""

    def day_start(self, day: date) -> datetime:
        """The UTC instant at which study day ``day`` starts."""

    def elapsed_study_days(self, start: datetime, end: datetime) -> int:
        """Whole study-day steps between two instants, never negative."""
