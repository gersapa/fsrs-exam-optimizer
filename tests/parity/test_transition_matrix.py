"""Adversarial transition parity: boundaries, empty steps, caps, and chains."""

from __future__ import annotations

from datetime import timedelta
from itertools import pairwise

import pytest
from fsrs_core.kernel.enums import Rating as FsrsRating

from fsrs_exam_optimizer import CardState, Rating
from fsrs_exam_optimizer.contracts import InvalidMemorySnapshot
from tests.parity.engine_support import (
    AT,
    compare_review,
    make_calendar,
    make_model,
    neutral_card,
)
from tests.support import make_preset

ALL_RATINGS = (Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY)


@pytest.mark.parametrize("rating", ALL_RATINGS)
def test_review_same_day_and_next_day(rating: Rating) -> None:
    preset = make_preset(relearning_steps_seconds=())
    same_day = neutral_card(
        CardState.REVIEW, last_review_at=AT, stability=10.0, difficulty=5.0
    )
    next_day = neutral_card(
        CardState.REVIEW, last_review_at=AT - timedelta(days=1), stability=10.0, difficulty=5.0
    )
    same = compare_review(same_day, rating, AT, preset)
    later = compare_review(next_day, rating, AT, preset)
    assert same.elapsed_engine_days == 0
    assert later.elapsed_engine_days == 1
    assert same.state_after is CardState.REVIEW
    assert later.state_after is CardState.REVIEW


@pytest.mark.parametrize("step", [0, 1, 2, 7])
@pytest.mark.parametrize("rating", ALL_RATINGS)
def test_learning_steps_at_and_past_the_end(step: int, rating: Rating) -> None:
    preset = make_preset(learning_steps_seconds=(60, 600))
    card = neutral_card(CardState.LEARNING, step=step, stability=4.0, difficulty=5.0)
    outcome = compare_review(card, rating, AT, preset)
    if rating is Rating.AGAIN:
        assert outcome.state_after is CardState.LEARNING
        assert outcome.step_after == 0
    elif step >= 2:
        assert outcome.state_after is CardState.REVIEW
        assert outcome.step_after is None


@pytest.mark.parametrize("step", [0, 1, 6])
@pytest.mark.parametrize("rating", ALL_RATINGS)
def test_relearning_steps_at_and_past_the_end(step: int, rating: Rating) -> None:
    preset = make_preset(relearning_steps_seconds=(600,))
    card = neutral_card(CardState.RELEARNING, step=step, stability=4.0, difficulty=5.0)
    outcome = compare_review(card, rating, AT, preset)
    if rating is Rating.AGAIN:
        assert outcome.state_after is CardState.RELEARNING
        assert outcome.step_after == 0
    elif step >= 1:
        assert outcome.state_after is CardState.REVIEW


@pytest.mark.parametrize("rating", ALL_RATINGS)
def test_empty_learning_steps_graduate_new_cards(rating: Rating) -> None:
    preset = make_preset(learning_steps_seconds=(), relearning_steps_seconds=())
    card = neutral_card(CardState.NEW)
    outcome = compare_review(card, rating, AT, preset)
    assert outcome.state_after is CardState.REVIEW
    assert outcome.step_after is None
    assert outcome.interval_days >= 1


def test_review_lapse_without_relearning_steps_stays_in_review() -> None:
    preset = make_preset(relearning_steps_seconds=())
    card = neutral_card(CardState.REVIEW, stability=10.0, difficulty=5.0)
    outcome = compare_review(card, Rating.AGAIN, AT, preset)
    assert outcome.state_after is CardState.REVIEW
    assert outcome.step_after is None


@pytest.mark.parametrize("rating", ALL_RATINGS)
def test_relearning_without_relearning_steps_graduates(rating: Rating) -> None:
    preset = make_preset(relearning_steps_seconds=())
    card = neutral_card(CardState.RELEARNING, step=0, stability=5.0, difficulty=5.0)
    outcome = compare_review(card, rating, AT, preset)
    assert outcome.state_after is CardState.REVIEW
    assert outcome.step_after is None


@pytest.mark.parametrize("rating", ALL_RATINGS)
@pytest.mark.parametrize("stability", [0.001, 1.0, 1000.0])
def test_maximum_interval_of_one_day_caps_review_intervals(
    rating: Rating, stability: float
) -> None:
    preset = make_preset(maximum_interval_days=1, relearning_steps_seconds=())
    card = neutral_card(CardState.REVIEW, stability=stability, difficulty=5.0)
    outcome = compare_review(card, rating, AT, preset)
    assert outcome.state_after is CardState.REVIEW
    assert outcome.interval_days == 1
    assert outcome.interval_seconds == 86_400
    assert outcome.due_at == AT + timedelta(days=1)


def test_maximum_interval_does_not_clamp_a_learning_step() -> None:
    preset = make_preset(maximum_interval_days=1, relearning_steps_seconds=(600,))
    card = neutral_card(CardState.REVIEW, stability=10.0, difficulty=5.0)
    outcome = compare_review(card, Rating.AGAIN, AT, preset)
    assert outcome.state_after is CardState.RELEARNING
    assert outcome.interval_days == 0
    assert outcome.interval_seconds == 600


@pytest.mark.parametrize("rating", ALL_RATINGS)
@pytest.mark.parametrize("stability", [0.001, 1e9])
@pytest.mark.parametrize("maximum", [1, 36500])
def test_extreme_stabilities_match(
    rating: Rating, stability: float, maximum: int
) -> None:
    preset = make_preset(maximum_interval_days=maximum, relearning_steps_seconds=())
    card = neutral_card(CardState.REVIEW, stability=stability, difficulty=5.0)
    outcome = compare_review(card, rating, AT, preset)
    assert outcome.stability_after >= 0.001
    assert outcome.interval_days >= 1
    assert outcome.interval_days <= maximum


@pytest.mark.parametrize("rating", ALL_RATINGS)
@pytest.mark.parametrize("difficulty", [1.0, 10.0])
def test_difficulty_at_the_bounds(rating: Rating, difficulty: float) -> None:
    card = neutral_card(CardState.REVIEW, stability=10.0, difficulty=difficulty)
    outcome = compare_review(card, rating, AT, make_preset())
    assert 1.0 <= outcome.difficulty_after <= 10.0


@pytest.mark.parametrize("retention", [0.7, 0.99])
def test_desired_retention_extremes(retention: float) -> None:
    preset = make_preset(desired_retention=retention)
    card = neutral_card(CardState.REVIEW, stability=10.0, difficulty=5.0)
    outcome = compare_review(card, Rating.GOOD, AT, preset)
    assert outcome.interval_days >= 1


def test_higher_retention_yields_a_shorter_interval() -> None:
    low = compare_review(
        neutral_card(CardState.REVIEW),
        Rating.GOOD,
        AT,
        make_preset(desired_retention=0.7),
    )
    high = compare_review(
        neutral_card(CardState.REVIEW),
        Rating.GOOD,
        AT,
        make_preset(desired_retention=0.99),
    )
    assert high.stability_after == low.stability_after
    assert high.interval_days < low.interval_days


def test_ten_lapses_match_the_engine_at_every_step() -> None:
    preset = make_preset(relearning_steps_seconds=())
    stability = 10.0
    difficulty = 5.0
    stabilities: list[float] = []
    for index in range(10):
        at = AT + timedelta(days=index)
        card = neutral_card(
            CardState.REVIEW,
            stability=stability,
            difficulty=difficulty,
            last_review_at=at - timedelta(days=1),
        )
        outcome = compare_review(card, Rating.AGAIN, at, preset)
        stabilities.append(outcome.stability_after)
        stability = outcome.stability_after
        difficulty = outcome.difficulty_after
    assert all(later < earlier for earlier, later in pairwise(stabilities))


@pytest.mark.parametrize("tie", [2.5, 4.5, 6.5, 10.5, 12.5])
def test_interval_ties_round_half_to_even(tie: float) -> None:
    from fsrs_core.kernel.defaults import DEFAULT_FSRS6_PARAMETERS

    parameters = (
        DEFAULT_FSRS6_PARAMETERS[0],
        DEFAULT_FSRS6_PARAMETERS[1],
        DEFAULT_FSRS6_PARAMETERS[2],
        tie,
    ) + DEFAULT_FSRS6_PARAMETERS[4:]
    preset = make_preset(
        parameters=parameters,
        learning_steps_seconds=(),
        relearning_steps_seconds=(),
    )
    outcome = compare_review(neutral_card(CardState.NEW), Rating.EASY, AT, preset)
    assert outcome.state_after is CardState.REVIEW
    assert outcome.interval_days == round(tie)


def test_learning_step_past_the_end_restarts_on_again() -> None:
    preset = make_preset(learning_steps_seconds=(60, 600))
    card = neutral_card(CardState.LEARNING, step=7, stability=4.0, difficulty=5.0)
    outcome = compare_review(card, Rating.AGAIN, AT, preset)
    assert outcome.state_after is CardState.LEARNING
    assert outcome.step_after == 0
    assert outcome.interval_seconds == 60


def test_preview_matches_for_an_empty_step_configuration() -> None:
    from fsrs_core.application.elapsed import elapsed_days

    from tests.parity.engine_support import (
        ENGINE,
        assert_same_transition,
        engine_card,
        scheduler_config,
    )

    preset = make_preset(learning_steps_seconds=(), relearning_steps_seconds=())
    card = neutral_card(CardState.NEW)
    fsrs_card = engine_card(card)
    study_days, engine_days = elapsed_days(fsrs_card, AT, make_calendar())
    direct = ENGINE.preview(fsrs_card, AT, study_days, engine_days, scheduler_config(preset))
    adapted = make_model().preview(card, AT, preset)
    assert set(adapted) == set(ALL_RATINGS)
    for rating in ALL_RATINGS:
        assert_same_transition(
            adapted[rating], direct[FsrsRating(int(rating))], f"preview {rating}"
        )


def test_engine_rejects_an_invalid_weight_and_the_adapter_is_typed() -> None:
    from fsrs_core.kernel.defaults import DEFAULT_FSRS6_PARAMETERS
    from fsrs_core.kernel.errors import FsrsCoreError

    from tests.parity.engine_support import ENGINE, engine_card, scheduler_config

    parameters = (0.0,) + DEFAULT_FSRS6_PARAMETERS[1:]  # w[0] lower bound is 0.001
    preset = make_preset(parameters=parameters)
    card = neutral_card(CardState.REVIEW)
    fsrs_card = engine_card(card)
    with pytest.raises(FsrsCoreError):
        ENGINE.review(
            fsrs_card, FsrsRating.GOOD, AT, 1, 1, scheduler_config(preset), fuzzing=False
        )
    with pytest.raises(InvalidMemorySnapshot):
        make_model().review(card, Rating.GOOD, AT, preset)
