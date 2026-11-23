"""Canonical observation ordering and reset-episode segmentation (F-10).

The application's review logs are ordered by ``(review_time, sequence, log_id)``.
``sequence`` is not guaranteed to be monotonic or unique across a reset (F-01),
so calibration must never assume that the raw log order is chronological or
that adjacent rows belong to one learning episode.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from ..contracts.behavior import ObservationEpisode, ReviewObservation
from ..contracts.errors import InvalidScenario
from ..contracts.models import CardState

ObservationKey = tuple[datetime, bool, int, bool, str, str, int, object]


def canonical_observation_key(observation: ReviewObservation) -> ObservationKey:
    """The F-10 order: review time, sequence, log id, then deterministic ties.

    Missing ``sequence``/``log_id`` values sort after present ones at the same
    instant. ``card_id`` and ``rating`` are final tie-breakers so ordering is
    total and reproducible even for legacy rows that omit both columns.
    """
    return (
        observation.review_time,
        observation.sequence is None,
        observation.sequence if observation.sequence is not None else -1,
        observation.log_id is None,
        observation.log_id or "",
        observation.card_id,
        int(observation.rating),
        observation.study_day,
    )


def sort_observations(
    observations: Iterable[ReviewObservation],
) -> tuple[ReviewObservation, ...]:
    """Return observations in the canonical F-10 order.

    A duplicate non-null ``log_id`` is rejected: the same persisted review must
    never be counted twice.
    """
    items = tuple(observations)
    seen: set[str] = set()
    for item in items:
        if item.log_id is None:
            continue
        if item.log_id in seen:
            raise InvalidScenario(f"duplicate log_id: {item.log_id!r}")
        seen.add(item.log_id)
    return tuple(sorted(items, key=canonical_observation_key))


def split_reset_episodes(
    observations: Iterable[ReviewObservation],
) -> tuple[ObservationEpisode, ...]:
    """Group observations into per-card, reset-free episodes.

    A boundary is an observation after the first one whose ``state_before`` is
    ``NEW`` (a reintroduction) or whose ``sequence`` is not strictly increasing
    (a reset restarts it). The first observation of a card starts its initial
    episode and is not treated as a reset.
    """
    ordered = sort_observations(observations)
    by_card: dict[str, list[ReviewObservation]] = {}
    for item in ordered:
        by_card.setdefault(item.card_id, []).append(item)

    episodes: list[ObservationEpisode] = []
    for card_id, rows in by_card.items():
        current: list[ReviewObservation] = []
        index = 0
        previous_sequence: int | None = None
        for row in rows:
            boundary = False
            if current:
                if row.state_before is CardState.NEW:
                    boundary = True
                elif (
                    row.sequence is not None
                    and previous_sequence is not None
                    and row.sequence <= previous_sequence
                ):
                    boundary = True
            if boundary:
                episodes.append(
                    ObservationEpisode(
                        card_id=card_id,
                        index=index,
                        observations=tuple(current),
                        starts_at_reset=index > 0,
                    )
                )
                index += 1
                previous_sequence = None
                current = []
            current.append(row)
            if row.sequence is not None:
                previous_sequence = row.sequence
        if current:
            episodes.append(
                ObservationEpisode(
                    card_id=card_id,
                    index=index,
                    observations=tuple(current),
                    starts_at_reset=index > 0,
                )
            )
    return tuple(episodes)


def has_reset_boundary(observations: Iterable[ReviewObservation]) -> bool:
    """True when any card history contains a detected reset episode."""
    return any(
        episode.starts_at_reset for episode in split_reset_episodes(observations)
    )


def reset_episode_count(observations: Iterable[ReviewObservation]) -> int:
    """Number of post-reset episodes across all cards."""
    return sum(
        1
        for episode in split_reset_episodes(observations)
        if episode.starts_at_reset
    )


__all__ = [
    "ObservationKey",
    "canonical_observation_key",
    "has_reset_boundary",
    "reset_episode_count",
    "sort_observations",
    "split_reset_episodes",
]
