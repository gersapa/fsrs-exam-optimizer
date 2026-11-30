"""Matched forward comparisons and bounded reverse searches.

Every candidate is a full plan evaluated on the same snapshot, so a reverse
search never relaxes dates, floors, or caps silently: a candidate either passes
its targets or reports why it does not.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta
from statistics import stdev
from typing import cast

from ..contracts.models import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    NewCardPolicy,
)
from ..contracts.policy_ids import PolicyId
from ..contracts.revision import (
    RevisionCatchUpWorkload,
    RevisionOptions,
    RevisionPolicy,
    RevisionProgress,
    RevisionReverseSearch,
    RevisionSearchOutcome,
    RevisionSearchPoint,
    RevisionSearchRequest,
    RevisionStrategyComparison,
    RevisionStrategyLift,
)
from ..domain.calendar import effective_study_days
from .planner import RevisionPlanner

NO_REVIEWS = "no_reviews"
REGULAR_FSRS = "regular_fsrs"
FSRS_PLUS_OPTIMIZED = "fsrs_plus_optimized"
FULLY_OPTIMIZED = "fully_optimized"

STRATEGY_KEYS: tuple[tuple[PolicyId, str], ...] = (
    (PolicyId.NO_REVIEWS, NO_REVIEWS),
    (PolicyId.REGULAR_FSRS, REGULAR_FSRS),
    (PolicyId.FSRS_PLUS_OPTIMIZED, FSRS_PLUS_OPTIMIZED),
    (PolicyId.FULLY_OPTIMIZED, FULLY_OPTIMIZED),
)

Memoize = Callable[
    [ExamScenario, RevisionOptions, RevisionProgress, tuple[object, ...], Callable[[], RevisionSearchPoint]],
    RevisionSearchPoint,
]
Rank = Callable[[RevisionSearchPoint], tuple[float, ...]]


def compare_revision_strategies(
    planner: RevisionPlanner,
    *,
    optimized_policy: RevisionPolicy | None = None,
) -> RevisionStrategyComparison:
    """Compare all strategies under one full-cap policy and paired seed streams."""
    policy = optimized_policy or RevisionPolicy(1, 1.0)
    if policy.workload_fraction != 1:
        raise ValueError("matched comparisons require a full-cap optimization policy")
    options = planner.options
    results = tuple(
        (
            name,
            planner._evaluate(
                policy,
                options.validation_rollouts,
                options.search_rollouts,
                strategy=key,
            ),
        )
        for name, key in STRATEGY_KEYS
    )
    lifts: list[RevisionStrategyLift] = []
    regular_forecasts = results[1][1].forecasts
    optimized_forecasts = results[3][1].forecasts
    for regular, optimized in zip(regular_forecasts, optimized_forecasts, strict=True):
        by_tier = tuple(
            new - old
            for old, new in zip(regular.recalls, optimized.recalls, strict=True)
        )
        paired = [
            sum(new) - sum(old)
            for old, new in zip(
                regular.rollout_recalls, optimized.rollout_recalls, strict=True
            )
        ]
        lifts.append(
            RevisionStrategyLift(
                regular.pattern,
                regular.extra_misses,
                by_tier,
                sum(by_tier),
                stdev(paired) if len(paired) > 1 else None,
            )
        )
    scenario = planner.scenario
    caps = tuple(
        (
            day,
            scenario.daily_attempt_caps[day]
            if scenario.daily_attempt_caps is not None
            else scenario.daily_attempt_cap,
        )
        for day in planner.days
    )
    return RevisionStrategyComparison(
        results=results,
        optimizer_lift_by_tier=lifts[0].by_tier,
        optimizer_lift=lifts[0].total,
        daily_caps=caps,
        total_cap=scenario.total_attempt_cap,
        daily_time_cap_seconds=scenario.daily_time_cap_seconds,
        total_time_cap_seconds=scenario.total_time_cap_seconds,
        lifts=tuple(lifts),
    )


def _run_search(
    values: Sequence[int | date],
    evaluate: Callable[[int | date], RevisionSearchPoint],
    max_points: int | None,
    pre_revision: str | None = None,
    *,
    rank: Rank | None = None,
    on_candidate: Callable[[int | date], None] | None = None,
) -> RevisionReverseSearch:
    if not values:
        raise ValueError("pass at least one search candidate")
    if max_points is not None and (type(max_points) is not int or max_points < 1):
        raise ValueError("max_points must be a positive integer")
    points: list[RevisionSearchPoint] = []
    for value in values[:max_points]:
        if on_candidate is not None:
            on_candidate(value)
        points.append(evaluate(value))
    passing = [point for point in points if point.passed]
    best = max(passing, key=rank) if passing and rank else next(iter(passing), None)
    status = (
        "partial"
        if len(points) < len(values)
        else "feasible"
        if best is not None
        else "no_passing_candidate"
    )
    return RevisionReverseSearch(
        tuple(values), tuple(points), best, status, pre_revision
    )


def _bounded_scenario(scenario: ExamScenario, cap: int) -> ExamScenario:
    if scenario.daily_attempt_caps is None:
        return replace(scenario, daily_attempt_cap=cap)
    return replace(
        scenario,
        daily_attempt_caps={
            day: cap if limit is None else min(cap, limit) for day, limit in scenario.daily_attempt_caps.items()
        },
    )


def _candidate(
    base: RevisionPlanner,
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    value: int | date,
    cap: int | None,
    *,
    progress: RevisionProgress | None = None,
    maximize_new_starts: bool = False,
    memoize: Memoize | None = None,
) -> RevisionSearchPoint:
    exam_day = base.calendar.study_day(scenario.exam_at)
    days_before = (exam_day - base.calendar.study_day(scenario.plan_start_at)).days
    options = replace(
        base.request.options, maximize_new_starts=maximize_new_starts
    )
    request = replace(base.request, scenario=scenario, options=options)

    def compute() -> RevisionSearchPoint:
        planner = RevisionPlanner(
            snapshot,
            request,
            progress=progress,
            memory=base.memory,
            grades=base.grades,
            calendar=base.calendar,
        )
        planner.scheduler.batch_scorer = base.scheduler.batch_scorer
        return RevisionSearchPoint(
            value, planner.plan(), len(planner.days), days_before, cap
        )

    if memoize is None:
        return compute()
    return memoize(scenario, options, progress or RevisionProgress(), ("candidate", value, cap), compute)


def _caps(values: Iterable[int]) -> tuple[int, ...]:
    candidates = tuple(values)
    if any(type(cap) is not int or cap < 0 for cap in candidates):
        raise ValueError("attempt limits must be nonnegative integers")
    return tuple(sorted(set(candidates)))


def find_revision_workload(
    planner: RevisionPlanner,
    daily_caps: Iterable[int],
    *,
    max_points: int | None = None,
    on_candidate: Callable[[int | date], None] | None = None,
    memoize: Memoize | None = None,
) -> RevisionReverseSearch:
    """Evaluate the requested daily cap grid, honoring stricter date and horizon limits."""
    return _run_search(
        _caps(daily_caps),
        lambda cap: _candidate(
            planner,
            planner.snapshot,
            _bounded_scenario(planner.scenario, cast(int, cap)),
            cast(int, cap),
            cast(int, cap),
            progress=planner.progress,
            memoize=memoize,
        ),
        max_points,
        on_candidate=on_candidate,
    )


def catch_up_revision_workload(
    planner: RevisionPlanner,
    prior_daily_cap: int | None,
    daily_caps: Iterable[int],
    *,
    max_points: int | None = None,
    on_candidate: Callable[[int | date], None] | None = None,
    memoize: Memoize | None = None,
) -> RevisionCatchUpWorkload:
    """Find remaining workload using the current snapshot and reconciled progress."""
    if prior_daily_cap is not None:
        _caps((prior_daily_cap,))
    result = find_revision_workload(
        planner,
        daily_caps,
        max_points=max_points,
        on_candidate=on_candidate,
        memoize=memoize,
    )
    additional = (
        None
        if result.best is None or prior_daily_cap is None
        else max(0, cast(int, result.best.daily_cap) - prior_daily_cap)
    )
    return RevisionCatchUpWorkload(result, prior_daily_cap, additional)


def max_revision_new_intake(
    planner: RevisionPlanner,
    new_caps: Iterable[int],
    *,
    max_points: int | None = None,
    on_candidate: Callable[[int | date], None] | None = None,
    memoize: Memoize | None = None,
) -> RevisionReverseSearch:
    """Compare permitted new-start caps, ranking passing plans by forecast starts."""
    baseline = planner.scenario.new_card_policy
    if baseline.mode == "none":
        raise ValueError("enable a new-card pool before searching new intake")
    caps = _caps(new_caps)
    if baseline.mode == "capped" and any(cap > baseline.maximum_per_day for cap in caps):
        raise ValueError("new-start search cannot exceed the existing cap")

    def evaluate(raw: int | date) -> RevisionSearchPoint:
        cap = cast(int, raw)
        days_before = (
            planner.calendar.study_day(planner.scenario.exam_at)
            - planner.calendar.study_day(planner.scenario.plan_start_at)
        ).days
        if not cap and any(planner.options.new_minimum_recalls):
            return RevisionSearchPoint(
                cap,
                None,
                len(planner.days),
                days_before,
                planner.scenario.daily_attempt_cap,
                "A zero new-start cap cannot meet the acquisition goal.",
            )
        intake = NewCardPolicy("capped", cap) if cap else NewCardPolicy("none", 0)
        scenario = replace(planner.scenario, new_card_policy=intake)
        return _candidate(
            planner,
            planner.snapshot,
            scenario,
            cap,
            scenario.daily_attempt_cap,
            progress=planner.progress,
            maximize_new_starts=True,
            memoize=memoize,
        )

    def rank(point: RevisionSearchPoint) -> tuple[float, ...]:
        return (point.expected_new_starts or 0.0, -cast(int, point.value))

    return _run_search(
        caps, evaluate, max_points, rank=rank, on_candidate=on_candidate
    )


def find_revision_start(
    planner: RevisionPlanner,
    start_dates: Iterable[date],
    daily_cap: int | None,
    *,
    pre_revision: str = "no_study",
    pre_revision_daily_cap: int | None = None,
    max_points: int | None = None,
    on_candidate: Callable[[int | date], None] | None = None,
    memoize: Memoize | None = None,
) -> RevisionReverseSearch:
    """Search dates latest first, replaying observation-to-start study independently."""
    if daily_cap is not None:
        _caps((daily_cap,))
    if planner.progress != RevisionProgress():
        raise ValueError(
            "start-date search requires a snapshot before revision and no revision progress"
        )
    if pre_revision not in ("no_study", "regular_fsrs"):
        raise ValueError("unknown pre-revision study assumption")
    if pre_revision == "regular_fsrs" and pre_revision_daily_cap is not None:
        _caps((pre_revision_daily_cap,))
    dates = tuple(start_dates)
    if any(type(day) is not date for day in dates):
        raise ValueError("revision starts must be study dates")
    ordered = tuple(sorted(set(dates), reverse=True))
    observed = planner.snapshot.created_at
    observed_day = planner.calendar.study_day(observed)
    exam_day = planner.calendar.study_day(planner.scenario.exam_at)
    if any(day < observed_day or day >= exam_day for day in ordered):
        raise ValueError("candidate dates must be between the snapshot and the exam")

    def evaluate(raw: int | date) -> RevisionSearchPoint:
        day = cast(date, raw)
        start = max(observed, planner.calendar.day_start(day))
        scenario = replace(planner.scenario, plan_start_at=start)
        if daily_cap is not None:
            scenario = _bounded_scenario(scenario, daily_cap)
        if memoize is None:
            return compute_start(day, start, scenario)
        prior_cap = pre_revision_daily_cap if pre_revision == "regular_fsrs" else None
        return memoize(
            scenario,
            planner.options,
            planner.progress,
            ("start", day, daily_cap, pre_revision, prior_cap),
            lambda: compute_start(day, start, scenario),
        )

    def compute_start(
        day: date, start: datetime, scenario: ExamScenario
    ) -> RevisionSearchPoint:
        days = effective_study_days(scenario, planner.calendar)
        calendar_days = (exam_day - day).days
        if day not in days:
            return RevisionSearchPoint(
                day, None, len(days), calendar_days, daily_cap, "The start date is a day off."
            )
        if len(days) < (planner.options.missed_days or 0):
            return RevisionSearchPoint(
                day,
                None,
                len(days),
                calendar_days,
                daily_cap,
                "Fewer study days remain than the requested missed-day allowance.",
            )
        snapshot = planner.snapshot
        if pre_revision == "regular_fsrs" and start > observed:
            previous = replace(
                planner.scenario,
                plan_start_at=observed,
                exam_at=start,
                daily_attempt_cap=pre_revision_daily_cap,
                daily_attempt_caps=(planner.scenario.daily_attempt_caps
                                    if pre_revision_daily_cap is None else None),
                total_attempt_cap=None,
                total_time_cap_seconds=None,
            )
            projected = RevisionPlanner(
                snapshot,
                replace(
                    planner.request,
                    scenario=previous,
                    options=replace(
                        planner.options,
                        missed_days=0,
                        missed_fraction=0.0,
                    ),
                ),
                memory=planner.memory,
                grades=planner.grades,
                calendar=planner.calendar,
            )
            cards: dict[str, CardMemoryState] = {}
            projected._rollout(
                RevisionPolicy(1, 1.0),
                frozenset(),
                planner.options.seed,
                strategy=REGULAR_FSRS,
                final_cards=cards,
            )
            # Copy eligible states into the original scope and retain their transition timestamps.
            snapshot = replace(
                snapshot,
                cards=tuple(cards.get(card.card_id, card) for card in snapshot.cards),
            )
        snapshot = replace(snapshot, created_at=start)
        return _candidate(planner, snapshot, scenario, day, daily_cap)

    return _run_search(
        ordered,
        evaluate,
        max_points,
        pre_revision,
        on_candidate=on_candidate,
    )


def revision_start_workload_frontier(
    planner: RevisionPlanner,
    start_dates: Iterable[date],
    daily_caps: Iterable[int],
    **search_options: object,
) -> tuple[tuple[int, RevisionReverseSearch], ...]:
    """Return the complete or partial latest-start result for each tested daily cap."""
    dates = tuple(start_dates)
    return tuple(
        (
            cap,
            find_revision_start(
                planner, dates, cap, **search_options  # type: ignore[arg-type]
            ),
        )
        for cap in _caps(daily_caps)
    )


def _rebuild(
    base: RevisionPlanner,
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    *,
    progress: RevisionProgress | None = None,
) -> RevisionPlanner:
    planner = RevisionPlanner(
        snapshot,
        replace(base.request, scenario=scenario),
        progress=progress,
        memory=base.memory,
        grades=base.grades,
        calendar=base.calendar,
    )
    planner.scheduler.batch_scorer = base.scheduler.batch_scorer
    return planner


def replay_revision_history(
    planner: RevisionPlanner,
    as_of: date,
    missed: frozenset[date],
    elapsed_days: frozenset[date],
) -> tuple[MemorySnapshot, RevisionProgress]:
    """Replay ordinary FSRS on elapsed days to reconstruct the catch-up starting point."""
    cards: dict[str, CardMemoryState] = {}
    counts: dict[str, int] = {}
    outcome = planner._rollout(
        RevisionPolicy(1, 1.0),
        missed,
        planner.options.seed,
        strategy=REGULAR_FSRS,
        final_cards=cards,
        before_day=as_of,
        final_attempt_counts=counts,
    )
    started = frozenset(
        card_id
        for card_id, card in cards.items()
        if planner.cards[card_id].state is CardState.NEW
        and card.state is not CardState.NEW
    )
    progress = RevisionProgress(
        missed=missed,
        attended=elapsed_days - missed,
        attempts_before_today=outcome.used,
        seconds_before_today=outcome.used * planner.options.attempt_seconds,
        newly_started_ids=started,
        revision_attempt_counts=tuple(sorted(counts.items())),
    )
    snapshot = replace(
        planner.snapshot,
        created_at=planner.calendar.day_start(as_of),
        cards=tuple(
            cards.get(card.card_id, card) for card in planner.snapshot.cards
        ),
    )
    return snapshot, progress


def run_reverse_search(
    planner: RevisionPlanner, request: RevisionSearchRequest
) -> RevisionSearchOutcome:
    """Dispatch one backward-planning goal against a plan-ready snapshot."""
    goal = request.goal
    if goal == "workload":
        return RevisionSearchOutcome(
            goal, search=find_revision_workload(planner, request.daily_caps)
        )
    if goal == "intake":
        return RevisionSearchOutcome(
            goal, search=max_revision_new_intake(planner, request.new_caps)
        )
    exam_day = planner.calendar.study_day(planner.scenario.exam_at)
    if goal in ("start", "frontier"):
        starts = tuple(
            exam_day - timedelta(days=offset) for offset in request.days_before_exam
        )
        prior_cap = planner.scenario.daily_attempt_cap
        if goal == "start":
            search = find_revision_start(
                planner,
                starts,
                prior_cap,
                pre_revision=request.pre_revision,
                pre_revision_daily_cap=prior_cap,
            )
            return RevisionSearchOutcome(goal, search=search)
        return RevisionSearchOutcome(
            goal,
            frontier=revision_start_workload_frontier(
                planner,
                starts,
                request.daily_caps,
                pre_revision=request.pre_revision,
                pre_revision_daily_cap=prior_cap,
            ),
        )
    if goal == "catch_up":
        as_of = request.as_of
        if as_of is None:
            raise ValueError("catch-up search requires a catch-up date")
        original_start = planner.calendar.study_day(planner.scenario.plan_start_at)
        elapsed = frozenset(day for day in planner.days if day < as_of)
        if not original_start < as_of < exam_day or not any(
            day >= as_of for day in planner.days
        ):
            raise ValueError(
                "choose a catch-up date after revision starts with study days remaining"
            )
        missed = frozenset(request.missed_dates)
        if not missed <= elapsed:
            raise ValueError(
                "missed dates must be eligible study dates before the catch-up date"
            )
        snapshot, progress = replay_revision_history(
            planner, as_of, missed, elapsed
        )
        rebuilt = _rebuild(planner, snapshot, planner.scenario, progress=progress)
        prior_cap = planner.scenario.daily_attempt_cap
        catch_up = catch_up_revision_workload(
            rebuilt, prior_cap, request.daily_caps
        )
        return RevisionSearchOutcome(goal, catch_up=catch_up)
    raise ValueError(f"unknown reverse search goal: {goal!r}")
