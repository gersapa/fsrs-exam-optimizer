"""Policy port: the action proposer driven by the event simulator."""

from __future__ import annotations

from collections.abc import Set
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from ..contracts.models import CardMemoryState, CardState


@dataclass(frozen=True, slots=True)
class PolicyCandidate:
    """One card the policy may consider at the current decision instant.

    ``card`` is the full neutral state for scoring policies; the individual
    metadata fields remain available for lightweight selectors.
    """

    card_id: str
    state: CardState
    due_at: datetime | None
    last_review_at: datetime | None
    step: int | None
    weight: float | None
    user_priority: int | None
    card: CardMemoryState | None = None


@dataclass(frozen=True, slots=True)
class PolicyView:
    """Pre-indexed candidate lists for one decision day.

    ``due_candidates`` contains cards whose due study day is today or earlier,
    ordered learning/relearning first, then review by due and card id.
    ``all_candidates`` contains every currently reviewable card in the same
    state/due order. Both are snapshots; exclude a card with
    ``PolicyContext.eligible_card_ids`` after it is reviewed.
    """

    now: datetime
    study_day: date
    due_candidates: tuple[PolicyCandidate, ...]
    all_candidates: tuple[PolicyCandidate, ...]


@dataclass(frozen=True, slots=True)
class PolicyContext:
    """What a policy may consider at one decision instant.

    ``remaining_*`` is ``None`` when the corresponding cap is absent.
    ``eligible_card_ids`` is the live set of cards that may be attempted now;
    the simulator removes a card after it is reviewed.
    """

    now: datetime
    study_day: date
    eligible_card_ids: Set[str]
    remaining_today: int | None
    remaining_total: int | None
    view: PolicyView


class Policy(Protocol):
    """Choose the next card to review, or ``None`` to stop for now."""

    policy_id: str

    def choose(self, context: PolicyContext) -> str | None:
        """Return an eligible card id or ``None``."""
