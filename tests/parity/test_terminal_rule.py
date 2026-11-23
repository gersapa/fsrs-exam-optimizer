"""ADR-0026 terminal recall across every card state."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import NoReturn

import pytest
from fsrs_core.application.elapsed import elapsed_days

from fsrs_exam_optimizer import CardMemoryState, CardState, PresetConfig
from fsrs_exam_optimizer.domain import terminal_recall
from tests.parity.engine_support import (
    AT,
    ENGINE,
    engine_card,
    make_calendar,
    make_model,
    neutral_card,
    scheduler_config,
)
from tests.support import make_preset

EXAM_AT = AT + timedelta(days=10)
CALENDAR = make_calendar()


def _cases() -> list[CardMemoryState]:
    return [
        neutral_card(CardState.NEW),
        neutral_card(CardState.LEARNING, step=0, stability=3.0, difficulty=5.0),
        neutral_card(CardState.REVIEW, stability=10.0, difficulty=5.0),
        neutral_card(CardState.RELEARNING, step=0, stability=4.0, difficulty=5.0),
    ]


@pytest.mark.parametrize("card", _cases(), ids=["NEW", "LEARNING", "REVIEW", "RELEARNING"])
def test_terminal_rule_matches_the_engine(card: CardMemoryState) -> None:
    preset = make_preset()
    model = make_model()
    if card.state is CardState.NEW:
        assert terminal_recall(card, EXAM_AT, preset, model) == 0.0
        return

    fsrs_card = engine_card(card)
    study_days, engine_days = elapsed_days(fsrs_card, EXAM_AT, CALENDAR)
    if card.state is CardState.REVIEW:
        assert card.stability is not None
        expected = ENGINE.retrievability_at(card.stability, study_days, preset.decay)
    else:
        expected = ENGINE.retrievability(
            fsrs_card, EXAM_AT, engine_days, scheduler_config(preset)
        )
    assert terminal_recall(card, EXAM_AT, preset, model) == expected


def test_relearning_same_day_uses_zero_engine_days() -> None:
    preset: PresetConfig = make_preset()
    card = neutral_card(
        CardState.RELEARNING,
        step=0,
        stability=4.0,
        difficulty=5.0,
        last_review_at=EXAM_AT - timedelta(hours=2),
    )
    model = make_model()
    fsrs_card = engine_card(card)
    _, engine_days = elapsed_days(fsrs_card, EXAM_AT, CALENDAR)
    assert engine_days == 0
    expected = ENGINE.retrievability(
        fsrs_card, EXAM_AT, engine_days, scheduler_config(preset)
    )
    assert terminal_recall(card, EXAM_AT, preset, model) == expected


class _ExplodingModel:
    engine_id = "stub"
    engine_version = "0"

    def _fail(self, *args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("NEW cards must not consult the memory model")

    review = retrievability = retrievability_at = preview = elapsed = _fail
    validate_preset = _fail


def test_new_cards_never_consult_the_memory_model() -> None:
    card = neutral_card(CardState.NEW)
    assert terminal_recall(card, EXAM_AT, make_preset(), _ExplodingModel()) == 0.0  # type: ignore[arg-type]


def test_new_card_zero_is_exact_even_at_a_far_exam() -> None:
    card = neutral_card(CardState.NEW)
    model = make_model()
    distant = datetime(2030, 1, 1, tzinfo=EXAM_AT.tzinfo)
    assert terminal_recall(card, distant, make_preset(), model) == 0.0
