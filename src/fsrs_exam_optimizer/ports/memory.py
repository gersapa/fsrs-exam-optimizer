"""The authoritative-memory port.

An implementation wraps ``fsrs_core``; the core never reimplements FSRS maths
(ADR-0003, ADR-0024).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import NamedTuple, Protocol

from ..contracts.models import CardMemoryState, PresetConfig, Rating, Transition


class Elapsed(NamedTuple):
    """Elapsed whole days for one instant, in both engine conventions."""

    study_days: int
    engine_days: int


class MemoryModel(Protocol):
    """Pure transitions and retrievability for one card and preset."""

    engine_id: str
    engine_version: str

    def review(
        self,
        card: CardMemoryState,
        rating: Rating,
        at: datetime,
        preset: PresetConfig,
    ) -> Transition:
        """Apply one rating. Simulated transitions never fuzz."""

    def preview(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
    ) -> Mapping[Rating, Transition]:
        """All four rating outcomes with fuzzing forced off."""

    def retrievability(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
    ) -> float:
        """Engine state-based recall probability at ``at`` (LEARNING/RELEARNING)."""

    def retrievability_at(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
    ) -> float:
        """RSD primitive: ``R(stability, elapsed_study_days, -w[20])`` for REVIEW."""

    def elapsed(self, card: CardMemoryState, at: datetime) -> Elapsed:
        """Elapsed study and engine days, using the bound calendar."""

    def validate_preset(self, preset: PresetConfig) -> None:
        """Reject a preset the authoritative engine cannot use.

        Raises ``InvalidMemorySnapshot`` when the engine's parameter bounds or
        configuration invariants fail, so planning never proceeds on a silently
        invalid preset.
        """
