"""The composite revision simulation: one request in, one provable result out.

``run_revision_simulation`` is the single entry point the Revision Simulator page
will call. It builds the synthetic snapshot, plans protection, compares the
strategies on paired seeds, attaches sampled card traces, and runs a backward
search when the request asks for one.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256

from ..adapters.fsrs import FsrsCalendar
from ..contracts.models import CardState
from ..contracts.policy_ids import PolicyId
from ..contracts.revision import (
    REVISION_SCHEMA_VERSION,
    RevisionAlternative,
    RevisionCardComparisonResult,
    RevisionPlan,
    RevisionPolicy,
    RevisionRecallProjection,
    RevisionRequest,
    RevisionSearchOutcome,
    RevisionSimulationResult,
)
from ..domain.objective import terminal_recall
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from ..version import __version__
from .cards import COMPARED_STRATEGIES, RevisionCardComparison, StrategyTrace
from .planner import RevisionPlanner, RevisionTrace
from .scoring import ParallelScoring
from .search import FULLY_OPTIMIZED, STRATEGY_KEYS, run_reverse_search
from .synthetic import build_synthetic_snapshot

ProgressCallback = Callable[[str, int, int], None]

_ENGINE_ID = "revision_planner"
_WARNINGS = (
    "Forecasts come from sampled simulations, not measured exam-day outcomes.",
    "Results are synthetic inputs; they are not a policy-superiority claim.",
)


def run_revision_simulation(
    request: RevisionRequest,
    *,
    workers: int,
    progress: ProgressCallback | None = None,
    memory_model: MemoryModel | None = None,
    calendar: CalendarPort | None = None,
    grade_model: GradeModel | None = None,
) -> RevisionSimulationResult:
    """Run one forward comparison or one backward search and return provenance.

    ``workers`` has no library default: the calling application owns its process
    budget and passes the count it is configured to use (``1`` means serial).
    Results are identical for every worker count.

    The models are injection seams. When omitted, the engine uses the
    authoritative FSRS-6 adapter and the documented generic profile grade model
    (ADR-0019); an application that has a fitted or calibrated model must pass it.
    """
    if not isinstance(request, RevisionRequest):
        raise TypeError("run_revision_simulation requires a RevisionRequest")
    if type(workers) is not int or workers < 1:
        raise ValueError("worker count must be a positive integer")
    if request.reverse is not None and request.reverse.goal in ("start", "frontier"):
        scenario = request.scenario
        calendar = calendar or FsrsCalendar(scenario.time_zone, scenario.day_start_hour)
        earliest = calendar.study_day(scenario.exam_at) - timedelta(
            days=max(request.reverse.days_before_exam)
        )
        if earliest < calendar.study_day(scenario.plan_start_at):
            scenario = replace(scenario, plan_start_at=calendar.day_start(earliest))
            request = replace(request, scenario=scenario)
    snapshot = build_synthetic_snapshot(
        request.collection, request.scenario, seed=request.options.seed
    )
    planner = RevisionPlanner(
        snapshot,
        request,
        memory=memory_model,
        grades=grade_model,
        calendar=calendar,
    )
    scorer = ParallelScoring(planner.scheduler, workers) if workers > 1 else nullcontext()
    with scorer:
        return _simulate(planner, progress)


def _simulate(
    planner: RevisionPlanner, progress: ProgressCallback | None
) -> RevisionSimulationResult:
    request = planner.request
    scenario = planner.scenario
    target = request.collection.preset.desired_retention
    opening = _projection(planner, scenario.plan_start_at, target)
    recall_at = request.recall_at or scenario.exam_at
    projection = (
        opening
        if recall_at == scenario.plan_start_at
        else _projection(planner, recall_at, None)
    )
    if request.reverse is not None:
        reverse = run_reverse_search(planner, request.reverse)
        return _result(planner, opening, projection, (), None, reverse, None)
    strategies, plan, cards = _forward(planner, progress)
    return _result(planner, opening, projection, strategies, plan, None, cards)


def _forward(
    planner: RevisionPlanner, progress: ProgressCallback | None
) -> tuple[
    tuple[tuple[PolicyId, RevisionAlternative], ...],
    RevisionPlan | None,
    RevisionCardComparisonResult | None,
]:
    request = planner.request
    options = request.options
    selected = {policy for policy in request.strategies}
    wants_optimizer = bool(
        selected & {PolicyId.FULLY_OPTIMIZED, PolicyId.FSRS_PLUS_OPTIMIZED}
    )
    comparison = (
        RevisionCardComparison(
            planner, options.seed, sample_per_tier=request.card_sample_per_tier
        )
        if request.card_sample_per_tier
        and set(COMPARED_STRATEGIES) <= selected
        else None
    )
    plan: RevisionPlan | None = None
    optimized_trace = None
    if wants_optimizer:
        policy_traces: dict[RevisionPolicy, StrategyTrace] = {}

        def trace_for_policy(
            policy: RevisionPolicy,
        ) -> Callable[[int], RevisionTrace] | None:
            if comparison is None:
                return None
            trace = comparison.new_trace(PolicyId.FULLY_OPTIMIZED)
            policy_traces[policy] = trace
            return trace.rollout

        def plan_progress(
            phase: str, completed: int, total: int, done: int, work_total: int
        ) -> None:
            if progress is not None:
                progress(phase, completed, total)

        plan = planner.plan(
            progress=plan_progress if progress is not None else None,
            trace_for_policy=trace_for_policy if comparison is not None else None,
        )
        if comparison is not None:
            candidate_trace = policy_traces.get(plan.adaptive.policy)
            if candidate_trace is not None:
                optimized_trace = candidate_trace

    results: list[tuple[PolicyId, RevisionAlternative]] = []
    for name, key in STRATEGY_KEYS:
        if name not in selected:
            continue
        if key == FULLY_OPTIMIZED and plan is not None:
            if comparison is not None and optimized_trace is not None:
                comparison.register(PolicyId.FULLY_OPTIMIZED, optimized_trace)
            results.append((name, plan.adaptive))
            continue
        policy = (
            plan.adaptive.policy
            if plan is not None
            else RevisionPolicy(1, options.fixed_protection_quota or 1.0)
        )
        if key != FULLY_OPTIMIZED:
            policy = replace(policy, workload_fraction=1.0)
        trace = comparison.new_trace(name) if comparison is not None else None
        alternative = planner._evaluate(
            policy,
            options.validation_rollouts,
            options.search_rollouts,
            strategy=key,
            trace_factory=trace.rollout if trace is not None else None,
        )
        if comparison is not None and trace is not None:
            comparison.register(name, trace)
        results.append((name, alternative))

    card_result = None
    if comparison is not None and len(results) == len(selected):
        by_policy = dict(results)
        regular = by_policy.get(PolicyId.REGULAR_FSRS)
        fully = by_policy.get(PolicyId.FULLY_OPTIMIZED)
        if regular is not None and fully is not None:
            card_result = comparison.result(regular, fully)
    return tuple(results), plan, card_result


def _projection(
    planner: RevisionPlanner, at: datetime, target: float | None
) -> RevisionRecallProjection:
    preset = planner.request.collection.preset
    totals = [0.0, 0.0, 0.0]
    sizes = [0, 0, 0]
    for card in planner.cards.values():
        if card.state is CardState.NEW:
            continue
        index = planner.scheduler.tiers[card.card_id] - 1
        totals[index] += terminal_recall(card, at, preset, planner.scheduler.memory)
        sizes[index] += 1
    return RevisionRecallProjection(
        at=at.isoformat(),
        expected_recalls=(totals[0], totals[1], totals[2]),
        reviewed_cards=(sizes[0], sizes[1], sizes[2]),
        scheduling_target=target,
    )


def _result(
    planner: RevisionPlanner,
    opening: RevisionRecallProjection,
    projection: RevisionRecallProjection,
    strategies: tuple[tuple[PolicyId, RevisionAlternative], ...],
    plan: RevisionPlan | None,
    reverse: RevisionSearchOutcome | None,
    cards: RevisionCardComparisonResult | None,
) -> RevisionSimulationResult:
    request = planner.request
    scheduler = planner.scheduler
    snapshot = planner.snapshot
    payload = json.dumps(request.to_dict(), sort_keys=True, separators=(",", ":"))
    run_id = sha256(
        (
            payload
            + snapshot.fingerprint()
            + str(request.options.seed)
            + scheduler.memory.engine_version
            + scheduler.grades.model_id
        ).encode("utf-8")
    ).hexdigest()[:16]
    warnings = list(_WARNINGS)
    if plan is None and reverse is None:
        warnings.append("No protection search ran; the requested strategies use a fixed policy.")
    return RevisionSimulationResult(
        run_id=f"revision-{run_id}",
        scenario_id=planner.scenario.scenario_id,
        snapshot_fingerprint=snapshot.fingerprint(),
        source_fingerprint=snapshot.source_fingerprint,
        engine_id=_ENGINE_ID,
        engine_version=__version__,
        memory_model_id=scheduler.memory.engine_id,
        memory_model_version=scheduler.memory.engine_version,
        grade_model_id=scheduler.grades.model_id,
        grade_model_version=scheduler.grades.model_version,
        seed=request.options.seed,
        study_days=planner.days,
        strategies=strategies,
        starting_recall=opening,
        no_study_projection=projection,
        plan=plan,
        reverse=reverse,
        card_comparison=cards,
        warnings=tuple(warnings),
        schema_version=REVISION_SCHEMA_VERSION,
    )
