"""Per-day candidate index for policy evaluation.

The simulator rebuilds this once per study day; policies then receive immutable
candidate tuples and a live eligibility set, avoiding a full card scan on every
decision.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime

from ..contracts.models import CardMemoryState, CardState
from ..ports.calendar import CalendarPort
from ..ports.policy import PolicyCandidate, PolicyView

_MAX_INSTANT = datetime.max.replace(tzinfo=UTC)


def _bucket(state: CardState) -> int:
    if state in (CardState.LEARNING, CardState.RELEARNING):
        return 0
    return 1


def _sort_key(candidate: PolicyCandidate) -> tuple[int, datetime, str]:
    return (
        _bucket(candidate.state),
        candidate.due_at if candidate.due_at is not None else _MAX_INSTANT,
        candidate.card_id,
    )


class CandidateIndex:
    """Reviewable candidates for one study day, ordered learning-first."""

    def __init__(
        self,
        cards: Mapping[str, CardMemoryState],
        calendar: CalendarPort,
    ) -> None:
        self._cards = cards
        self._calendar = calendar
        self._all: tuple[PolicyCandidate, ...] = ()
        self._due: tuple[PolicyCandidate, ...] = ()
        self._available: set[str] = set()

    @property
    def available(self) -> set[str]:
        """Live set of cards still eligible for an attempt today."""
        return self._available

    def begin_day(
        self,
        day: date,
        now: datetime,
        pending_ids: set[str],
    ) -> None:
        """Rebuild the index for ``day`` at the decision instant ``now``.

        NEW, pending-obligation, and already-reviewed-today cards are excluded.
        ``due`` requires the card's due study day to be today or earlier.
        """
        due: list[PolicyCandidate] = []
        all_candidates: list[PolicyCandidate] = []
        for card in self._cards.values():
            if card.state is CardState.NEW or card.card_id in pending_ids:
                continue
            if card.last_review_at is not None and card.last_review_at >= now:
                continue
            candidate = PolicyCandidate(
                card_id=card.card_id,
                state=card.state,
                due_at=card.due_at,
                last_review_at=card.last_review_at,
                step=card.step,
                weight=card.weight,
                user_priority=card.user_priority,
                card=card,
            )
            all_candidates.append(candidate)
            if card.due_at is not None and self._calendar.study_day(card.due_at) <= day:
                due.append(candidate)
        all_candidates.sort(key=_sort_key)
        due.sort(key=_sort_key)
        self._all = tuple(all_candidates)
        self._due = tuple(due)
        self._available = {candidate.card_id for candidate in all_candidates}

    def view(self, now: datetime, day: date) -> PolicyView:
        return PolicyView(
            now=now,
            study_day=day,
            due_candidates=self._due,
            all_candidates=self._all,
        )

    def remove(self, card_id: str) -> None:
        """Mark a card as no longer eligible for the rest of the day."""
        self._available.discard(card_id)
