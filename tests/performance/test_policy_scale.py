"""Scale smoke: candidate indexing for a 25k-card library."""

from __future__ import annotations

import time
from datetime import timedelta
from uuid import UUID

import pytest

from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar
from fsrs_exam_optimizer.simulation.index import CandidateIndex
from tests.support import DAY_START_HOUR, PLAN_START, TIME_ZONE, make_review_card

CARD_COUNT = 25_000


@pytest.mark.slow
def test_25k_candidate_index_is_bounded() -> None:
    cards = {}
    for index in range(CARD_COUNT):
        card = make_review_card(
            str(UUID(int=index + 1)),
            due_at=PLAN_START - timedelta(days=index % 5),
        )
        cards[card.card_id] = card
    calendar = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
    day = calendar.study_day(PLAN_START)
    candidate_index = CandidateIndex(cards, calendar)

    started = time.perf_counter()
    candidate_index.begin_day(day, PLAN_START, set())
    elapsed = time.perf_counter() - started

    assert len(candidate_index.available) == CARD_COUNT
    assert len(candidate_index.view(PLAN_START, day).due_candidates) == CARD_COUNT
    assert elapsed < 10.0
