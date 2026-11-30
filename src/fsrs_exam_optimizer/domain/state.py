"""Pure state application shared by planning and simulation."""

from __future__ import annotations

from datetime import datetime

from ..contracts.models import CardMemoryState, Transition


def card_after(
    card: CardMemoryState,
    at: datetime,
    transition: Transition,
    *,
    lapses: int | None = None,
    suspended: bool = False,
    buried: bool = False,
) -> CardMemoryState:
    """The card state immediately after one simulated rating."""
    return CardMemoryState(
        card_id=card.card_id,
        preset_id=card.preset_id,
        state=transition.state_after,
        created_at=card.created_at,
        deck_id=card.deck_id,
        tags=card.tags,
        step=transition.step_after,
        stability=transition.stability_after,
        difficulty=transition.difficulty_after,
        due_at=transition.due_at,
        last_review_at=at,
        last_rating=transition.rating,
        reps=card.reps + 1,
        lapses=card.lapses if lapses is None else lapses,
        retention_override=card.retention_override,
        weight=card.weight,
        user_priority=card.user_priority,
        suspended=suspended,
        buried=buried,
    )
