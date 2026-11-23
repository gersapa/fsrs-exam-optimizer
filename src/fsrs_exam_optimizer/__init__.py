"""Standalone exam-oriented FSRS scheduling optimizer.

The public facade is :func:`optimize_schedule` and :func:`no_extra_reviews`.
The library owns neutral contracts, the objective, and policy search; it never
imports the application, an ORM, or ``exam_revision``.
"""

from .api import no_extra_reviews, optimize_schedule
from .contracts import (
    SCHEMA_VERSION,
    BaselineForecast,
    CardMemoryState,
    CardState,
    DailyPlan,
    ExamOptimizerError,
    ExamScenario,
    InfeasibleTarget,
    InsufficientBehaviorData,
    InvalidMemorySnapshot,
    InvalidScenario,
    MemorySnapshot,
    NewCardPolicy,
    Objective,
    OptimizationBudgetExceeded,
    OptimizerOptions,
    PlannedAction,
    Predictions,
    PresetConfig,
    Rating,
    Replanning,
    ScheduleResult,
    ScheduleStatus,
    Scope,
    SimulationResult,
    StaleSnapshot,
    Transition,
    UnsupportedCapability,
)
from .version import __version__

__all__ = [
    "SCHEMA_VERSION",
    "BaselineForecast",
    "CardMemoryState",
    "CardState",
    "DailyPlan",
    "ExamOptimizerError",
    "ExamScenario",
    "InfeasibleTarget",
    "InsufficientBehaviorData",
    "InvalidMemorySnapshot",
    "InvalidScenario",
    "MemorySnapshot",
    "NewCardPolicy",
    "Objective",
    "OptimizationBudgetExceeded",
    "OptimizerOptions",
    "PlannedAction",
    "Predictions",
    "PresetConfig",
    "Rating",
    "Replanning",
    "ScheduleResult",
    "ScheduleStatus",
    "Scope",
    "SimulationResult",
    "StaleSnapshot",
    "Transition",
    "UnsupportedCapability",
    "__version__",
    "no_extra_reviews",
    "optimize_schedule",
]
