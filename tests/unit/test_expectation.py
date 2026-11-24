"""Expected-value valuation over the grade model."""

from __future__ import annotations

from datetime import datetime

import pytest

from fsrs_exam_optimizer import CardMemoryState, CardState, Rating
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.adapters.grade_model import ProfileGradeModel
from fsrs_exam_optimizer.contracts.errors import InvalidScenario
from fsrs_exam_optimizer.domain import (
    card_after,
    expected_episode,
    follow_up_instant_legal,
    one_step_expected_gain,
    review_instant,
    terminal_recall,
)
from tests.support import (
    ALLOWED_DATES,
    BLACKOUT_DATES,
    DAY_START_HOUR,
    EXAM_AT,
    SUBJECT_ID,
    TIME_ZONE,
    FixedGradeModel,
    make_learning_card,
    make_preset,
    make_review_card,
    make_scenario,
)

CALENDAR = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
MEMORY = FsrsMemoryModel(CALENDAR, SUBJECT_ID)
PRESET = make_preset()
SCENARIO = make_scenario()
ALLOWED = set(ALLOWED_DATES) - set(BLACKOUT_DATES)
START = review_instant(SCENARIO, CALENDAR, ALLOWED_DATES[0])


class UniformGradeModel:
    model_id = "uniform"
    model_version = "1"

    def probabilities(self, card, at, preset, memory_model, previous_rating=None):
        return {rating: 0.25 for rating in Rating}


class MissingRatingModel:
    model_id = "missing"
    model_version = "1"

    def probabilities(self, card, at, preset, memory_model, previous_rating=None):
        return {Rating.AGAIN: 0.5, Rating.GOOD: 0.5}


class NegativeGradeModel:
    model_id = "negative"
    model_version = "1"

    def probabilities(self, card, at, preset, memory_model, previous_rating=None):
        return {
            Rating.AGAIN: 1.5,
            Rating.HARD: -0.5,
            Rating.GOOD: 0.0,
            Rating.EASY: 0.0,
        }


class ZeroTotalGradeModel:
    model_id = "zero"
    model_version = "1"

    def probabilities(self, card, at, preset, memory_model, previous_rating=None):
        return {rating: 0.0 for rating in Rating}


def _expectation(card: CardMemoryState, grade_model, at: datetime = START, weight=1.0):
    return expected_episode(
        card,
        at,
        scenario=SCENARIO,
        preset=PRESET,
        memory_model=MEMORY,
        grade_model=grade_model,
        calendar=CALENDAR,
        allowed_days=ALLOWED,
        base_recall=terminal_recall(card, EXAM_AT, PRESET, MEMORY),
        weight=weight,
    )


def _good_episode(card: CardMemoryState, at: datetime) -> tuple[int, float]:
    current = card
    attempts = 0
    while True:
        transition = MEMORY.review(current, Rating.GOOD, at, PRESET)
        attempts += 1
        current = card_after(current, at, transition)
        if transition.state_after is CardState.REVIEW:
            break
        if not follow_up_instant_legal(
            transition.due_at, at, EXAM_AT, CALENDAR, ALLOWED
        ):
            break
        at = transition.due_at
    return attempts, terminal_recall(current, EXAM_AT, PRESET, MEMORY)


def test_fixed_good_matches_the_deterministic_good_episode() -> None:
    card = make_review_card(SUBJECT_ID)
    base = terminal_recall(card, EXAM_AT, PRESET, MEMORY)
    expectation = _expectation(card, FixedGradeModel(Rating.GOOD))
    attempts, final = _good_episode(card, START)

    assert expectation is not None
    assert expectation.expected_attempts == pytest.approx(attempts)
    assert expectation.expected_final_recall == pytest.approx(final)
    assert expectation.expected_gain == pytest.approx(final - base)
    assert expectation.pruned_mass == 0.0
    assert expectation.truncated is False


def test_learning_fixed_good_matches_the_deterministic_episode() -> None:
    card = make_learning_card(SUBJECT_ID)
    expectation = _expectation(card, FixedGradeModel(Rating.GOOD))
    attempts, final = _good_episode(card, START)

    assert expectation is not None
    assert expectation.expected_attempts == pytest.approx(attempts)
    assert expectation.expected_final_recall == pytest.approx(final)


def test_fixed_again_is_pessimistic_and_charges_follow_ups() -> None:
    card = make_review_card(SUBJECT_ID)
    good = _expectation(card, FixedGradeModel(Rating.GOOD))
    again = _expectation(card, FixedGradeModel(Rating.AGAIN))

    assert good is not None and again is not None
    assert again.expected_final_recall <= good.expected_final_recall
    assert again.expected_attempts >= 1.0
    assert again.expected_gain < good.expected_gain


def test_uniform_grades_produce_a_bounded_expectation() -> None:
    card = make_learning_card(SUBJECT_ID)
    expectation = _expectation(card, UniformGradeModel())

    assert expectation is not None
    assert 0.0 <= expectation.expected_final_recall <= 1.0
    assert expectation.expected_attempts >= 1.0
    assert 0.0 <= expectation.pruned_mass <= 1.0
    assert expectation.node_count >= 1


def test_illegal_start_returns_none() -> None:
    card = make_review_card(SUBJECT_ID)
    assert _expectation(card, FixedGradeModel(Rating.GOOD), at=EXAM_AT) is None
    assert (
        _expectation(
            card, FixedGradeModel(Rating.GOOD), at=card.last_review_at
        )
        is None
    )
    blackout = review_instant(SCENARIO, CALENDAR, BLACKOUT_DATES[0])
    assert _expectation(card, FixedGradeModel(Rating.GOOD), at=blackout) is None


@pytest.mark.parametrize(
    "grade_model",
    [MissingRatingModel(), NegativeGradeModel(), ZeroTotalGradeModel()],
)
def test_invalid_grade_distributions_are_rejected(grade_model: object) -> None:
    card = make_review_card(SUBJECT_ID)
    with pytest.raises(InvalidScenario):
        _expectation(card, grade_model)


def test_expectation_is_deterministic() -> None:
    card = make_learning_card(SUBJECT_ID)
    first = _expectation(card, ProfileGradeModel())
    second = _expectation(card, ProfileGradeModel())
    assert first == second


def test_one_step_gain_matches_a_fixed_good_transition() -> None:
    card = make_review_card(SUBJECT_ID)
    before = terminal_recall(card, EXAM_AT, PRESET, MEMORY)
    transition = MEMORY.review(card, Rating.GOOD, START, PRESET)
    after = terminal_recall(
        card_after(card, START, transition), EXAM_AT, PRESET, MEMORY
    )
    gain = one_step_expected_gain(
        card,
        START,
        scenario=SCENARIO,
        preset=PRESET,
        memory_model=MEMORY,
        grade_model=FixedGradeModel(Rating.GOOD),
        weight=1.0,
    )
    assert gain == pytest.approx(after - before)


def test_one_step_gain_uses_the_learning_previous_rating() -> None:
    after_good = make_learning_card(SUBJECT_ID, last_rating=Rating.GOOD)
    after_again = make_learning_card(SUBJECT_ID, last_rating=Rating.AGAIN)
    kwargs = {
        "scenario": SCENARIO,
        "preset": PRESET,
        "memory_model": MEMORY,
        "grade_model": ProfileGradeModel(),
        "weight": 1.0,
    }
    assert one_step_expected_gain(
        after_good, START, **kwargs
    ) != pytest.approx(one_step_expected_gain(after_again, START, **kwargs))
