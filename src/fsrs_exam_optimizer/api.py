"""Stable public facade for the v0.1 contract.

Only the greedy baseline and the no-extra-review evaluator exist in SLICE-01.
Requests for capabilities that are not implemented raise
:class:`UnsupportedCapability`; they are never silently ignored.
"""

from __future__ import annotations

from .adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from .contracts.errors import UnsupportedCapability
from .contracts.models import (
    BaselineForecast,
    ExamScenario,
    MemorySnapshot,
    ScheduleResult,
)
from .evaluation import evaluate_no_extra_reviews
from .optimizers import GreedyOptimizer
from .ports.calendar import CalendarPort
from .ports.memory import MemoryModel
from .ports.optimizer import OptimizationContext

_SUPPORTED_OPTIMIZERS = {"greedy": GreedyOptimizer}


def _resolve_ports(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    memory_model: MemoryModel | None,
    calendar: CalendarPort | None,
) -> tuple[MemoryModel, CalendarPort]:
    fsrs_calendar = FsrsCalendar(scenario.time_zone, scenario.day_start_hour)
    resolved_calendar: CalendarPort = calendar if calendar is not None else fsrs_calendar
    resolved_memory = (
        memory_model
        if memory_model is not None
        else FsrsMemoryModel(fsrs_calendar, snapshot.subject_id)
    )
    for preset in snapshot.presets.values():
        resolved_memory.validate_preset(preset)
    return resolved_memory, resolved_calendar


def optimize_schedule(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    *,
    optimizer: str = "greedy",
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
) -> ScheduleResult:
    """Optimize one static plan for ``scenario``.

    ``memory_model`` and ``calendar`` are injection points for tests and for the
    application's existing engine instance. When a custom memory model is
    supplied, pair it with the calendar it was built with.
    """
    engine_class = _SUPPORTED_OPTIMIZERS.get(optimizer)
    if engine_class is None:
        supported = ", ".join(sorted(_SUPPORTED_OPTIMIZERS))
        raise UnsupportedCapability(
            f"optimizer {optimizer!r} is not available; supported: {supported}"
        )
    resolved_memory, resolved_calendar = _resolve_ports(
        snapshot, scenario, memory_model, calendar
    )
    engine = engine_class(resolved_memory, resolved_calendar)
    return engine.optimize(OptimizationContext(snapshot=snapshot, scenario=scenario))


def no_extra_reviews(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    *,
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
) -> BaselineForecast:
    """Project every card in scope to the exam instant with no reviews."""
    resolved_memory, _ = _resolve_ports(snapshot, scenario, memory_model, calendar)
    return evaluate_no_extra_reviews(snapshot, scenario, resolved_memory)
