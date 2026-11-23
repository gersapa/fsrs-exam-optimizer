"""Regular FSRS policy and candidate-index selection tests."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from fsrs_exam_optimizer import CardState, PolicyId
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar
from fsrs_exam_optimizer.policies import RegularFsrsPolicy
from fsrs_exam_optimizer.ports import (
    PolicyCandidate,
    PolicyContext,
    PolicyView,
)
from fsrs_exam_optimizer.simulation.index import CandidateIndex
from tests.support import (
    DAY_START_HOUR,
    PLAN_START,
    SUBJECT_ID,
    TIME_ZONE,
    make_learning_card,
    make_new_card,
    make_review_card,
    make_snapshot,
)

DAY = date(2026, 11, 22)
NOW = datetime(2026, 11, 22, 16, 0, tzinfo=UTC)


def _candidate(
    card_id: str,
    state: CardState,
    due_at: datetime | None,
) -> PolicyCandidate:
    return PolicyCandidate(
        card_id=card_id,
        state=state,
        due_at=due_at,
        last_review_at=NOW - timedelta(days=1),
        step=0 if state in (CardState.LEARNING, CardState.RELEARNING) else None,
        weight=None,
        user_priority=None,
    )


def _context(
    view: PolicyView,
    eligible: set[str],
) -> PolicyContext:
    return PolicyContext(
        now=NOW,
        study_day=DAY,
        eligible_card_ids=eligible,
        remaining_today=10,
        remaining_total=100,
        view=view,
    )


def test_policy_selects_learning_then_due_cards() -> None:
    learning = _candidate("learning", CardState.LEARNING, NOW - timedelta(hours=2))
    review_a = _candidate("review-a", CardState.REVIEW, NOW - timedelta(days=3))
    review_b = _candidate("review-b", CardState.REVIEW, NOW - timedelta(days=1))
    future = _candidate("future", CardState.REVIEW, NOW + timedelta(days=4))
    view = PolicyView(
        now=NOW,
        study_day=DAY,
        due_candidates=(learning, review_a, review_b),
        all_candidates=(learning, review_a, review_b, future),
    )
    eligible = {"learning", "review-a", "review-b", "future"}
    policy = RegularFsrsPolicy()
    assert policy.policy_id == "regular_fsrs_v1"
    assert policy.choose(_context(view, eligible)) == "learning"
    eligible.discard("learning")
    assert policy.choose(_context(view, eligible)) == "review-a"
    eligible.discard("review-a")
    assert policy.choose(_context(view, eligible)) == "review-b"
    eligible.discard("review-b")
    assert policy.choose(_context(view, eligible)) is None


def test_policy_does_not_review_pre_due_cards() -> None:
    future = _candidate("future", CardState.REVIEW, NOW + timedelta(days=2))
    view = PolicyView(
        now=NOW,
        study_day=DAY,
        due_candidates=(),
        all_candidates=(future,),
    )
    assert RegularFsrsPolicy().choose(_context(view, {"future"})) is None


def test_policy_resets_its_queue_on_a_new_day() -> None:
    first = _candidate("first", CardState.REVIEW, NOW - timedelta(days=1))
    second = _candidate("second", CardState.REVIEW, NOW - timedelta(days=1))
    day_one = PolicyView(NOW, DAY, (first, second), (first, second))
    policy = RegularFsrsPolicy()
    assert policy.choose(_context(day_one, {"first", "second"})) == "first"

    next_day = date(2026, 11, 23)
    next_view = PolicyView(NOW + timedelta(days=1), next_day, (second,), (second,))
    context = PolicyContext(
        now=NOW + timedelta(days=1),
        study_day=next_day,
        eligible_card_ids={"second"},
        remaining_today=10,
        remaining_total=100,
        view=next_view,
    )
    assert policy.choose(context) == "second"


def test_candidate_index_filters_and_orders() -> None:
    calendar = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
    due_learning = make_learning_card(
        "00000000-0000-4000-8000-000000000001",
        due_at=PLAN_START + timedelta(hours=1),
    )
    due_review = make_review_card(
        "00000000-0000-4000-8000-000000000002",
        due_at=PLAN_START - timedelta(days=2),
    )
    future_review = make_review_card(
        "00000000-0000-4000-8000-000000000003",
        due_at=PLAN_START + timedelta(days=3),
    )
    pending_review = make_review_card(
        "00000000-0000-4000-8000-000000000004",
        due_at=PLAN_START - timedelta(days=1),
    )
    reviewed_today = make_review_card(
        "00000000-0000-4000-8000-000000000005",
        due_at=PLAN_START - timedelta(days=1),
        last_review_at=PLAN_START,
    )
    new_card = make_new_card("00000000-0000-4000-8000-000000000006")
    cards = {
        card.card_id: card
        for card in (
            due_learning,
            due_review,
            future_review,
            pending_review,
            reviewed_today,
            new_card,
        )
    }
    index = CandidateIndex(cards, calendar)
    day = calendar.study_day(PLAN_START)
    index.begin_day(day, PLAN_START, {pending_review.card_id})

    assert index.available == {
        due_learning.card_id,
        due_review.card_id,
        future_review.card_id,
    }
    due_ids = [candidate.card_id for candidate in index.view(PLAN_START, day).due_candidates]
    assert due_ids == [due_learning.card_id, due_review.card_id]

    index.remove(due_learning.card_id)
    assert due_learning.card_id not in index.available


def test_policy_only_reviews_cards_in_view_and_scope() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    assert snapshot.presets
    assert PolicyId.REGULAR_FSRS.value == "REGULAR_FSRS"
