"""Revision simulator input contracts: validation and round-trips."""

from __future__ import annotations

import pytest

from fsrs_exam_optimizer.contracts.errors import InvalidScenario
from fsrs_exam_optimizer.contracts.revision import (
    DEFAULT_REVISION_STRATEGIES,
    RevisionOptions,
    RevisionRequest,
    RevisionSearchRequest,
    RevisionTierSpec,
    SyntheticRevisionCollection,
)
from tests.support import (
    make_preset,
    make_revision_options,
    make_revision_tier,
    make_scenario,
)

SUBJECT = "11111111-1111-4111-8111-111111111111"
DECK_A = "22222222-2222-4222-8222-222222222222"
DECK_B = "33333333-3333-4333-8333-333333333333"


def make_collection(**overrides: object) -> SyntheticRevisionCollection:
    values: dict[str, object] = {
        "tiers": (
            make_revision_tier(400, unseen=200, recall_target=0.95),
            make_revision_tier(1200, unseen=600, recall_target=0.85),
            make_revision_tier(1600, unseen=800, recall_target=None),
        ),
        "preset": make_preset(),
        "subject_id": SUBJECT,
        "deck_ids": (DECK_A, DECK_B),
        "deck_weights": (5.0, 5.0),
    }
    values.update(overrides)
    return SyntheticRevisionCollection(**values)  # type: ignore[arg-type]


def make_request(**overrides: object) -> RevisionRequest:
    values: dict[str, object] = {
        "scenario": make_scenario(),
        "collection": make_collection(),
        "options": make_revision_options(),
        "strategies": DEFAULT_REVISION_STRATEGIES,
        "recall_at": None,
        "card_sample_per_tier": 20,
    }
    values.update(overrides)
    return RevisionRequest(**values)  # type: ignore[arg-type]


def make_search(**overrides: object) -> RevisionSearchRequest:
    values: dict[str, object] = {
        "goal": "workload",
        "daily_caps": (100, 200),
        "days_before_exam": (2, 4),
        "new_caps": (0, 25),
        "pre_revision": "no_study",
    }
    values.update(overrides)
    return RevisionSearchRequest(**values)  # type: ignore[arg-type]


def test_request_round_trips_through_json_shape() -> None:
    request = make_request(
        options=make_revision_options(seed=7, timing_search="full_scan")
    )

    payload = request.to_dict()
    restored = RevisionRequest.from_dict(payload)

    assert restored.to_dict() == payload
    assert restored.options.timing_search == "full_scan"
    assert restored.strategies == DEFAULT_REVISION_STRATEGIES


def test_request_round_trips_with_reverse_search() -> None:
    request = make_request(reverse=make_search(goal="start"))

    payload = request.to_dict()
    assert RevisionRequest.from_dict(payload).to_dict() == payload


def test_request_from_dict_requires_every_option_field() -> None:
    payload = make_request().to_dict()
    options = dict(payload["options"])  # type: ignore[call-overload]
    del options["seed"]
    payload["options"] = options

    with pytest.raises(InvalidScenario):
        RevisionRequest.from_dict(payload)


def test_every_missing_option_is_named_in_one_error() -> None:
    payload = make_request().to_dict()
    options = dict(payload["options"])  # type: ignore[call-overload]
    for key in ("seed", "attempt_seconds", "fixed_protection_quota"):
        del options[key]
    payload["options"] = options

    with pytest.raises(InvalidScenario) as failure:
        RevisionRequest.from_dict(payload)

    assert str(failure.value) == (
        "missing required options fields: "
        "attempt_seconds, seed, fixed_protection_quota"
    )


def test_request_from_dict_requires_tier_values() -> None:
    payload = make_request().to_dict()
    collection = dict(payload["collection"])  # type: ignore[call-overload]
    tiers = [dict(tier) for tier in collection["tiers"]]  # type: ignore[index]
    del tiers[0]["stability_days"]
    collection["tiers"] = tiers
    payload["collection"] = collection

    with pytest.raises(InvalidScenario):
        RevisionRequest.from_dict(payload)


def test_collection_rejects_a_non_three_tier_list() -> None:
    with pytest.raises(InvalidScenario):
        SyntheticRevisionCollection(  # type: ignore[arg-type]
            tiers=(make_revision_tier(10), make_revision_tier(10)),
            preset=make_preset(),
            subject_id=SUBJECT,
            deck_ids=(DECK_A, DECK_B),
            deck_weights=(5.0, 5.0),
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("studied", -1),
        ("unseen", -2),
        ("stability_days", 0.0),
        ("difficulty", 11.0),
        ("importance_weight", 0.0),
        ("recall_target", 1.5),
    ],
)
def test_tier_spec_rejects_invalid_values(field: str, value: object) -> None:
    values: dict[str, object] = {
        "studied": 1,
        "unseen": 0,
        "stability_days": 120.0,
        "difficulty": 5.0,
        "importance_weight": 1.0,
        "recall_target": None,
        "new_recall_goal": 0.0,
        "coverage_goal": 0.0,
        "allow_extra_new": False,
    }
    values[field] = value

    with pytest.raises(InvalidScenario):
        RevisionTierSpec(**values)  # type: ignore[arg-type]


def test_deck_factors_are_normalised_importance_weights() -> None:
    factors = make_collection(deck_weights=(5.0, 5.0)).deck_factors

    assert len(factors) == 2
    assert {factor for _, factor in factors} == {1.0}
    assert {deck_id for deck_id, _ in factors} == {DECK_A, DECK_B}


def test_collection_requires_two_distinct_deck_ids() -> None:
    with pytest.raises(InvalidScenario):
        make_collection(deck_ids=(DECK_A, DECK_A))

    payload = make_request().to_dict()
    collection = dict(payload["collection"])  # type: ignore[call-overload]
    del collection["deck_ids"]
    payload["collection"] = collection

    with pytest.raises(InvalidScenario):
        RevisionRequest.from_dict(payload)


def test_collection_size_and_sizes_are_derived_from_tiers() -> None:
    collection = make_collection()

    assert collection.size == 4800
    assert collection.studied_sizes == (400, 1200, 1600)
    assert collection.unseen_sizes == (200, 600, 800)
    assert collection.importance_weights == (1.0, 1.0, 1.0)


def test_tier_b_requires_a_target_outside_protect_a_mode() -> None:
    collection = make_collection(
        tiers=(
            make_revision_tier(400, recall_target=0.95),
            make_revision_tier(1200, recall_target=None),
            make_revision_tier(1600),
        )
    )

    with pytest.raises(InvalidScenario):
        make_request(
            collection=collection,
            options=make_revision_options(mode="protect_ab"),
        )


def test_tier_a_requires_a_target_in_every_mode() -> None:
    collection = make_collection(
        tiers=(
            make_revision_tier(400),
            make_revision_tier(1200, recall_target=0.85),
            make_revision_tier(1600),
        )
    )

    with pytest.raises(InvalidScenario):
        make_request(
            collection=collection,
            options=make_revision_options(mode="protect_a"),
        )


def test_protected_tier_must_contain_studied_cards() -> None:
    collection = make_collection(
        tiers=(
            make_revision_tier(0, unseen=10, recall_target=0.95),
            make_revision_tier(1200, recall_target=0.85),
            make_revision_tier(1600),
        )
    )

    with pytest.raises(InvalidScenario):
        make_request(collection=collection)


def test_tier_c_is_protected_by_its_target_not_a_separate_flag() -> None:
    unprotected = make_request()
    protected = make_request(
        collection=make_collection(
            tiers=(
                make_revision_tier(400, recall_target=0.95),
                make_revision_tier(1200, recall_target=0.85),
                make_revision_tier(1600, recall_target=0.8),
            )
        )
    )

    assert unprotected.protect_c is False
    assert protected.protect_c is True


def test_intake_search_requires_enabled_new_card_tiers() -> None:
    with pytest.raises(InvalidScenario):
        make_request(reverse=make_search(goal="intake"))


def test_duplicate_strategies_are_rejected() -> None:
    with pytest.raises(InvalidScenario):
        make_request(strategies=(DEFAULT_REVISION_STRATEGIES[0],) * 2)


def test_card_comparison_requires_regular_and_fully_optimized() -> None:
    with pytest.raises(InvalidScenario):
        make_request(strategies=(DEFAULT_REVISION_STRATEGIES[1],))


def test_relearning_thresholds_follow_the_mode() -> None:
    both = make_revision_options(
        mode="protect_ab_maximize_c",
        reassess_vital_relearning=True,
        reassess_high_yield_relearning=True,
    )
    only_a = make_revision_options(
        mode="protect_a",
        reassess_vital_relearning=True,
        reassess_high_yield_relearning=True,
    )

    assert dict(both.relearning_thresholds) == {1: 3, 2: 1}
    assert dict(only_a.relearning_thresholds) == {1: 3}


def test_options_have_no_invented_values() -> None:
    with pytest.raises(TypeError):
        RevisionOptions()  # type: ignore[call-arg]
