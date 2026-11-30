"""Stable public facade for the v0.1 contract.

All four policies, the greedy and bounded Monte Carlo engines, scenario
comparison, inverse workload, and rolling replanning are implemented. Requests
for capabilities that are not implemented raise :class:`UnsupportedCapability`;
they are never silently ignored.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from .adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from .adapters.grade_model import ProfileGradeModel
from .contracts.errors import InvalidScenario, UnsupportedCapability
from .contracts.models import (
    BaselineForecast,
    ExamScenario,
    MemorySnapshot,
    ScheduleResult,
)
from .contracts.orchestration import (
    AllocationResult,
    ProgressLedger,
    ScenarioComparison,
    WorkloadFrontier,
    WorkloadSearchSpace,
    WorkloadTarget,
)
from .contracts.policy import PolicyComparison, PolicyComparisonOptions
from .contracts.policy_ids import ALL_POLICIES, PolicyId
from .contracts.revision import RevisionPlan, RevisionRequest
from .evaluation import evaluate_no_extra_reviews
from .evaluation.policy_comparison import default_evaluators, run_comparison
from .optimizers import GreedyOptimizer
from .optimizers.monte_carlo import MonteCarloOptimizer
from .orchestration import (
    allocation_unsupported,
    compare_scenario_set,
    run_rolling_replan,
)
from .orchestration import (
    find_minimum_workload as _find_minimum_workload,
)
from .ports.calendar import CalendarPort
from .ports.grades import GradeModel
from .ports.memory import MemoryModel
from .ports.optimizer import OptimizationContext
from .revision.planner import RevisionPlanner
from .revision.simulation import run_revision_simulation as run_revision_simulation
from .revision.synthetic import build_synthetic_snapshot

_SUPPORTED_OPTIMIZERS = ("greedy", "monte_carlo")


def _orchestration_options(
    options: PolicyComparisonOptions | None,
) -> PolicyComparisonOptions:
    return options if options is not None else PolicyComparisonOptions(
        evaluation_rollouts=3, search_rollouts=1
    )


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
    grade_model: GradeModel | None = None,
) -> ScheduleResult:
    """Optimize one static plan for ``scenario``.

    ``memory_model`` and ``calendar`` are injection points for tests and for the
    application's existing engine instance. Both engines consume ``grade_model``;
    when omitted they use the generic profile fallback. When a custom memory
    model is supplied, pair it with the calendar it was built with.
    """
    if optimizer not in _SUPPORTED_OPTIMIZERS:
        supported = ", ".join(sorted(_SUPPORTED_OPTIMIZERS))
        raise UnsupportedCapability(
            f"optimizer {optimizer!r} is not available; supported: {supported}"
        )
    resolved_memory, resolved_calendar = _resolve_ports(
        snapshot, scenario, memory_model, calendar
    )
    resolved_grade = grade_model if grade_model is not None else ProfileGradeModel()
    if optimizer == "greedy":
        engine: GreedyOptimizer | MonteCarloOptimizer = GreedyOptimizer(
            resolved_memory, resolved_calendar, grade_model=resolved_grade
        )
    else:
        engine = MonteCarloOptimizer(
            resolved_memory,
            resolved_grade,
            resolved_calendar,
        )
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


def compare_policies(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    policies: Sequence[str | PolicyId] = ALL_POLICIES,
    *,
    options: PolicyComparisonOptions | None = None,
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
    grade_model: GradeModel | None = None,
) -> PolicyComparison:
    """Evaluate the requested policies under one snapshot and scenario.

    Policy selection is an argument rather than an ``ExamScenario`` field (D5), so
    scenario serialization and legacy run IDs are unchanged. All four policies
    share one snapshot, calendar, caps, grade model, and terminal-recall rule.
    """
    resolved_memory, resolved_calendar = _resolve_ports(
        snapshot, scenario, memory_model, calendar
    )
    resolved_grade = grade_model if grade_model is not None else ProfileGradeModel()
    evaluators = default_evaluators(
        resolved_memory, resolved_calendar, resolved_grade
    )
    return run_comparison(
        snapshot,
        scenario,
        tuple(policies),
        evaluators=evaluators,
        options=options,
    )


def compare_policies_fuzz_preview(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    policies: Sequence[str | PolicyId] = ALL_POLICIES,
    *,
    fuzz_seed: int = 0,
    options: PolicyComparisonOptions | None = None,
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
    grade_model: GradeModel | None = None,
) -> PolicyComparison:
    """Run the labeled fuzz sensitivity preview, never the primary comparison.

    Every simulated attempt draws a seedable fuzz value, so the preview is
    reproducible for the same ``fuzz_seed`` and inputs. The primary
    :func:`compare_policies` path remains unfuzzed. Requires a memory model that
    accepts ``fuzz_draw`` (``fsrs-full`` 0.4.1+); otherwise it fails with
    :class:`UnsupportedCapability`.
    """
    if fuzz_seed < 0:
        raise InvalidScenario("fuzz_seed must be non-negative")
    resolved_memory, resolved_calendar = _resolve_ports(
        snapshot, scenario, memory_model, calendar
    )
    resolved_grade = grade_model if grade_model is not None else ProfileGradeModel()
    evaluators = default_evaluators(
        resolved_memory,
        resolved_calendar,
        resolved_grade,
        fuzz_seed=fuzz_seed,
    )
    return run_comparison(
        snapshot,
        scenario,
        tuple(policies),
        evaluators=evaluators,
        options=options,
        fuzz_preview=True,
        fuzz_seed=fuzz_seed,
    )


def rolling_replan(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    progress: ProgressLedger,
    *,
    policies: Sequence[str | PolicyId] = ALL_POLICIES,
    options: PolicyComparisonOptions | None = None,
    replan_at: datetime | None = None,
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
    grade_model: GradeModel | None = None,
) -> PolicyComparison:
    """Replan only the remaining horizon after real reviews.

    The supplied snapshot must match ``progress.current_snapshot_fingerprint``;
    a mismatch raises :class:`StaleSnapshot`. Completed reviews are never
    replayed, and consumed attempts are subtracted from the remaining budget.
    ``replan_at`` is the caller's actual replan instant; it prevents actions
    from being placed before the present even when no review has occurred.
    Results keep the four-policy comparison shape and carry ledger provenance.
    """
    resolved_memory, resolved_calendar = _resolve_ports(
        snapshot, scenario, memory_model, calendar
    )
    resolved_grade = grade_model if grade_model is not None else ProfileGradeModel()
    evaluators = default_evaluators(
        resolved_memory, resolved_calendar, resolved_grade
    )
    return run_rolling_replan(
        snapshot,
        scenario,
        progress,
        evaluators=evaluators,
        policies=policies,
        options=_orchestration_options(options),
        calendar=resolved_calendar,
        replan_at=replan_at,
    )


def compare_scenarios(
    snapshot: MemorySnapshot,
    scenarios: Sequence[ExamScenario],
    *,
    policies: Sequence[str | PolicyId] = ALL_POLICIES,
    options: PolicyComparisonOptions | None = None,
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
    grade_model: GradeModel | None = None,
) -> ScenarioComparison:
    """Compare the requested policies across scenarios sharing one snapshot."""
    if not scenarios:
        raise InvalidScenario("at least one scenario is required")
    resolved_memory, resolved_calendar = _resolve_ports(
        snapshot, scenarios[0], memory_model, calendar
    )
    resolved_grade = grade_model if grade_model is not None else ProfileGradeModel()
    evaluators = default_evaluators(
        resolved_memory, resolved_calendar, resolved_grade
    )
    return compare_scenario_set(
        snapshot,
        scenarios,
        evaluators=evaluators,
        policies=policies,
        options=_orchestration_options(options),
    )


def find_minimum_workload(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    target: WorkloadTarget,
    search_space: WorkloadSearchSpace,
    *,
    options: PolicyComparisonOptions | None = None,
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
    grade_model: GradeModel | None = None,
) -> WorkloadFrontier:
    """Search the daily-attempt grid for the smallest evaluated feasible cap."""
    resolved_memory, resolved_calendar = _resolve_ports(
        snapshot, scenario, memory_model, calendar
    )
    resolved_grade = grade_model if grade_model is not None else ProfileGradeModel()
    evaluators = default_evaluators(
        resolved_memory, resolved_calendar, resolved_grade
    )
    return _find_minimum_workload(
        snapshot,
        scenario,
        target,
        search_space,
        evaluators=evaluators,
        options=_orchestration_options(options),
        calendar=resolved_calendar,
    )


def optimize_new_card_allocation(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    candidate_pool: object | None = None,
    *,
    options: PolicyComparisonOptions | None = None,
) -> AllocationResult:
    """Return a typed unsupported result until a pool and learning model exist."""
    return allocation_unsupported(candidate_pool_present=candidate_pool is not None)


def plan_revision(
    request: RevisionRequest,
    *,
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
    grade_model: GradeModel | None = None,
) -> RevisionPlan:
    """Plan tier protection for a synthetic revision request without running comparisons."""
    if not isinstance(request, RevisionRequest):
        raise InvalidScenario("plan_revision requires a RevisionRequest")
    snapshot = build_synthetic_snapshot(
        request.collection, request.scenario, seed=request.options.seed
    )
    resolved_calendar = calendar or FsrsCalendar(
        request.scenario.time_zone, request.scenario.day_start_hour
    )
    resolved_memory = memory_model
    if resolved_memory is None:
        fsrs_calendar = (
            resolved_calendar
            if isinstance(resolved_calendar, FsrsCalendar)
            else FsrsCalendar(
                request.scenario.time_zone, request.scenario.day_start_hour
            )
        )
        resolved_memory = FsrsMemoryModel(fsrs_calendar, snapshot.subject_id)
    planner = RevisionPlanner(
        snapshot,
        request,
        memory=resolved_memory,
        grades=grade_model or ProfileGradeModel(),
        calendar=resolved_calendar,
    )
    return planner.plan()
