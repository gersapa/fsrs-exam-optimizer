"""FSRS plus optimized reviews: mandatory regular reviews first.

Policy C delegates selection to ``REGULAR_FSRS``. Only when no due card remains
does it offer a positive-gain optimizer extra from residual capacity. The
default form never reserves or displaces mandatory regular reviews.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..contracts.errors import UnsupportedCapability
from ..contracts.models import ExamScenario, MemorySnapshot
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from ..ports.policy import PolicyContext
from .greedy_gain import GreedyGainConfig, GreedyGainPolicy
from .regular_fsrs import RegularFsrsPolicy

POLICY_ID = "fsrs_plus_optimized_v1"


@dataclass(frozen=True, slots=True)
class FsrsPlusConfig:
    """C's default behavior uses residual capacity only, without reservation."""

    extras_enabled: bool = True
    reserve_attempts: int = 0
    reserve_fraction: float = 0.0

    def __post_init__(self) -> None:
        if self.reserve_attempts < 0:
            raise UnsupportedCapability("reserve_attempts must be non-negative")
        if not 0.0 <= self.reserve_fraction <= 1.0:
            raise UnsupportedCapability("reserve_fraction must be between 0 and 1")
        if self.reserve_attempts or self.reserve_fraction:
            raise UnsupportedCapability(
                "capacity reservation would displace mandatory regular reviews; "
                "it requires a separately named policy variant and an ADR"
            )


class FsrsPlusOptimizedPolicy:
    """Regular FSRS first, then positive-gain extras from residual capacity."""

    policy_id = POLICY_ID

    def __init__(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        memory_model: MemoryModel,
        config: FsrsPlusConfig | None = None,
        *,
        grade_model: GradeModel | None = None,
    ) -> None:
        self._config = config if config is not None else FsrsPlusConfig()
        self._regular = RegularFsrsPolicy()
        self._greedy = GreedyGainPolicy(
            snapshot,
            scenario,
            memory_model,
            GreedyGainConfig(require_positive_gain=True),
            grade_model=grade_model,
        )

    def choose(self, context: PolicyContext) -> str | None:
        mandatory = self._regular.choose(context)
        if mandatory is not None:
            return mandatory
        if not self._config.extras_enabled:
            return None
        return self._greedy.choose(context)
