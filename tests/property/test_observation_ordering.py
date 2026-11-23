"""Property guarantees for canonical observation ordering and episode segmentation."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from fsrs_exam_optimizer import (
    CardState,
    Rating,
    ReviewObservation,
    canonical_observation_key,
    sort_observations,
    split_reset_episodes,
)

CARDS = ("card-a", "card-b", "card-c")


@st.composite
def observation_sets(draw):  # type: ignore[no-untyped-def]
    count = draw(st.integers(min_value=0, max_value=20))
    indices = draw(
        st.lists(
            st.integers(min_value=0, max_value=10_000),
            min_size=count,
            max_size=count,
            unique=True,
        )
    )
    rows: list[ReviewObservation] = []
    for index in indices:
        when = draw(
            st.datetimes(
                min_value=datetime(2026, 1, 1),
                max_value=datetime(2026, 12, 31),
                timezones=st.just(UTC),
            )
        )
        rows.append(
            ReviewObservation(
                card_id=draw(st.sampled_from(CARDS)),
                review_time=when,
                study_day=when.date(),
                rating=Rating.GOOD,
                state_before=draw(
                    st.sampled_from([CardState.REVIEW, CardState.NEW])
                ),
                state_after=CardState.REVIEW,
                sequence=draw(st.one_of(st.none(), st.integers(0, 50))),
                log_id=f"log-{index}",
            )
        )
    return tuple(rows)


@given(observation_sets())
def test_sort_is_canonical_idempotent_and_preserving(
    rows: tuple[ReviewObservation, ...],
) -> None:
    ordered = sort_observations(rows)
    assert list(ordered) == sorted(rows, key=canonical_observation_key)
    assert Counter(ordered) == Counter(rows)
    assert sort_observations(ordered) == ordered


@given(observation_sets())
def test_episodes_partition_the_history_and_are_reset_free(
    rows: tuple[ReviewObservation, ...],
) -> None:
    episodes = split_reset_episodes(rows)
    flat = [item for episode in episodes for item in episode.observations]
    assert Counter(flat) == Counter(rows)
    for episode in episodes:
        assert all(item.card_id == episode.card_id for item in episode.observations)
        assert all(
            item.state_before is not CardState.NEW
            for item in episode.observations[1:]
        )
        for previous, current in pairwise(episode.observations):
            if previous.sequence is not None and current.sequence is not None:
                assert current.sequence > previous.sequence

    for card_id in CARDS:
        indices = [episode.index for episode in episodes if episode.card_id == card_id]
        assert indices == list(range(len(indices)))
        assert all(
            not episode.starts_at_reset
            for episode in episodes
            if episode.card_id == card_id and episode.index == 0
        )
