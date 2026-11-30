"""Numeric parity with the reference revision planner fixture.

The expected values are the ones the prototype asserts for its 24-card fixture;
reproducing them proves the ported scheduler and planner evaluate cards the same
way.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from fsrs_exam_optimizer.adapters.fsrs import default_fsrs6_preset
from fsrs_exam_optimizer.contracts.models import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    NewCardPolicy,
    Rating,
)
from fsrs_exam_optimizer.contracts.revision import (
    DEFAULT_REVISION_STRATEGIES,
    RevisionPolicy,
    RevisionRequest,
    SyntheticRevisionCollection,
)
from fsrs_exam_optimizer.revision.planner import RevisionPlanner
from tests.support import (
    FixedGradeModel,
    make_revision_options,
    make_revision_tier,
)

START = datetime(2026, 10, 1, 4, tzinfo=UTC)


def fixture() -> tuple[MemorySnapshot, ExamScenario, SyntheticRevisionCollection]:
    preset = default_fsrs6_preset(str(UUID(int=90)), desired_retention=0.9)
    cards = tuple(
        CardMemoryState(
            str(UUID(int=i)),
            preset.preset_id,
            CardState.REVIEW,
            START - timedelta(days=100),
            stability=8,
            difficulty=5,
            last_review_at=START - timedelta(days=6),
            due_at=START,
            user_priority=(i - 1) // 8 + 1,
            reps=3,
        )
        for i in range(1, 25)
    )
    snapshot = MemorySnapshot(
        "test", str(UUID(int=91)), START, cards, {preset.preset_id: preset}
    )
    scenario = ExamScenario(
        "test",
        START + timedelta(days=7),
        START,
        "UTC",
        blackout_dates=((START + timedelta(days=6)).date(),),
        daily_attempt_cap=8,
        daily_time_cap_seconds=1800,
        new_card_policy=NewCardPolicy("none", 0),
    )
    collection = SyntheticRevisionCollection(
        tiers=(
            make_revision_tier(7, unseen=1, recall_target=0.85),
            make_revision_tier(8, recall_target=0.85),
            make_revision_tier(8),
        ),
        preset=preset,
        subject_id=str(UUID(int=91)),
        deck_ids=(str(UUID(int=200)), str(UUID(int=201))),
        deck_weights=(5.0, 5.0),
    )
    return snapshot, scenario, collection


def as_new(card: CardMemoryState) -> CardMemoryState:
    return replace(
        card,
        state=CardState.NEW,
        step=0,
        stability=None,
        difficulty=None,
        last_review_at=None,
        reps=0,
    )


def planner_for(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    collection: SyntheticRevisionCollection,
) -> RevisionPlanner:
    request = RevisionRequest(
        scenario=scenario,
        collection=collection,
        options=make_revision_options(mode="protect_a", seed=193),
        strategies=DEFAULT_REVISION_STRATEGIES,
        recall_at=None,
        card_sample_per_tier=0,
    )
    return RevisionPlanner(snapshot, request, grades=FixedGradeModel(Rating.GOOD))


def test_untouched_new_card_does_not_raise_existing_target() -> None:
    snapshot, scenario, collection = fixture()
    new = as_new(snapshot.cards[0])
    snapshot = replace(snapshot, cards=(new, *snapshot.cards[1:]))
    scenario = replace(scenario, total_attempt_cap=0)

    result = planner_for(snapshot, scenario, collection)._evaluate(
        RevisionPolicy(1, 1.0), 1, 0
    )

    tier_a = result.forecasts[0].tiers[0]
    assert result.passed_validation
    assert tier_a.existing.cards == 7
    assert tier_a.existing.target_cards == pytest.approx(5.95)
    assert tier_a.existing.expected_recalls == pytest.approx(6.0435, abs=1e-4)
    assert tier_a.new.status == "no_new_cards_started"
    assert tier_a.untouched_cards == 1


def test_new_learning_is_counted_once_and_cannot_mask_existing_shortfall() -> None:
    snapshot, scenario, collection = fixture()
    new = as_new(snapshot.cards[0])
    snapshot = replace(snapshot, cards=(new, *snapshot.cards[1:]))
    scenario = replace(scenario, new_card_policy=NewCardPolicy("capped", 1))
    collection = replace(
        collection,
        tiers=(
            make_revision_tier(
                7,
                unseen=1,
                recall_target=0.95,
                importance_weight=100,
            ),
            make_revision_tier(8, recall_target=0.85, importance_weight=5),
            make_revision_tier(8, importance_weight=2),
        ),
    )
    request = RevisionRequest(
        scenario=scenario,
        collection=collection,
        options=make_revision_options(
            mode="protect_a",
            seed=193,
            additional_new_tiers=(1,),
        ),
        strategies=DEFAULT_REVISION_STRATEGIES,
        recall_at=None,
        card_sample_per_tier=0,
    )
    planner = RevisionPlanner(
        snapshot, request, grades=FixedGradeModel(Rating.GOOD)
    )

    protected = planner.session(planner.days[0], RevisionPolicy(1, 1.0)).next()
    assert protected is not None
    assert protected.card_id in planner.scheduler.existing_ids

    session = planner.session(planner.days[0], RevisionPolicy(7, 1.0))
    first = session.next()
    assert first is not None
    assert first.card_id == new.card_id
    opening_recall = session.existing_recall[1]
    child = session.rate(first, Rating.GOOD)
    assert child.state is CardState.LEARNING
    assert session.new_counts[1] == 1
    assert session.existing_recall[1] == opening_recall
