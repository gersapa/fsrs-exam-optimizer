"""Terminal objective and no-extra-review baseline tests (ADR-0026)."""

from __future__ import annotations

import math

import pytest

from fsrs_exam_optimizer import CardState, Scope, no_extra_reviews
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from fsrs_exam_optimizer.domain import terminal_recall
from fsrs_exam_optimizer.evaluation import evaluate_no_extra_reviews
from tests.support import (
    SUBJECT_ID,
    make_learning_card,
    make_new_card,
    make_preset,
    make_review_card,
    make_scenario,
    make_snapshot,
)


def test_new_card_contributes_zero(memory_model: FsrsMemoryModel) -> None:
    card = make_new_card(SUBJECT_ID)
    assert terminal_recall(card, make_scenario().exam_at, make_preset(), memory_model) == 0.0


def test_review_card_uses_the_rsd_primitive(memory_model: FsrsMemoryModel) -> None:
    card = make_review_card(SUBJECT_ID)
    scenario = make_scenario()
    preset = make_preset()
    expected = memory_model.retrievability_at(card, scenario.exam_at, preset)
    assert terminal_recall(card, scenario.exam_at, preset, memory_model) == expected
    assert 0.0 <= expected <= 1.0


def test_learning_card_uses_engine_retrievability(memory_model: FsrsMemoryModel) -> None:
    card = make_learning_card(SUBJECT_ID)
    scenario = make_scenario()
    preset = make_preset()
    expected = memory_model.retrievability(card, scenario.exam_at, preset)
    assert terminal_recall(card, scenario.exam_at, preset, memory_model) == expected


def test_baseline_sums_weights_and_reports_unlearned(
    memory_model: FsrsMemoryModel,
) -> None:
    cards = (
        make_review_card(SUBJECT_ID, weight=2.0),
        make_review_card("44444444-4444-4444-8444-444444444444"),
        make_new_card("55555555-5555-4555-8555-555555555555"),
    )
    snapshot = make_snapshot(cards)
    forecast = evaluate_no_extra_reviews(snapshot, make_scenario(), memory_model)

    first = forecast.per_card_recall[SUBJECT_ID]
    second = forecast.per_card_recall["44444444-4444-4444-8444-444444444444"]
    assert forecast.unweighted_recall == pytest.approx(first + second)
    assert forecast.weighted_recall == pytest.approx(2 * first + second)
    assert forecast.unlearned_cards == 1
    assert forecast.counts_by_state == {"NEW": 1, "REVIEW": 2}
    assert forecast.mean_terminal_recall == pytest.approx((first + second) / 3)
    assert math.isclose(forecast.mean_terminal_recall, forecast.unweighted_recall / 3)


def test_baseline_respects_scope(memory_model: FsrsMemoryModel) -> None:
    cards = (
        make_review_card(SUBJECT_ID, deck_id="deck-a"),
        make_review_card("44444444-4444-4444-8444-444444444444", deck_id="deck-b"),
    )
    snapshot = make_snapshot(cards)
    scenario = make_scenario(scope=Scope(include_decks=("deck-a",)))
    forecast = evaluate_no_extra_reviews(snapshot, scenario, memory_model)
    assert forecast.eligible_cards == 1
    assert list(forecast.per_card_recall) == [SUBJECT_ID]


def test_suspended_cards_are_excluded_by_default(memory_model: FsrsMemoryModel) -> None:
    cards = (
        make_review_card(SUBJECT_ID),
        make_review_card(
            "44444444-4444-4444-8444-444444444444",
            suspended=True,
        ),
    )
    forecast = evaluate_no_extra_reviews(
        make_snapshot(cards), make_scenario(), memory_model
    )
    assert forecast.eligible_cards == 1


def test_zero_weight_card_is_outside_the_objective(memory_model: FsrsMemoryModel) -> None:
    cards = (
        make_review_card(SUBJECT_ID, weight=0.0),
        make_new_card("55555555-5555-4555-8555-555555555555"),
    )
    forecast = evaluate_no_extra_reviews(
        make_snapshot(cards), make_scenario(), memory_model
    )
    assert forecast.weighted_recall == 0.0
    assert forecast.unweighted_recall >= 0.0


def test_baseline_discloses_modeling_conventions(
    memory_model: FsrsMemoryModel,
) -> None:
    forecast = evaluate_no_extra_reviews(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(),
        memory_model,
    )
    assert any(
        warning.startswith("fuzz_convention") for warning in forecast.warnings
    )
    assert any(
        warning.startswith("exam_time_resolution") for warning in forecast.warnings
    )


def test_facade_returns_the_same_baseline(memory_model: FsrsMemoryModel) -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario()
    direct = evaluate_no_extra_reviews(snapshot, scenario, memory_model)
    via_facade = no_extra_reviews(snapshot, scenario, memory_model=memory_model)
    assert direct.to_dict() == via_facade.to_dict()


def test_learning_state_denominator_is_included(memory_model: FsrsMemoryModel) -> None:
    cards = (
        make_learning_card(SUBJECT_ID),
        make_learning_card(
            "44444444-4444-4444-8444-444444444444",
            state=CardState.RELEARNING,
        ),
    )
    forecast = evaluate_no_extra_reviews(
        make_snapshot(cards), make_scenario(), memory_model
    )
    assert forecast.counts_by_state == {"LEARNING": 1, "RELEARNING": 1}
    assert forecast.mean_terminal_recall > 0.0
