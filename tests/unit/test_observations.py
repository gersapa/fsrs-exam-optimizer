"""Canonical observation ordering and reset-episode segmentation (F-10)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from fsrs_exam_optimizer import (
    CardState,
    InvalidScenario,
    Rating,
    ReviewObservation,
    canonical_observation_key,
    has_reset_boundary,
    reset_episode_count,
    sort_observations,
    split_reset_episodes,
)
from tests.support import PLAN_START


def _observation(
    *,
    card_id: str = "card-a",
    minutes: int = 0,
    sequence: int | None = None,
    log_id: str | None = None,
    state_before: CardState = CardState.REVIEW,
    rating: Rating = Rating.GOOD,
) -> ReviewObservation:
    return ReviewObservation(
        card_id=card_id,
        review_time=PLAN_START + timedelta(minutes=minutes),
        study_day=PLAN_START.date(),
        rating=rating,
        state_before=state_before,
        state_after=CardState.REVIEW,
        sequence=sequence,
        log_id=log_id,
    )


def test_sort_observations_uses_sequence_then_log_id() -> None:
    rows = [
        _observation(sequence=2, log_id="b"),
        _observation(sequence=1, log_id="z"),
        _observation(sequence=1, log_id="a"),
    ]
    ordered = sort_observations(rows)
    assert [row.log_id for row in ordered] == ["a", "z", "b"]


def test_missing_sequence_sorts_after_present_at_the_same_instant() -> None:
    rows = [_observation(sequence=None, log_id="none"), _observation(sequence=0, log_id="zero")]
    ordered = sort_observations(rows)
    assert [row.log_id for row in ordered] == ["zero", "none"]


def test_duplicate_log_id_is_rejected() -> None:
    rows = [_observation(sequence=1, log_id="same"), _observation(sequence=2, log_id="same")]
    with pytest.raises(InvalidScenario):
        sort_observations(rows)


def test_sequence_is_part_of_the_canonical_key() -> None:
    first = _observation(sequence=1, log_id="b")
    second = _observation(sequence=2, log_id="a")
    assert canonical_observation_key(first) < canonical_observation_key(second)


def test_split_detects_a_new_state_boundary() -> None:
    rows = [
        _observation(minutes=0, sequence=1),
        _observation(minutes=10, sequence=2),
        _observation(
            minutes=20,
            sequence=1,
            state_before=CardState.NEW,
            log_id="reset",
        ),
    ]
    episodes = split_reset_episodes(rows)
    assert [(episode.index, episode.starts_at_reset) for episode in episodes] == [
        (0, False),
        (1, True),
    ]
    assert [len(episode.observations) for episode in episodes] == [2, 1]
    assert has_reset_boundary(rows)
    assert reset_episode_count(rows) == 1


def test_split_detects_a_sequence_restart() -> None:
    rows = [
        _observation(minutes=0, sequence=1),
        _observation(minutes=10, sequence=2),
        _observation(minutes=20, sequence=1),
    ]
    episodes = split_reset_episodes(rows)
    assert len(episodes) == 2
    assert episodes[1].starts_at_reset


def test_initial_new_is_not_a_reset() -> None:
    rows = [_observation(state_before=CardState.NEW, sequence=0)]
    episodes = split_reset_episodes(rows)
    assert len(episodes) == 1
    assert not episodes[0].starts_at_reset
    assert not has_reset_boundary(rows)


def test_episodes_group_by_card_and_preserve_every_observation() -> None:
    rows = [
        _observation(card_id="card-a", minutes=0, sequence=1),
        _observation(card_id="card-b", minutes=5, sequence=1),
        _observation(card_id="card-a", minutes=10, sequence=2),
    ]
    episodes = split_reset_episodes(rows)
    assert {episode.card_id for episode in episodes} == {"card-a", "card-b"}
    assert sum(len(episode.observations) for episode in episodes) == len(rows)
    assert all(
        all(item.card_id == episode.card_id for item in episode.observations)
        for episode in episodes
    )
