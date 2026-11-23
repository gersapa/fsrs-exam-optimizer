"""Published compute profiles for batch and interactive callers (ADR-0018).

These are **starting points**, not service-level objectives. They encode the
already-implemented work-unit and wall-clock guards with conservative rollout
counts; tune them from measured envelopes on your hardware.

- ``BATCH_COMPUTE_PROFILE`` mirrors the GATE-1B shape: five paired evaluation
  rollouts, no wall-clock guard, deterministic for a fixed seed.
- ``INTERACTIVE_COMPUTE_PROFILE`` uses one rollout and caps each rollout at 500
  simulated attempts (one default study day) with a 30-second comparison guard.
  A hit produces a labeled partial result, never a full-search claim.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .contracts.models import OptimizerOptions
from .contracts.policy import PairingMethod, PolicyComparisonOptions

ProfileName = Literal["batch", "interactive"]


@dataclass(frozen=True, slots=True)
class ComputeProfile:
    """One named set of rollout, work-unit, and wall-clock settings."""

    name: ProfileName
    evaluation_rollouts: int
    search_rollouts: int
    work_unit_budget: int | None
    deadline_seconds: float | None
    description: str

    def __post_init__(self) -> None:
        if self.name not in ("batch", "interactive"):
            raise ValueError(f"unknown compute profile: {self.name!r}")
        if self.evaluation_rollouts < 1 or self.search_rollouts < 1:
            raise ValueError("profile rollout counts must be at least one")
        if self.work_unit_budget is not None and self.work_unit_budget < 1:
            raise ValueError("profile work_unit_budget must be at least one")
        if self.deadline_seconds is not None and self.deadline_seconds <= 0:
            raise ValueError("profile deadline_seconds must be positive")

    def comparison_options(
        self,
        *,
        evaluation_seed: int = 0,
        search_seed: int | None = None,
        pairing: PairingMethod = "paired_index",
    ) -> PolicyComparisonOptions:
        """Comparison options carrying this profile's compute ceilings."""
        return PolicyComparisonOptions(
            evaluation_rollouts=self.evaluation_rollouts,
            search_rollouts=self.search_rollouts,
            search_seed=search_seed,
            evaluation_seed=evaluation_seed,
            pairing=pairing,
            work_unit_budget=self.work_unit_budget,
            deadline_seconds=self.deadline_seconds,
        )

    def optimizer_options(
        self,
        *,
        seed: int | None = None,
        search_seed: int | None = None,
        evaluation_seed: int | None = None,
    ) -> OptimizerOptions:
        """``optimize_schedule`` options carrying this profile's ceilings."""
        return OptimizerOptions(
            seed=seed,
            search_rollouts=self.search_rollouts,
            evaluation_rollouts=self.evaluation_rollouts,
            search_seed=search_seed,
            evaluation_seed=evaluation_seed,
            work_unit_budget=self.work_unit_budget,
            deadline_seconds=self.deadline_seconds,
        )


BATCH_COMPUTE_PROFILE = ComputeProfile(
    name="batch",
    evaluation_rollouts=5,
    search_rollouts=1,
    work_unit_budget=None,
    deadline_seconds=None,
    description=(
        "GATE-1B-shaped batch profile: five paired evaluation rollouts, no "
        "wall-clock guard, reproducible for a fixed seed. Starting point, not an SLO."
    ),
)

INTERACTIVE_COMPUTE_PROFILE = ComputeProfile(
    name="interactive",
    evaluation_rollouts=1,
    search_rollouts=1,
    work_unit_budget=500,
    deadline_seconds=30.0,
    description=(
        "Small interactive profile: one rollout, 500 simulated attempts per "
        "rollout (one default study day), 30-second comparison guard. A hit yields "
        "a labeled partial result. Starting point, not an SLO."
    ),
)

__all__ = [
    "BATCH_COMPUTE_PROFILE",
    "INTERACTIVE_COMPUTE_PROFILE",
    "ComputeProfile",
    "ProfileName",
]
