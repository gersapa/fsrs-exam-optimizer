"""The synthetic revision collection is deterministic and tier-faithful."""

from __future__ import annotations

from fsrs_exam_optimizer.contracts.models import CardState
from fsrs_exam_optimizer.contracts.revision import SyntheticRevisionCollection
from fsrs_exam_optimizer.revision.synthetic import (
    build_synthetic_snapshot,
    interval_ratio,
)
from tests.support import make_preset, make_revision_tier, make_scenario

TIERS = (
    make_revision_tier(12, unseen=4, stability_days=135, difficulty=5),
    make_revision_tier(30, unseen=10, stability_days=120, difficulty=5),
    make_revision_tier(40, unseen=14, stability_days=105, difficulty=5),
)


def make_collection() -> SyntheticRevisionCollection:
    return SyntheticRevisionCollection(
        tiers=TIERS,
        preset=make_preset(),
        subject_id="11111111-1111-4111-8111-111111111111",
        deck_ids=(
            "22222222-2222-4222-8222-222222222222",
            "33333333-3333-4333-8333-333333333333",
        ),
        deck_weights=(5.0, 5.0),
    )


def test_interval_ratio_is_one_at_the_scheduling_target() -> None:
    preset = make_preset()
    decay = preset.parameters[20]

    assert interval_ratio(preset.desired_retention, decay) == 1.0


def test_snapshot_contains_every_tier_card_in_order() -> None:
    collection = make_collection()
    snapshot = build_synthetic_snapshot(collection, make_scenario(), seed=193)

    assert len(snapshot.cards) == collection.size
    studied = snapshot.cards[: sum(tier.studied for tier in TIERS)]
    unseen = snapshot.cards[len(studied) :]

    assert all(card.state is CardState.REVIEW for card in studied)
    assert all(card.state is CardState.NEW and card.step == 0 for card in unseen)
    assert all(card.stability is not None and card.stability > 0 for card in studied)
    assert all(card.difficulty is not None and 1 <= card.difficulty <= 10 for card in studied)


def test_snapshot_assigns_tier_priorities_and_alternating_decks() -> None:
    collection = make_collection()
    snapshot = build_synthetic_snapshot(collection, make_scenario(), seed=193)

    priorities = {tier: 0 for tier in (1, 2, 3)}
    for card in snapshot.cards:
        assert card.user_priority in priorities
        priorities[card.user_priority] += 1
    assert priorities == {
        1: TIERS[0].studied + TIERS[0].unseen,
        2: TIERS[1].studied + TIERS[1].unseen,
        3: TIERS[2].studied + TIERS[2].unseen,
    }
    assert len({card.deck_id for card in snapshot.cards}) == 2


def test_same_seed_reproduces_the_snapshot_exactly() -> None:
    collection = make_collection()
    scenario = make_scenario()

    first = build_synthetic_snapshot(collection, scenario, seed=193)
    second = build_synthetic_snapshot(collection, scenario, seed=193)

    assert first.fingerprint() == second.fingerprint()


def test_a_different_seed_changes_the_studied_cards_only() -> None:
    collection = make_collection()
    scenario = make_scenario()

    first = build_synthetic_snapshot(collection, scenario, seed=193)
    second = build_synthetic_snapshot(collection, scenario, seed=194)

    studied = sum(tier.studied for tier in TIERS)
    assert first.fingerprint() != second.fingerprint()
    assert first.cards[studied:] == second.cards[studied:]


def test_studied_stability_stays_within_the_sampling_band() -> None:
    collection = make_collection()
    snapshot = build_synthetic_snapshot(collection, make_scenario(), seed=193)

    index = 0
    for tier in TIERS:
        for card in snapshot.cards[index : index + tier.studied]:
            assert card.stability is not None
            assert 0.55 * tier.stability_days <= card.stability <= 1.45 * tier.stability_days
        index += tier.studied
