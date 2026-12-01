"""Grade-outcome model port."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol

from .memory_protocol import MemoryModel
from .models import CardMemoryState, PresetConfig, Rating


class GradeModel(Protocol):
    """State-aware probability of each rating for one attempt."""

    model_id: str
    model_version: str

    def probabilities(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
        memory_model: MemoryModel,
        previous_rating: Rating | None = None,
    ) -> Mapping[Rating, float]:
        """Return one non-negative probability per rating.

        The mapping must contain all four ratings with positive total mass; the
        simulator normalises it before sampling.
        """
