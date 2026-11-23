"""The terminal objective: expected recalled cards at the exam instant."""

from __future__ import annotations

from datetime import datetime

from ..contracts.models import CardMemoryState, CardState, ExamScenario, PresetConfig
from ..ports.memory import MemoryModel


def terminal_recall(
    card: CardMemoryState,
    at: datetime,
    preset: PresetConfig,
    memory_model: MemoryModel,
) -> float:
    """Return the ADR-0026 terminal recall for one card.

    ``REVIEW`` uses the RSD primitive from the present state with no intervening
    reviews. ``LEARNING``/``RELEARNING`` use the engine retrievability from
    their simulated S/D. ``NEW`` contributes exactly ``0.0``; its count is
    reported separately, never treated as missing data.
    """
    if card.state is CardState.NEW:
        return 0.0
    if card.state is CardState.REVIEW:
        return memory_model.retrievability_at(card, at, preset)
    return memory_model.retrievability(card, at, preset)


def card_weight(card: CardMemoryState, scenario: ExamScenario) -> float:
    """The objective weight; zero means outside the objective."""
    if card.weight is None:
        return scenario.objective.default_card_weight
    return card.weight
