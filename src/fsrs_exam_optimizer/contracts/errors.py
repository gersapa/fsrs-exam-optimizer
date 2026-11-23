"""Typed errors raised by the public API.

Errors are part of the versioned contract: engines and orchestration must raise
these types instead of leaking ``fsrs_core`` or storage exceptions.
"""

from __future__ import annotations


class ExamOptimizerError(Exception):
    """Base class for every optimizer error."""


class InvalidScenario(ExamOptimizerError, ValueError):
    """The scenario violates a documented invariant."""


class InvalidMemorySnapshot(ExamOptimizerError, ValueError):
    """The snapshot violates a documented invariant or references are missing."""


class InsufficientBehaviorData(ExamOptimizerError):
    """A requested personalized model has too little usable history."""


class UnsupportedCapability(ExamOptimizerError):
    """The engine cannot honor a requested capability; it was not ignored."""


class StaleSnapshot(ExamOptimizerError):
    """The snapshot changed between planning and applying a plan."""


class InfeasibleTarget(ExamOptimizerError):
    """An inverse-workload target cannot be reached within the given bounds."""


class OptimizationBudgetExceeded(ExamOptimizerError):
    """A bounded search stopped early; any result is partial."""
