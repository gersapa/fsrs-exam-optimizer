"""Shared fixtures: a real FSRS calendar and memory model over synthetic data."""

from __future__ import annotations

import pytest

from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel

from .support import DAY_START_HOUR, SUBJECT_ID, TIME_ZONE


@pytest.fixture
def calendar() -> FsrsCalendar:
    return FsrsCalendar(TIME_ZONE, DAY_START_HOUR)


@pytest.fixture
def memory_model(calendar: FsrsCalendar) -> FsrsMemoryModel:
    return FsrsMemoryModel(calendar, SUBJECT_ID)
