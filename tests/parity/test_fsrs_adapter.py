"""Parity with the authoritative ``fsrs_core`` 0.4.1 engine."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

import pytest
from fsrs_core.adapters.fsrs.engine import PyFsrsEngine
from fsrs_core.application.elapsed import elapsed_days
from fsrs_core.domain.card import Card
from fsrs_core.domain.config import SchedulerConfig
from fsrs_core.kernel.enums import Rating as FsrsRating
from fsrs_core.kernel.enums import State as FsrsState
from fsrs_core.kernel.ids import CardId, PresetId, UserId
from fsrs_core.kernel.study_calendar import StudyCalendar

from fsrs_exam_optimizer import CardMemoryState, CardState, PresetConfig, Rating
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from tests.support import (
    DAY_START_HOUR,
    PLAN_START,
    SUBJECT_ID,
    TIME_ZONE,
    make_learning_card,
    make_new_card,
    make_preset,
    make_review_card,
)

AT = PLAN_START + timedelta(days=1)
ENGINE = PyFsrsEngine()
CALENDAR = StudyCalendar.from_timezone(TIME_ZONE, DAY_START_HOUR)


def _fsrs_card(card: CardMemoryState) -> Card:
    return Card(
        id=CardId(UUID(card.card_id)),
        user_id=UserId(UUID(SUBJECT_ID)),
        preset_id=PresetId(UUID(card.preset_id)),
        state=FsrsState(int(card.state)),
        step=card.step,
        stability=card.stability,
        difficulty=card.difficulty,
        due=card.due_at if card.due_at is not None else card.created_at,
        last_review=card.last_review_at,
        created_at=card.created_at,
        updated_at=card.created_at,
        reps=card.reps,
        lapses=card.lapses,
        retention_override=card.retention_override,
    )


def _config(preset: PresetConfig) -> SchedulerConfig:
    return SchedulerConfig(
        parameters=preset.parameters,
        desired_retention=preset.desired_retention,
        learning_steps=tuple(
            timedelta(seconds=step) for step in preset.learning_steps_seconds
        ),
        relearning_steps=tuple(
            timedelta(seconds=step) for step in preset.relearning_steps_seconds
        ),
        maximum_interval=preset.maximum_interval_days,
        enable_fuzzing=preset.enable_fuzzing,
    )


def _adapter() -> FsrsMemoryModel:
    return FsrsMemoryModel(FsrsCalendar(TIME_ZONE, DAY_START_HOUR), SUBJECT_ID)


def _cards() -> list[CardMemoryState]:
    return [
        make_new_card(SUBJECT_ID),
        make_learning_card(SUBJECT_ID),
        make_review_card(SUBJECT_ID),
        make_learning_card(SUBJECT_ID, state=CardState.RELEARNING),
    ]


def _card_id(card: CardMemoryState) -> str:
    return card.card_id


@pytest.mark.parametrize("card_index", range(4))
@pytest.mark.parametrize("rating", [Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY])
def test_review_transition_matches_the_engine(card_index: int, rating: Rating) -> None:
    card = _cards()[card_index]
    preset = make_preset()
    fsrs_card = _fsrs_card(card)
    study_days, engine_days = elapsed_days(fsrs_card, AT, CALENDAR)
    direct = ENGINE.review(
        fsrs_card,
        FsrsRating(int(rating)),
        AT,
        study_days,
        engine_days,
        _config(preset),
        fuzzing=False,
    )
    adapted = _adapter().review(card, rating, AT, preset)

    assert adapted.state_before is CardState(int(direct.state_before))
    assert adapted.state_after is CardState(int(direct.state_after))
    assert adapted.step_before == direct.step_before
    assert adapted.step_after == direct.step_after
    assert adapted.stability_before == direct.stability_before
    assert adapted.stability_after == direct.stability_after
    assert adapted.difficulty_before == direct.difficulty_before
    assert adapted.difficulty_after == direct.difficulty_after
    assert adapted.due_at == direct.due_raw
    assert adapted.interval_days == direct.interval_days
    assert adapted.interval_seconds == direct.interval_seconds
    assert adapted.elapsed_study_days == direct.elapsed_study_days
    assert adapted.elapsed_engine_days == direct.elapsed_engine_days


@pytest.mark.parametrize("card_index", range(4))
def test_preview_matches_the_engine(card_index: int) -> None:
    card = _cards()[card_index]
    preset = make_preset()
    fsrs_card = _fsrs_card(card)
    study_days, engine_days = elapsed_days(fsrs_card, AT, CALENDAR)
    direct = ENGINE.preview(fsrs_card, AT, study_days, engine_days, _config(preset))
    adapted = _adapter().preview(card, AT, preset)

    assert set(adapted) == {Rating(int(key)) for key in direct}
    for rating, outcome in direct.items():
        transition = adapted[Rating(int(rating))]
        assert transition.state_after is CardState(int(outcome.state_after))
        assert transition.stability_after == outcome.stability_after
        assert transition.difficulty_after == outcome.difficulty_after
        assert transition.interval_seconds == outcome.interval_seconds


def test_retrievability_matches_the_engine() -> None:
    preset = make_preset()
    for card in (make_learning_card(SUBJECT_ID), make_review_card(SUBJECT_ID)):
        fsrs_card = _fsrs_card(card)
        _, engine_days = elapsed_days(fsrs_card, AT, CALENDAR)
        direct = ENGINE.retrievability(fsrs_card, AT, engine_days, _config(preset))
        assert _adapter().retrievability(card, AT, preset) == direct


def test_rsd_primitive_matches_the_engine() -> None:
    preset = make_preset()
    card = make_review_card(SUBJECT_ID)
    elapsed = CALENDAR.elapsed_study_days(card.last_review_at, AT)
    direct = ENGINE.retrievability_at(card.stability, elapsed, preset.decay)
    assert _adapter().retrievability_at(card, AT, preset) == direct


def test_dual_retrievability_paths_agree_across_a_grid() -> None:
    """F-11: 0.4.x caches ``factor`` in ``retrievability`` and recomputes it in
    ``retrievability_at``; both paths must agree and match the adapter."""
    preset = make_preset()
    config = _config(preset)
    adapter = _adapter()
    at = PLAN_START
    for stability in (0.5, 1.0, 2.5, 10.0, 100.0, 1000.0):
        for elapsed in (0, 1, 3, 10, 30, 365):
            card = make_review_card(
                SUBJECT_ID,
                stability=stability,
                last_review_at=at - timedelta(days=elapsed),
                due_at=at,
            )
            fsrs_card = _fsrs_card(card)
            _, engine_days = elapsed_days(fsrs_card, at, CALENDAR)
            cached = ENGINE.retrievability(fsrs_card, at, engine_days, config)
            recomputed = ENGINE.retrievability_at(stability, elapsed, preset.decay)
            assert cached == pytest.approx(recomputed, abs=1e-12)
            assert adapter.retrievability(card, at, preset) == pytest.approx(
                recomputed, abs=1e-12
            )
            assert adapter.retrievability_at(card, at, preset) == pytest.approx(
                recomputed, abs=1e-12
            )


def test_elapsed_rule_matches_the_engine() -> None:
    for card in _cards():
        fsrs_card = _fsrs_card(card)
        study_days, engine_days = elapsed_days(fsrs_card, AT, CALENDAR)
        adapted = _adapter().elapsed(card, AT)
        assert (adapted.study_days, adapted.engine_days) == (study_days, engine_days)


def test_parameter_hash_matches_the_engine() -> None:
    preset = make_preset()
    assert preset.parameter_hash == _config(preset).parameters_hash


def test_retention_override_matches_the_engine() -> None:
    preset = make_preset()
    card = make_review_card(SUBJECT_ID, retention_override=0.8)
    fsrs_card = _fsrs_card(card)
    study_days, engine_days = elapsed_days(fsrs_card, AT, CALENDAR)
    direct = ENGINE.review(
        fsrs_card,
        FsrsRating.GOOD,
        AT,
        study_days,
        engine_days,
        _config(preset).with_retention(0.8),
        fuzzing=False,
    )
    adapted = _adapter().review(card, Rating.GOOD, AT, preset)
    assert adapted.stability_after == direct.stability_after
    assert adapted.due_at == direct.due_raw


def test_simulated_transitions_never_fuzz() -> None:
    preset = make_preset(enable_fuzzing=True)
    card = make_review_card(SUBJECT_ID)
    model = _adapter()
    first = model.review(card, Rating.GOOD, AT, preset)
    second = model.review(card, Rating.GOOD, AT, preset)
    assert first == second
    fsrs_card = _fsrs_card(card)
    study_days, engine_days = elapsed_days(fsrs_card, AT, CALENDAR)
    direct = ENGINE.review(
        fsrs_card,
        FsrsRating.GOOD,
        AT,
        study_days,
        engine_days,
        _config(preset),
        fuzzing=False,
    )
    assert first.due_at == direct.due_raw


def test_seeded_fuzz_draw_matches_the_engine() -> None:
    preset = make_preset(enable_fuzzing=True)
    card = make_review_card(
        SUBJECT_ID,
        stability=50.0,
        last_review_at=AT - timedelta(days=10),
        due_at=AT,
    )
    fsrs_card = _fsrs_card(card)
    study_days, engine_days = elapsed_days(fsrs_card, AT, CALENDAR)
    direct = ENGINE.review(
        fsrs_card,
        FsrsRating.GOOD,
        AT,
        study_days,
        engine_days,
        _config(preset),
        fuzzing=True,
        fuzz_draw=0.25,
    )
    first = _adapter().review(card, Rating.GOOD, AT, preset, fuzz_draw=0.25)
    second = _adapter().review(card, Rating.GOOD, AT, preset, fuzz_draw=0.25)
    assert first == second
    assert first.due_at == direct.due_raw
    assert first.interval_days == direct.interval_days

    plain = _adapter().review(card, Rating.GOOD, AT, preset)
    direct_plain = ENGINE.review(
        fsrs_card,
        FsrsRating.GOOD,
        AT,
        study_days,
        engine_days,
        _config(preset),
        fuzzing=False,
    )
    assert plain.due_at == direct_plain.due_raw


def test_neutral_dto_accepts_engine_valid_states() -> None:
    for card in _cards():
        _fsrs_card(card)
        assert card.card_id == str(UUID(card.card_id))
    assert _card_id(_cards()[2]) == SUBJECT_ID


def test_adapter_supports_retention_sources() -> None:
    preset = make_preset()
    card = make_review_card(SUBJECT_ID, retention_override=0.95)
    transition = _adapter().review(card, Rating.GOOD, AT, preset)
    assert transition.stability_after > 0
    assert isinstance(transition.due_at, datetime)
