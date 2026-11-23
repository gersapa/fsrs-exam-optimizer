"""Snapshot scope selection."""

from __future__ import annotations

from ..contracts.models import CardMemoryState, ExamScenario, MemorySnapshot


def eligible_cards(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
) -> tuple[CardMemoryState, ...]:
    """Cards in scope, in stable ``card_id`` order.

    Suspended and buried cards are excluded unless the scope flag turns that
    exclusion off. Include sets are disjunctives; exclude sets always win.
    """
    scope = scenario.scope
    include_decks = set(scope.include_decks)
    include_tags = set(scope.include_tags)
    include_ids = set(scope.include_card_ids)
    exclude_decks = set(scope.exclude_decks)
    exclude_tags = set(scope.exclude_tags)
    exclude_ids = set(scope.exclude_card_ids)

    selected: list[CardMemoryState] = []
    for card in sorted(snapshot.cards, key=lambda item: item.card_id):
        if scope.exclude_suspended and card.suspended:
            continue
        if scope.exclude_buried and card.buried:
            continue
        if card.card_id in exclude_ids:
            continue
        if card.deck_id is not None and card.deck_id in exclude_decks:
            continue
        tags = set(card.tags)
        if tags & exclude_tags:
            continue
        if include_ids and card.card_id not in include_ids:
            continue
        if include_decks and (card.deck_id is None or card.deck_id not in include_decks):
            continue
        if include_tags and not (tags & include_tags):
            continue
        selected.append(card)
    return tuple(selected)
