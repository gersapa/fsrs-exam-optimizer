"""FULLY_OPTIMIZED greedy policy behavior."""

from __future__ import annotations

from datetime import datetime, timedelta

from fsrs_exam_optimizer import (
    CardMemoryState,
    PresetConfig,
    Rating,
    Transition,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.policies import FullOptimizedPolicy
from fsrs_exam_optimizer.ports import PolicyCandidate, PolicyContext, PolicyView
from tests.support import (
    DAY_START_HOUR,
    PLAN_START,
    SUBJECT_ID,
    TIME_ZONE,
    make_review_card,
    make_scenario,
    make_snapshot,
)

DAY = PLAN_START.date()
MODEL = FsrsMemoryModel(FsrsCalendar(TIME_ZONE, DAY_START_HOUR), SUBJECT_ID)


def _candidate(card: CardMemoryState) -> PolicyCandidate:
    return PolicyCandidate(
        card_id=card.card_id,
        state=card.state,
        due_at=card.due_at,
        last_review_at=card.last_review_at,
        step=card.step,
        weight=card.weight,
        user_priority=card.user_priority,
        card=card,
    )


def _context(
    due: tuple[PolicyCandidate, ...],
    all_candidates: tuple[PolicyCandidate, ...],
) -> PolicyContext:
    return PolicyContext(
        now=PLAN_START,
        study_day=DAY,
        eligible_card_ids={candidate.card_id for candidate in all_candidates},
        remaining_today=10,
        remaining_total=100,
        view=PolicyView(PLAN_START, DAY, due, all_candidates),
    )


def test_full_optimized_ignores_due_priority() -> None:
    due = make_review_card(
        "00000000-0000-4000-8000-000000000001",
        stability=10.0,
        due_at=PLAN_START - timedelta(days=1),
    )
    extra = make_review_card(
        "00000000-0000-4000-8000-000000000002",
        stability=1.0,
        last_review_at=PLAN_START - timedelta(days=60),
        due_at=PLAN_START + timedelta(days=5),
    )
    snapshot = make_snapshot((due, extra))
    policy = FullOptimizedPolicy(snapshot, make_scenario(), MODEL)
    context = _context((_candidate(due),), (_candidate(due), _candidate(extra)))
    assert policy.policy_id == "fully_optimized_v1"
    assert policy.choose(context) == extra.card_id


def test_full_optimized_skips_zero_weight_cards() -> None:
    zero = make_review_card(
        "00000000-0000-4000-8000-000000000004",
        stability=1.0,
        last_review_at=PLAN_START - timedelta(days=60),
        due_at=PLAN_START - timedelta(days=1),
        weight=0.0,
    )
    positive = make_review_card(
        "00000000-0000-4000-8000-000000000005",
        stability=10.0,
        due_at=PLAN_START + timedelta(days=5),
    )
    snapshot = make_snapshot((zero, positive))
    policy = FullOptimizedPolicy(snapshot, make_scenario(), MODEL)
    context = _context((_candidate(zero),), (_candidate(zero), _candidate(positive)))
    assert policy.choose(context) == positive.card_id


def test_full_optimized_stops_without_positive_gain() -> None:
    card = make_review_card(
        "00000000-0000-4000-8000-000000000003",
        stability=10.0,
        due_at=PLAN_START - timedelta(days=1),
    )
    snapshot = make_snapshot((card,))

    class FlatModel:
        engine_id = "flat"
        engine_version = "1"

        def retrievability_at(
            self,
            card: CardMemoryState,
            at: datetime,
            preset: PresetConfig,
        ) -> float:
            return 0.5

        def review(
            self,
            card: CardMemoryState,
            rating: Rating,
            at: datetime,
            preset: PresetConfig,
        ) -> Transition:
            return Transition(
                rating=rating,
                state_before=card.state,
                step_before=card.step,
                stability_before=card.stability,
                difficulty_before=card.difficulty,
                state_after=card.state,
                step_after=card.step,
                stability_after=card.stability or 1.0,
                difficulty_after=card.difficulty or 5.0,
                due_at=at + timedelta(days=1),
                interval_days=1,
                interval_seconds=86400,
                elapsed_study_days=0,
                elapsed_engine_days=0,
            )

    policy = FullOptimizedPolicy(snapshot, make_scenario(), FlatModel())  # type: ignore[arg-type]
    context = _context((_candidate(card),), (_candidate(card),))
    assert policy.choose(context) is None
