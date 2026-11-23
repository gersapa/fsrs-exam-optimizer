"""FSRS_PLUS_OPTIMIZED composition and online gain selection."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from fsrs_exam_optimizer import (
    CardMemoryState,
    CardState,
    PresetConfig,
    Rating,
    Transition,
    UnsupportedCapability,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.domain import card_after, terminal_recall
from fsrs_exam_optimizer.policies import (
    FsrsPlusConfig,
    FsrsPlusOptimizedPolicy,
    GreedyGainConfig,
    GreedyGainPolicy,
    RegularFsrsPolicy,
)
from fsrs_exam_optimizer.ports import PolicyCandidate, PolicyContext, PolicyView
from tests.support import (
    DAY_START_HOUR,
    PLAN_START,
    SUBJECT_ID,
    TIME_ZONE,
    make_preset,
    make_review_card,
    make_scenario,
    make_snapshot,
)

DAY = PLAN_START.date()
MODEL = FsrsMemoryModel(FsrsCalendar(TIME_ZONE, DAY_START_HOUR), SUBJECT_ID)
PRESET = make_preset()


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
    eligible: set[str],
) -> PolicyContext:
    return PolicyContext(
        now=PLAN_START,
        study_day=DAY,
        eligible_card_ids=eligible,
        remaining_today=10,
        remaining_total=100,
        view=PolicyView(PLAN_START, DAY, due, all_candidates),
    )


def _due_card() -> CardMemoryState:
    return make_review_card(
        "00000000-0000-4000-8000-000000000001",
        due_at=PLAN_START - timedelta(days=1),
    )


def _extra_card() -> CardMemoryState:
    return make_review_card(
        "00000000-0000-4000-8000-000000000002",
        stability=2.0,
        difficulty=5.0,
        last_review_at=PLAN_START - timedelta(days=20),
        due_at=PLAN_START + timedelta(days=5),
    )


def _policies(
    cards: tuple[CardMemoryState, ...],
) -> tuple[FsrsPlusOptimizedPolicy, FsrsPlusOptimizedPolicy]:
    snapshot = make_snapshot(cards)
    scenario = make_scenario()
    enabled = FsrsPlusOptimizedPolicy(snapshot, scenario, MODEL)
    disabled = FsrsPlusOptimizedPolicy(
        snapshot, scenario, MODEL, FsrsPlusConfig(extras_enabled=False)
    )
    return enabled, disabled


def test_regular_review_is_taken_before_any_extra() -> None:
    due = _due_card()
    extra = _extra_card()
    enabled, _ = _policies((due, extra))
    view = _context(
        (_candidate(due),),
        (_candidate(extra), _candidate(due)),
        {due.card_id, extra.card_id},
    )
    assert enabled.choose(view) == due.card_id


def test_extra_is_used_only_after_the_due_queue_is_empty() -> None:
    due = _due_card()
    extra = _extra_card()
    enabled, _ = _policies((due, extra))
    due_only = _context(
        (_candidate(due),), (_candidate(due), _candidate(extra)), {due.card_id, extra.card_id}
    )
    assert enabled.choose(due_only) == due.card_id

    extras_only = _context(
        (), (_candidate(extra),), {extra.card_id}
    )
    assert enabled.choose(extras_only) == extra.card_id


def test_disabled_extras_match_regular_fsrs() -> None:
    due = _due_card()
    extra = _extra_card()
    _, disabled = _policies((due, extra))
    regular = RegularFsrsPolicy()
    context = _context(
        (_candidate(due),),
        (_candidate(due), _candidate(extra)),
        {due.card_id, extra.card_id},
    )
    assert disabled.choose(context) == regular.choose(context)
    empty = _context((), (_candidate(extra),), {extra.card_id})
    assert disabled.choose(empty) is None


def test_positive_gain_is_required() -> None:
    extra = _extra_card()
    snapshot = make_snapshot((extra,))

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

    policy = GreedyGainPolicy(
        snapshot,
        make_scenario(),
        FlatModel(),  # type: ignore[arg-type]
        GreedyGainConfig(require_positive_gain=True),
    )
    view = _context((), (_candidate(extra),), {extra.card_id})
    assert policy.choose(view) is None


def test_reserving_capacity_is_refused() -> None:
    with pytest.raises(UnsupportedCapability):
        FsrsPlusConfig(reserve_attempts=1)
    with pytest.raises(UnsupportedCapability):
        FsrsPlusConfig(reserve_fraction=0.1)


def test_invalid_config_values_are_refused() -> None:
    with pytest.raises(UnsupportedCapability):
        FsrsPlusConfig(reserve_attempts=-1)
    with pytest.raises(UnsupportedCapability):
        FsrsPlusConfig(reserve_fraction=1.5)


def test_policy_id_and_card_state_are_stable() -> None:
    extra = _extra_card()
    enabled, _ = _policies((extra,))
    assert enabled.policy_id == "fsrs_plus_optimized_v1"
    assert GreedyGainPolicy.policy_id == "greedy_gain_v1"
    assert extra.state is CardState.REVIEW
    assert terminal_recall(extra, PLAN_START + timedelta(days=12), PRESET, MODEL) > 0
    assert card_after(extra, PLAN_START, MODEL.review(extra, Rating.GOOD, PLAN_START, PRESET))
