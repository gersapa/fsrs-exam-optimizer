"""Matched forward comparisons and bounded reverse searches."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from math import ceil
from statistics import mean, stdev

from .models import CardState, NewCardPolicy
from .orchestrator import Alternative, Plan, Policy, RevisionPlanner, review_instant
from .study_calendar import effective_study_days

NO_REVIEWS = "no_reviews"
REGULAR_FSRS = "regular_fsrs"
FSRS_PLUS_OPTIMIZED = "fsrs_plus_optimized"
FULLY_OPTIMIZED = "fully_optimized"


@dataclass(frozen=True)
class StrategyLift:
    pattern: str
    extra_misses: int
    by_tier: tuple[float, ...]
    total: float
    paired_sd: float | None


@dataclass(frozen=True)
class StrategyComparison:
    results: tuple[tuple[str, Alternative], ...]
    optimizer_lift_by_tier: tuple[float, ...]
    optimizer_lift: float
    daily_caps: tuple[tuple[date, int], ...]
    total_cap: int | None
    daily_time_cap_seconds: int | None
    total_time_cap_seconds: int | None
    lifts: tuple[StrategyLift, ...]


def compare_strategies(planner, *, optimized_policy=None):
    """Compare all strategies using one selected full-cap policy and paired seed streams."""
    policy = optimized_policy or Policy(1, 1.)
    if policy.workload_fraction != 1:
        raise ValueError("matched comparisons require a full-cap optimization policy")
    options = planner.options
    results = tuple((strategy, planner._evaluate(
        policy, options.validation_rollouts, options.search_rollouts, strategy=strategy,
    )) for strategy in (NO_REVIEWS, REGULAR_FSRS, FSRS_PLUS_OPTIMIZED, FULLY_OPTIMIZED))
    lifts = []
    for regular, optimized in zip(results[1][1].forecasts, results[3][1].forecasts, strict=False):
        by_tier = tuple(new - old for old, new in zip(regular.recalls, optimized.recalls, strict=False))
        paired = [sum(new) - sum(old)
                  for old, new in zip(regular.rollout_recalls, optimized.rollout_recalls, strict=False)]
        lifts.append(StrategyLift(regular.pattern, regular.extra_misses, by_tier, sum(by_tier),
                                  stdev(paired) if len(paired) > 1 else None))
    scenario = planner.scenario
    caps = tuple((day, scenario.daily_attempt_caps[day] if scenario.daily_attempt_caps is not None
                  else scenario.daily_attempt_cap) for day in planner.days)
    return StrategyComparison(results, lifts[0].by_tier, lifts[0].total, caps,
                              scenario.total_attempt_cap, scenario.daily_time_cap_seconds,
                              scenario.total_time_cap_seconds, tuple(lifts))


@dataclass(frozen=True)
class SearchPoint:
    value: int | date
    plan: Plan | None
    usable_days: int
    calendar_days_before_exam: int
    daily_cap: int | None
    unavailable_reason: str | None = None
    minimum_joint_success: float = 1.

    @property
    def passed(self):
        if self.plan is None or not self.plan.adaptive.passed_validation:
            return False
        return all(
            forecast.joint_success_with_c_target is None
            or forecast.joint_success_with_c_target >= self.minimum_joint_success
            for forecast in self.plan.adaptive.forecasts
        )

    @property
    def expected_attempts_per_day(self):
        if not self.plan or not self.usable_days:
            return None
        return self.plan.adaptive.forecasts[0].attempts / self.usable_days

    @property
    def expected_new_starts(self):
        if not self.plan:
            return None
        return sum(tier.new.cards for tier in self.plan.adaptive.forecasts[0].tiers)


@dataclass(frozen=True)
class ReverseSearch:
    requested: tuple[int | date, ...] | range
    points: tuple[SearchPoint, ...]
    best: SearchPoint | None
    status: str
    pre_revision: str | None = None


def _run_search(values, evaluate, max_points, pre_revision=None, *, rank=None, on_candidate=None):
    if not values:
        raise ValueError("pass at least one search candidate")
    if max_points is not None and (type(max_points) is not int or max_points < 1):
        raise ValueError("max_points must be a positive integer")
    points = []
    for value in values[:max_points]:
        if on_candidate is not None:
            on_candidate(value)
        points.append(evaluate(value))
    passing = [point for point in points if point.passed]
    best = max(passing, key=rank) if passing and rank else next(iter(passing), None)
    status = ("partial" if len(points) < len(values) else
              "feasible" if best is not None else "no_passing_candidate")
    return ReverseSearch(values, tuple(points), best, status, pre_revision)


def _bounded_scenario(scenario, cap, date_overrides=None):
    if date_overrides:
        if scenario.daily_attempt_caps is None:
            raise ValueError("date overrides require per-date attempt caps")
        return replace(scenario, daily_attempt_caps={
            day: date_overrides.get(day, cap) for day in scenario.daily_attempt_caps
        })
    if scenario.daily_attempt_caps is None:
        return replace(scenario, daily_attempt_cap=cap)
    return replace(scenario, daily_attempt_caps={
        day: cap if limit is None else min(cap, limit) for day, limit in scenario.daily_attempt_caps.items()
    })


def _candidate(base, snapshot, scenario, value, cap, *, progress=None, memoize=None):
    exam_day = base.calendar.study_day(scenario.exam_at)
    days_before = (exam_day - base.calendar.study_day(scenario.plan_start_at)).days
    # Reverse searches keep the caller's scheduling options. A configured Tier C
    # target is an acceptance threshold in SearchPoint.passed, not a protection.
    options = base.options
    def compute():
        planner = RevisionPlanner(snapshot, scenario, options, progress=progress,
                                  memory=base.scheduler.memory, grades=base.scheduler.grades)
        planner.scheduler.batch_scorer = base.scheduler.batch_scorer
        return SearchPoint(value, planner.plan(), len(planner.days), days_before, cap,
                           minimum_joint_success=options.minimum_joint_success)

    return (compute() if memoize is None else
            memoize(scenario, options, progress, ("candidate", value, cap), compute))

def _caps(values):
    values = tuple(values)
    if any(type(cap) is not int or cap < 0 for cap in values):
        raise ValueError("attempt limits must be nonnegative integers")
    return tuple(sorted(set(values)))


def find_daily_workload(planner, daily_caps, *, max_points=None, on_candidate=None, memoize=None,
                        date_overrides=None):
    """Evaluate the requested daily cap grid, honoring stricter date and horizon limits."""
    return _run_search(_caps(daily_caps), lambda cap: _candidate(
        planner, planner.snapshot, _bounded_scenario(planner.scenario, cap, date_overrides),
        cap, cap, progress=planner.progress, memoize=memoize,
    ), max_points, on_candidate=on_candidate)


def scan_daily_workload(planner, caps, *, on_candidate=None, memoize=None, date_overrides=None):
    """Validate consecutive caps in ascending order until the minimum is found."""
    points = []
    best = None
    for cap in caps:
        if on_candidate is not None:
            on_candidate(cap)
        scenario = _bounded_scenario(planner.scenario, cap, date_overrides)
        point = _candidate(planner, planner.snapshot, scenario,
                           cap, cap, progress=planner.progress, memoize=memoize)
        points.append(point)
        if point.passed:
            best = point
            break
    return ReverseSearch(tuple(point.value for point in points), tuple(points), best,
                         "feasible" if best is not None else "no_passing_candidate")


AUTOMATIC_WORKLOAD_CHECKS = 8


def workload_ceiling(planner, *, date_overrides=None):
    """Bound the automatic search using the calendar and workload limits."""
    scenario = planner.scenario
    progress = planner.progress
    remaining = None if scenario.total_attempt_cap is None else max(
        0, scenario.total_attempt_cap - progress.attempts_before_today - progress.attempts_today,
    )
    limits = []
    for day in planner.days:
        if date_overrides and day in date_overrides:
            continue
        start = max(planner.current_at, review_instant(scenario, planner.calendar, day))
        end = min(scenario.exam_at, planner.calendar.day_start(day + timedelta(days=1)))
        seconds = max(0, (end - start).total_seconds())
        if scenario.daily_time_cap_seconds is not None:
            seconds = min(seconds, scenario.daily_time_cap_seconds)
        limit = int(seconds // planner.options.attempt_seconds)
        fraction = .25 if planner.options.mode == "protect_ab" else 1.
        quota = planner.options.fixed_protection_quota
        if quota:
            fraction = min(fraction, quota)
        limit = ceil(limit / fraction)
        if not date_overrides and scenario.daily_attempt_caps is not None and scenario.daily_attempt_caps.get(day) is not None:
            limit = min(limit, scenario.daily_attempt_caps[day])
        if remaining is not None:
            limit = min(limit, ceil(remaining / fraction))
        limits.append(limit)
    return max(limits, default=0)


def estimate_daily_workload(planner):
    """Size the protected recall shortfall from sampled FSRS gains per attempt."""
    scheduler = planner.scheduler
    existing, *_ = scheduler.cohort_totals(planner.cards)
    days = planner.days[:max(0, len(planner.days) - planner.remaining)]
    if not days:
        return 0
    samples = sorted({days[i * (len(days) - 1) // 4] for i in range(5)})
    windows = [(max(planner.current_at, review_instant(planner.scenario, planner.calendar, day)),
                min(planner.scenario.exam_at, planner.calendar.day_start(day + timedelta(days=1))))
               for day in samples]
    targets = dict(planner.floors)
    if planner.targets[2] is not None and planner.existing_sizes[2]:
        targets[3] = planner.targets[2] * planner.existing_sizes[2]
    by_tier = {tier: [] for tier in targets}
    for card_id in scheduler.existing_ids:
        tier = scheduler.tiers[card_id]
        if tier in by_tier:
            by_tier[tier].append(planner.cards[card_id])
    attempts = 0.
    for tier, target in targets.items():
        gap = target - existing[tier]
        if gap <= 1e-8:
            continue
        cards = sorted(by_tier[tier], key=lambda card: (scheduler.recall(card), card.card_id))
        width = max(1, ceil(len(cards) / 24))
        buckets = []
        for index in range(0, len(cards), width):
            size = min(width, len(cards) - index)
            representative = cards[index + size // 2]
            gain = mean(scheduler.score(representative, at, end) for at, end in windows)
            if gain > 0:
                buckets.append((gain, size))
        for gain, size in sorted(buckets, reverse=True):
            take = min(size, gap / gain)
            attempts += take
            gap -= take * gain
            if gap <= 1e-8:
                break
        if gap > 1e-8:
            return None
    return ceil(attempts / len(days))


def automatic_daily_workload(planner, ceiling, *, reference_cap=None, on_candidate=None,
                             memoize=None, date_overrides=None):
    """Validate a direct estimate, then test nearby or wider caps as needed."""
    estimate = estimate_daily_workload(planner)
    goal_tiers = set(planner.floors)
    if planner.targets[2] is not None:
        goal_tiers.add(3)
    fallback = ceil(sum(planner.existing_sizes[tier - 1] for tier in goal_tiers)
                    / max(1, len(planner.days) - planner.remaining))
    initial = min(ceiling, estimate if estimate is not None else max(1, fallback))
    cap = initial
    points = {}
    best = None
    while cap not in points and len(points) < AUTOMATIC_WORKLOAD_CHECKS:
        if reference_cap is not None and cap > reference_cap and reference_cap not in points:
            # Check whether the original workload still works before recommending an increase.
            cap = reference_cap
        if on_candidate is not None:
            on_candidate(cap)
        scenario = _bounded_scenario(planner.scenario, cap, date_overrides)
        point = _candidate(planner, planner.snapshot, scenario,
                           cap, cap, progress=planner.progress, memoize=memoize)
        points[cap] = point
        if point.passed and (best is None or cap < best.daily_cap):
            best = point
        if best is not None:
            upper = best.daily_cap
            if upper == 0 or upper - 1 in points:
                break
            lower = max((value for value in points if value < upper), default=None)
            if len(points) == AUTOMATIC_WORKLOAD_CHECKS - 1 or sum(p.passed for p in points.values()) <= 2:
                cap = upper - 1
            else:
                cap = max(0, upper * 3 // 4) if lower is None else (lower + upper) // 2
        elif ceiling in points:
            # The adaptive policy can fail at the ceiling and pass at a lower setting.
            cap = next((ceiling * i // 4 for i in (2, 1, 3, 0)
                        if ceiling * i // 4 not in points), cap)
        else:
            cap = min(ceiling, max(initial, cap + 1, ceil(cap * 1.5)))
            if len(points) == AUTOMATIC_WORKLOAD_CHECKS - 2:
                cap = ceiling
    tested = tuple(sorted(points))
    search = ReverseSearch(tested, tuple(points[cap] for cap in tested), best,
                           "feasible" if best is not None else "no_passing_candidate")
    return search, estimate


@dataclass(frozen=True)
class CatchUpWorkload:
    search: ReverseSearch
    prior_daily_cap: int | None
    additional_daily_capacity: int | None


def catch_up_workload(planner, prior_daily_cap, daily_caps, *, max_points=None, on_candidate=None,
                      memoize=None):
    """Find remaining workload using the current snapshot and reconciled Progress."""
    if prior_daily_cap is not None:
        _caps((prior_daily_cap,))
    result = find_daily_workload(planner, daily_caps, max_points=max_points, on_candidate=on_candidate,
                                 memoize=memoize)
    additional = None if result.best is None or prior_daily_cap is None else max(0, result.best.daily_cap - prior_daily_cap)
    return CatchUpWorkload(result, prior_daily_cap, additional)


AUTOMATIC_INTAKE_CHECKS = 12


def new_intake_ceiling(planner):
    scenario = planner.scenario
    allowed = planner.options.allowed_new_tiers
    unseen = sum(card.state is CardState.NEW and (allowed is None or planner.scheduler.tiers[key] in allowed)
                 for key, card in planner.cards.items())
    limits = [unseen, workload_ceiling(planner)]
    if scenario.daily_attempt_cap is not None:
        limits.append(scenario.daily_attempt_cap)
    if scenario.new_card_policy.mode == "capped":
        limits.append(scenario.new_card_policy.maximum_per_day)
    return min(limits)


def _intake_rank(point):
    return point.expected_new_starts, -point.value


def _automatic_intake(ceiling, evaluate, on_candidate):
    points = {}

    def check(cap):
        if on_candidate is not None:
            on_candidate(cap)
        points[cap] = evaluate(cap)

    def best_passing():
        return max((p for p in points.values() if p.passed), key=_intake_rank, default=None)

    for cap in dict.fromkeys(ceiling * i // 4 for i in (0, 4, 2, 1, 3)):
        check(cap)
    while len(points) < AUTOMATIC_INTAKE_CHECKS:
        best = best_passing()
        sampled = sorted(points)
        gaps = [(a, b) for a, b in zip(sampled, sampled[1:], strict=False) if b - a > 1]
        if not gaps:
            break
        if best is not None and len(points) % 2:
            near_best = [(a, b) for a, b in gaps if best.value in (a, b)]
            gaps = near_best or gaps
        lo, hi = max(gaps, key=lambda pair: (pair[1] - pair[0], pair[1]))
        check((lo + hi) // 2)
    tested = tuple(sorted(points))
    best = best_passing()
    return ReverseSearch(tested, tuple(points[cap] for cap in tested), best,
                         "feasible" if best is not None else "no_passing_candidate")


def max_new_intake(planner, new_caps=None, *, max_points=None, on_candidate=None, memoize=None):
    """Compare permitted new-start caps, ranking passing plans by forecast starts."""
    baseline = planner.scenario.new_card_policy
    if baseline.mode == "none":
        raise ValueError("enable a new-card pool before searching new intake")
    def evaluate(cap):
        intake = NewCardPolicy("capped", cap) if cap else NewCardPolicy("none", 0)
        scenario = replace(planner.scenario, new_card_policy=intake)
        daily_cap = scenario.daily_attempt_cap
        return _candidate(planner, planner.snapshot, scenario, cap, daily_cap,
                          progress=planner.progress, memoize=memoize)
    if new_caps is None:
        return _automatic_intake(new_intake_ceiling(planner), evaluate, on_candidate)
    caps = new_caps if isinstance(new_caps, range) and new_caps.step == 1 and new_caps.start >= 0 else _caps(new_caps)
    if baseline.mode == "capped" and caps and caps[-1] > baseline.maximum_per_day:
        raise ValueError("new-start search cannot exceed the existing cap")
    return _run_search(caps, evaluate, max_points, rank=_intake_rank, on_candidate=on_candidate)


def start_workload_frontier(planner, start_dates, daily_caps, **search_options):
    """Return the complete or partial latest-start result for each tested daily cap."""
    dates = tuple(start_dates)
    return tuple((cap, find_revision_start(planner, dates, cap, **search_options))
                 for cap in _caps(daily_caps))


AUTOMATIC_START_CHECKS = 16


def _search_start_dates(dates, evaluate, method, pre_revision, on_candidate):
    points = {}
    best = None

    def check(index):
        if index not in points:
            day = dates[index]
            if on_candidate is not None:
                on_candidate(day)
            points[index] = evaluate(day)
        return points[index]

    if method == "full_scan":
        best = next((point for i in range(len(dates)) if (point := check(i)).passed), None)
    else:
        latest_failed, index = -1, 0
        while len(points) < AUTOMATIC_START_CHECKS:
            point = check(index)
            if point.passed:
                best = point
                break
            latest_failed = index
            if index == len(dates) - 1:
                break
            index = min(len(dates) - 1, 2 * index + 1)
        if best is not None:
            while index - latest_failed > 1 and len(points) < AUTOMATIC_START_CHECKS:
                middle = (latest_failed + index) // 2
                point = check(middle)
                if point.passed:
                    index, best = middle, point
                else:
                    latest_failed = middle
        else:
            # An earlier start can fail even when an intermediate one passes.
            for i in sorted(set(range(len(dates))) - points.keys(), key=lambda i: (
                    min(abs(i - checked) for checked in points), -i), reverse=True):
                if len(points) >= AUTOMATIC_START_CHECKS:
                    break
                point = check(i)
                if point.passed:
                    best = point
                    while i > 0 and len(points) < AUTOMATIC_START_CHECKS and check(i - 1).passed:
                        i -= 1
                        best = points[i]
                    break
    tested = tuple(points[i] for i in sorted(points))
    return ReverseSearch(tuple(p.value for p in tested), tested, best,
                         "feasible" if best is not None else "no_passing_candidate", pre_revision)


def _snapshot_at_revision_start(planner, start, pre_revision, pre_revision_daily_cap):
    snapshot = planner.snapshot
    observed = snapshot.created_at
    if pre_revision == "regular_fsrs" and start > observed:
        previous = replace(planner.scenario, plan_start_at=observed, exam_at=start,
                           daily_attempt_cap=pre_revision_daily_cap, daily_attempt_caps=None,
                           total_attempt_cap=None, total_time_cap_seconds=None)
        projected = RevisionPlanner(snapshot, previous, replace(
            planner.options, missed_days=0, missed_fraction=0, protect_c=False,
        ), memory=planner.scheduler.memory, grades=planner.scheduler.grades)
        cards = {}
        projected._rollout(Policy(1, 1.), frozenset(), planner.options.seed,
                           strategy=REGULAR_FSRS, final_cards=cards)
        snapshot = replace(snapshot, cards=tuple(cards.get(c.card_id, c) for c in snapshot.cards))
    return replace(snapshot, created_at=start)


def planner_at_revision_start(planner, day, *, pre_revision, pre_revision_daily_cap):
    """Prepare one shared starting state for a fixed-date workload search."""
    start = max(planner.snapshot.created_at, planner.calendar.day_start(day))
    scenario = replace(planner.scenario, plan_start_at=start)
    days = effective_study_days(scenario, planner.calendar)
    if day not in days:
        raise ValueError("The selected revision start is a day off. Choose an eligible study date.")
    if len(days) < (planner.options.missed_days or 0):
        raise ValueError("Fewer study days remain than the requested missed-day allowance.")
    snapshot = _snapshot_at_revision_start(planner, start, pre_revision, pre_revision_daily_cap)
    shifted = RevisionPlanner(snapshot, scenario, planner.options, memory=planner.scheduler.memory,
                              grades=planner.scheduler.grades)
    shifted.scheduler.batch_scorer = planner.scheduler.batch_scorer
    return shifted


def find_revision_start(planner, start_dates, daily_cap, *, pre_revision="no_study",
                        pre_revision_daily_cap=None, max_points=None, on_candidate=None, memoize=None,
                        method="manual", date_overrides=None):
    """Search dates latest first, replaying observation-to-start study independently."""
    if daily_cap is not None:
        _caps((daily_cap,))
    if not planner.progress == type(planner.progress)():
        raise ValueError("start-date search requires a snapshot before revision and no revision progress")
    if pre_revision not in ("no_study", "regular_fsrs"):
        raise ValueError("unknown pre-revision study assumption")
    if pre_revision == "regular_fsrs" and pre_revision_daily_cap is not None:
        _caps((pre_revision_daily_cap,))
    dates = tuple(start_dates)
    if any(type(day) is not date for day in dates):
        raise ValueError("revision starts must be study dates")
    dates = tuple(sorted(set(dates), reverse=True))
    if not dates:
        raise ValueError("pass at least one search candidate")
    if method not in ("manual", "automatic", "full_scan"):
        raise ValueError("unknown revision start search method")
    observed = planner.snapshot.created_at
    observed_day = planner.calendar.study_day(observed)
    exam_day = planner.calendar.study_day(planner.scenario.exam_at)
    if any(day < observed_day or day >= exam_day for day in dates):
        raise ValueError("candidate dates must be between the snapshot and the exam")
    def evaluate(day):
        start = max(observed, planner.calendar.day_start(day))
        scenario = replace(planner.scenario, plan_start_at=start)
        if daily_cap is not None:
            scenario = _bounded_scenario(scenario, daily_cap, date_overrides)
        if memoize is None:
            return compute_start(day, start, scenario)
        prior_cap = pre_revision_daily_cap if pre_revision == "regular_fsrs" else None
        return memoize(scenario, planner.options, planner.progress,
                       ("start", day, daily_cap, pre_revision, prior_cap),
                       lambda: compute_start(day, start, scenario))

    def compute_start(day, start, scenario):
        days = effective_study_days(scenario, planner.calendar)
        if day not in days:
            return SearchPoint(day, None, len(days), (exam_day - day).days, daily_cap,
                               "The start date is a day off.")
        if len(days) < (planner.options.missed_days or 0):
            return SearchPoint(day, None, len(days), (exam_day - day).days, daily_cap,
                               "Fewer study days remain than the requested missed-day allowance.")
        snapshot = _snapshot_at_revision_start(planner, start, pre_revision, pre_revision_daily_cap)
        return _candidate(planner, snapshot, scenario, day, daily_cap)
    if method != "manual":
        return _search_start_dates(dates, evaluate, method, pre_revision, on_candidate)
    return _run_search(dates, evaluate, max_points, pre_revision, on_candidate=on_candidate)
