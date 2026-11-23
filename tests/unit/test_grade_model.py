"""Fallback grade-model probability tests."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fsrs_core.domain.simulation import SimulationProfile

from fsrs_exam_optimizer import CardState, Rating
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.adapters.grade_model import ProfileGradeModel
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

PROFILE = SimulationProfile()
AT = PLAN_START + timedelta(days=2)


def _model() -> FsrsMemoryModel:
    return FsrsMemoryModel(FsrsCalendar(TIME_ZONE, DAY_START_HOUR), SUBJECT_ID)


def test_review_probabilities_follow_the_recall_fallback() -> None:
    card = make_review_card(SUBJECT_ID)
    preset = make_preset()
    memory = _model()
    recall = memory.retrievability(card, AT, preset)
    probabilities = ProfileGradeModel(PROFILE).probabilities(card, AT, preset, memory)

    hard, good, easy = PROFILE.review_rating_prob
    assert probabilities[Rating.AGAIN] == pytest.approx(1.0 - recall)
    assert probabilities[Rating.HARD] == pytest.approx(recall * hard)
    assert probabilities[Rating.GOOD] == pytest.approx(recall * good)
    assert probabilities[Rating.EASY] == pytest.approx(recall * easy)
    assert sum(probabilities.values()) == pytest.approx(1.0)


def test_learning_rows_depend_on_the_previous_rating() -> None:
    card = make_learning_card(SUBJECT_ID)
    preset = make_preset()
    model = ProfileGradeModel(PROFILE)

    first = model.probabilities(card, AT, preset, _model(), None)
    after_good = model.probabilities(card, AT, preset, _model(), Rating.GOOD)
    after_easy = model.probabilities(card, AT, preset, _model(), Rating.EASY)

    assert [first[rating] for rating in Rating] == pytest.approx(
        PROFILE.learning_step_transitions[0]
    )
    assert [after_good[rating] for rating in Rating] == pytest.approx(
        PROFILE.learning_step_transitions[2]
    )
    assert [after_easy[rating] for rating in Rating] == pytest.approx(
        PROFILE.learning_step_transitions[2]
    )


def test_relearning_uses_its_own_rows() -> None:
    card = make_learning_card(SUBJECT_ID, state=CardState.RELEARNING)
    probabilities = ProfileGradeModel(PROFILE).probabilities(
        card, AT, make_preset(), _model(), None
    )
    assert [probabilities[rating] for rating in Rating] == pytest.approx(
        PROFILE.relearning_step_transitions[0]
    )


def test_new_cards_use_first_rating_probabilities() -> None:
    card = make_new_card(SUBJECT_ID)
    probabilities = ProfileGradeModel(PROFILE).probabilities(
        card, AT, make_preset(), _model(), None
    )
    assert [probabilities[rating] for rating in Rating] == pytest.approx(
        PROFILE.first_rating_prob
    )
