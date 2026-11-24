"""FULLY_OPTIMIZED: whole-budget greedy selection, independent of due priority.

This is the first Policy-D engine: the same one-step deterministic Good gain
used for supplemented extras, but applied across the whole budget with no
mandatory regular review queue. Monte Carlo can replace it behind the same
policy id in SLICE-08.
"""

from __future__ import annotations

from ..contracts.models import ExamScenario, MemorySnapshot
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from ..ports.policy import PolicyContext
from .greedy_gain import GreedyGainConfig, GreedyGainPolicy

POLICY_ID = "fully_optimized_v1"


class FullOptimizedPolicy:
    """Greedy gain-per-attempt selection across the entire study budget."""

    policy_id = POLICY_ID

    def __init__(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        memory_model: MemoryModel,
        config: GreedyGainConfig | None = None,
        *,
        grade_model: GradeModel | None = None,
    ) -> None:
        self._greedy = GreedyGainPolicy(
            snapshot,
            scenario,
            memory_model,
            config
            if config is not None
            else GreedyGainConfig(require_positive_gain=True),
            grade_model=grade_model,
        )

    def choose(self, context: PolicyContext) -> str | None:
        return self._greedy.choose(context)
