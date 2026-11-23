"""Order parity for the Regular FSRS view against fsrs_core's DueFirstPolicy."""

from __future__ import annotations

from datetime import timedelta

from fsrs_core.application.queue_policy import DueFirstPolicy
from fsrs_core.domain.dto import QueueBucket, QueueItem

from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar
from fsrs_exam_optimizer.simulation.index import CandidateIndex
from tests.parity.engine_support import engine_card
from tests.support import (
    DAY_START_HOUR,
    PLAN_START,
    TIME_ZONE,
    make_learning_card,
    make_review_card,
)


def test_due_order_matches_the_authoritative_due_first_policy() -> None:
    cards = (
        make_review_card(
            "00000000-0000-4000-8000-000000000001",
            due_at=PLAN_START - timedelta(days=1),
        ),
        make_review_card(
            "00000000-0000-4000-8000-000000000002",
            due_at=PLAN_START - timedelta(days=2),
        ),
        make_learning_card(
            "00000000-0000-4000-8000-000000000003",
            due_at=PLAN_START - timedelta(hours=3),
        ),
        make_review_card(
            "00000000-0000-4000-8000-000000000004",
            due_at=PLAN_START - timedelta(days=2),
        ),
    )
    calendar = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
    day = calendar.study_day(PLAN_START)
    index = CandidateIndex({card.card_id: card for card in cards}, calendar)
    index.begin_day(day, PLAN_START, set())
    actual = [
        candidate.card_id for candidate in index.view(PLAN_START, day).due_candidates
    ]

    items = tuple(
        QueueItem(
            card=engine_card(card),
            preset_id=engine_card(card).preset_id,
            bucket=(
                QueueBucket.LEARNING
                if card.state.name in ("LEARNING", "RELEARNING")
                else QueueBucket.REVIEW
            ),
            due=engine_card(card).due,
        )
        for card in cards
    )
    expected = [
        str(item.card.id)
        for item in DueFirstPolicy().order(items)
    ]
    assert actual == expected
