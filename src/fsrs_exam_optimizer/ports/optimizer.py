"""The interchangeable scheduling-optimizer port."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..contracts.models import ExamScenario, MemorySnapshot, ScheduleResult


@dataclass(frozen=True, slots=True)
class OptimizationContext:
    """Immutable inputs handed to any engine."""

    snapshot: MemorySnapshot
    scenario: ExamScenario


class ScheduleOptimizer(Protocol):
    """Any engine returning the same ``ScheduleResult`` semantics."""

    engine_id: str
    engine_version: str

    def optimize(self, context: OptimizationContext) -> ScheduleResult:
        """Return a plan or raise a typed error; never a silent empty success."""
