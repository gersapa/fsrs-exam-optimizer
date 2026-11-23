"""Scale smoke for the online gain shortlist."""

from __future__ import annotations

import time
from datetime import timedelta
from uuid import UUID

import pytest

from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.policies import FsrsPlusOptimizedPolicy
from fsrs_exam_optimizer.ports import PolicyContext
from fsrs_exam_optimizer.simulation.index import CandidateIndex
from tests.support import (
    DAY_START_HOUR,
    PLAN_START,
    SUBJECT_ID,
    TIME_ZONE,
    make_review_card,
    make_scenario,
    make_snapshot,
)

CARD_COUNT = 2_000


@pytest.mark.slow
def test_online_gain_shortlist_is_bounded() -> None:
    cards = tuple(
        make_review_card(
            str(UUID(int=index + 1)),
            stability=2.0,
            difficulty=5.0,
            last_review_at=PLAN_START - timedelta(days=20),
            due_at=PLAN_START + timedelta(days=30),
        )
        for index in range(CARD_COUNT)
    )
    snapshot = make_snapshot(cards, preset=None)
    scenario = make_scenario()
    calendar = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
    model = FsrsMemoryModel(calendar, SUBJECT_ID)
    states = {card.card_id: card for card in cards}
    day = calendar.study_day(PLAN_START)
    index = CandidateIndex(states, calendar)
    index.begin_day(day, PLAN_START, set())
    context = PolicyContext(
        now=PLAN_START,
        study_day=day,
        eligible_card_ids=index.available,
        remaining_today=10,
        remaining_total=100,
        view=index.view(PLAN_START, day),
    )
    policy = FsrsPlusOptimizedPolicy(snapshot, scenario, model)

    started = time.perf_counter()
    chosen = policy.choose(context)
    elapsed = time.perf_counter() - started

    assert chosen is not None
    assert elapsed < 10.0
