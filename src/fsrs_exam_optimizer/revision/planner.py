"""Rolling-horizon protection planning with paired-seed rollouts.

The planner ranks protection policies (which day each protected tier's quota
starts, how much of the daily cap is reserved, and how much of the cap is used)
by expected exam-day recall under the requested absence patterns. Every number is
a forecast from sampled grades, never a measured outcome.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from hashlib import blake2b
from math import ceil, floor, isqrt
from random import Random
from statistics import mean
from typing import Protocol

from ..adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from ..adapters.grade_model import ProfileGradeModel
from ..contracts.models import (
    CardMemoryState,
    CardState,
    MemorySnapshot,
    Rating,
)
from ..contracts.revision import (
    RevisionAlternative,
    RevisionCohortForecast,
    RevisionForecast,
    RevisionPlan,
    RevisionPolicy,
    RevisionProgress,
    RevisionRequest,
    RevisionTierForecast,
)
from ..domain.calendar import daily_cap, effective_study_days, review_instant
from ..domain.scope import eligible_cards
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from .scheduler import AdaptiveScheduler, CohortTotals, Session

MODES: tuple[str, ...] = ("protect_a", "protect_ab", "protect_ab_maximize_c")
PATTERNS: tuple[str, ...] = ("none", "scattered", "final", "both")
STRATEGIES: tuple[str, ...] = (
    "no_reviews",
    "regular_fsrs",
    "fsrs_plus_optimized",
    "fully_optimized",
)


class RevisionTrace(Protocol):
    """Per-attempt recording hook used by the card comparison."""

    def record(self, attempt: object, grade: Rating, card: CardMemoryState) -> None: ...

    def finish(self, cards: Mapping[str, CardMemoryState]) -> None: ...


@dataclass(frozen=True, slots=True)
class _Outcome:
    recalls: tuple[float, float, float]
    used: int
    gaps: tuple[float, float, float]
    tiers: tuple[tuple[float, float, float, float, float], ...]


def _screen_durations(
    count: int, evaluate: Callable[[int, int, int], tuple[float, ...]]
) -> None:
    """Screen about half the integer durations using SOO tree traversal."""
    budget = (count + 2) // 2
    scores: dict[int, tuple[float, ...]] = {}

    def sample(duration: int) -> None:
        if duration not in scores:
            scores[duration] = evaluate(duration, len(scores), budget)

    def midpoint(interval: tuple[int, int, int]) -> int:
        return (interval[1] + interval[2]) // 2

    for duration in (0, count, count // 2):
        if len(scores) < budget:
            sample(duration)
    leaves: list[tuple[int, int, int]] = [(0, 0, count)] if count else []
    expansions = 1
    while len(scores) < budget and leaves:
        best_at_shallower_depth: tuple[float, ...] | None = None
        for depth in range(isqrt(expansions) + 1):
            candidates = [leaf for leaf in leaves if leaf[0] == depth]
            if not candidates:
                continue
            leaf = max(candidates, key=lambda node: (scores[midpoint(node)], midpoint(node)))
            score = scores[midpoint(leaf)]
            if best_at_shallower_depth is not None and score < best_at_shallower_depth:
                continue
            best_at_shallower_depth = score
            leaves.remove(leaf)
            _, start, end = leaf
            size, extra = divmod(end - start + 1, 3)
            lengths = (
                (1, 1)
                if size == 0
                else (size + (extra == 2), size + (extra == 1), size + (extra == 2))
            )
            for length in lengths:
                child = depth + 1, start, start + length - 1
                sample(midpoint(child))
                if len(scores) == budget:
                    return
                if length > 1:
                    leaves.append(child)
                start += length
            expansions += 1
        if leaves and min(leaf[0] for leaf in leaves) > isqrt(expansions):
            expansions += 1


class RevisionPlanner:
    """Scenario search over revision protection policies with rolling replanning."""

    def __init__(
        self,
        snapshot: MemorySnapshot,
        request: RevisionRequest,
        *,
        progress: RevisionProgress | None = None,
        memory: MemoryModel | None = None,
        grades: GradeModel | None = None,
        calendar: CalendarPort | None = None,
    ) -> None:
        self.snapshot = snapshot
        self.request = request
        self.scenario = request.scenario
        self.options = request.options
        self.collection = request.collection
        self.progress = progress or RevisionProgress()
        self.calendar = calendar or FsrsCalendar(
            self.scenario.time_zone, self.scenario.day_start_hour
        )
        if memory is None:
            fsrs_calendar = (
                self.calendar
                if isinstance(self.calendar, FsrsCalendar)
                else FsrsCalendar(
                    self.scenario.time_zone, self.scenario.day_start_hour
                )
            )
            memory = FsrsMemoryModel(fsrs_calendar, snapshot.subject_id)
        grades = grades or ProfileGradeModel()
        self.memory = memory
        self.grades = grades
        self.weights: tuple[float, float, float] = self.collection.importance_weights
        self.deck_factors: tuple[tuple[str, float], ...] = self.collection.deck_factors
        self.original_days = effective_study_days(self.scenario, self.calendar)
        self.current_at = max(self.scenario.plan_start_at, snapshot.created_at)
        self.current_day = self.calendar.study_day(self.current_at)
        past = set(self.progress.missed | self.progress.attended)
        if self.progress.missed & self.progress.attended or not past <= set(
            self.original_days
        ):
            raise ValueError("attendance must contain disjoint eligible study dates")
        if any(day > self.current_day for day in past):
            raise ValueError("attendance refers to a future session")
        counts = (
            self.progress.attempts_today,
            self.progress.starts_today,
            self.progress.seconds_today,
            self.progress.attempts_before_today,
            self.progress.seconds_before_today,
            *self.progress.attempts_by_tier_today,
        )
        if any(type(n) is not int or n < 0 for n in counts):
            raise ValueError("progress totals must be nonnegative integers")
        if (
            len(self.progress.attempts_by_tier_today) != 3
            or sum(self.progress.attempts_by_tier_today) != self.progress.attempts_today
            or self.progress.starts_today > self.progress.attempts_today
        ):
            raise ValueError("today's attempt counts disagree")
        ledger = self.progress.revision_attempt_counts
        if (
            len(dict(ledger)) != len(ledger)
            or any(
                not card_id or type(n) is not int or n <= 0 for card_id, n in ledger
            )
            or sum(n for _, n in ledger)
            > self.progress.attempts_before_today + self.progress.attempts_today
        ):
            raise ValueError("invalid per-card revision attempt counts")
        self.days = tuple(
            day
            for day in self.original_days
            if day >= self.current_day and day not in self.progress.missed
        )
        if self.current_at > self.scenario.exam_at:
            raise ValueError("the snapshot must be at or before the exam")
        if self.scenario.new_card_policy.candidate_pool_ref is not None:
            raise ValueError(
                "resolve the external new-card pool in the snapshot before planning"
            )
        self.cards = {
            card.card_id: card for card in eligible_cards(snapshot, self.scenario)
        }
        tiers = {
            key: 3 if card.user_priority is None else card.user_priority
            for key, card in self.cards.items()
        }
        if any(tier not in (1, 2, 3) for tier in tiers.values()):
            raise ValueError("the revision planner expects user_priority 1, 2, or 3")
        self.sizes = tuple(sum(tier == i for tier in tiers.values()) for i in (1, 2, 3))
        if any(
            card.state == CardState.NEW and card.card_id in self.progress.newly_started_ids
            for card in self.cards.values()
        ):
            raise ValueError("reconcile undone first ratings before replanning")
        existing_ids = {
            key
            for key, card in self.cards.items()
            if card.state != CardState.NEW and key not in self.progress.newly_started_ids
        }
        self.existing_sizes = tuple(
            sum(tiers[key] == tier for key in existing_ids) for tier in (1, 2, 3)
        )
        if not self.existing_sizes[0] or (
            self.options.mode != "protect_a" and not self.existing_sizes[1]
        ):
            raise ValueError("a protected tier must contain cards already in study")
        a_target, b_target, c_target = (
            self.collection.tiers[0].recall_target,
            self.collection.tiers[1].recall_target,
            self.collection.tiers[2].recall_target,
        )
        if a_target is None:
            raise ValueError("Tier A requires a recall target")
        self.targets: tuple[float | None, float | None, float | None] = (
            a_target,
            b_target,
            c_target,
        )
        self.floors: dict[int, float] = {1: a_target * self.existing_sizes[0]}
        if self.options.mode != "protect_a":
            if b_target is None:
                raise ValueError("Tier B requires a recall target")
            self.floors[2] = b_target * self.existing_sizes[1]
        if self.request.protect_c:
            if c_target is None:
                raise ValueError("protecting Tier C requires a target")
            if not self.existing_sizes[2]:
                raise ValueError("protected Tier C must contain cards already in study")
            self.floors[3] = c_target * self.existing_sizes[2]
        for preset in snapshot.presets.values():
            memory.validate_preset(preset)
        self.scheduler = AdaptiveScheduler(
            snapshot,
            self.scenario,
            memory,
            grades,
            tiers,
            self.options.attempt_seconds,
            existing_ids=existing_ids,
            deck_factors=self.deck_factors,
            calendar=self.calendar,
        )
        initial = (
            self.options.missed_days
            if self.options.missed_days is not None
            else floor(len(self.original_days) * self.options.missed_fraction + 0.5)
        )
        if initial > len(self.original_days):
            raise ValueError("missed-day allowance exceeds eligible sessions")
        if self.options.pattern == "none" and initial:
            raise ValueError("select a missed-day pattern for a nonzero allowance")
        self.initial_allowance = initial
        self.risk_days = tuple(
            day
            for day in self.days
            if day not in self.progress.attended
            and not (day == self.current_day and self.progress.attempts_today)
        )
        self.remaining = min(
            len(self.risk_days), max(0, initial - len(self.progress.missed))
        )

    def _calendars(self) -> Iterator[tuple[str, int]]:
        yield "full", 0
        for count in range(1, self.remaining + 1):
            if self.options.pattern in ("scattered", "both"):
                yield "scattered", count
            if self.options.pattern in ("final", "both"):
                yield "final", count

    def _absences(self, pattern: str, count: int, seed: int) -> frozenset[date]:
        if pattern == "final":
            return frozenset(self.risk_days[-count:])
        if pattern == "scattered":
            return frozenset(Random(seed).sample(self.risk_days, count))
        return frozenset()

    def session(
        self,
        day: date,
        policy: RevisionPolicy,
        cards: Mapping[str, CardMemoryState] | None = None,
        *,
        attempts_used: int | None = None,
        seconds_used: int | None = None,
        strategy: str = "fully_optimized",
        now: datetime | None = None,
        session_end_at: datetime | None = None,
        revision_attempts: dict[str, int] | None = None,
    ) -> Session:
        """Open an advisory queue from the actual snapshot and workload ledger."""
        if day not in self.days:
            raise ValueError("day is outside the remaining eligible calendar")
        if strategy not in ("fully_optimized", "regular_fsrs", "fsrs_plus_optimized"):
            raise ValueError("unknown session strategy")
        today = day == self.current_day
        used_today = self.progress.attempts_today if today else 0
        time_today = self.progress.seconds_today if today else 0
        if attempts_used is None:
            attempts_used = (
                self.progress.attempts_before_today + self.progress.attempts_today
            )
        if seconds_used is None:
            seconds_used = self.progress.seconds_before_today + self.progress.seconds_today
        scenario = self.scenario
        at = max(self.current_at, review_instant(scenario, self.calendar, day))
        if now is not None:
            if now.tzinfo is None or self.calendar.study_day(now) != day:
                raise ValueError(
                    "session clock must be an aware instant on the requested study day"
                )
            at = max(at, now)
        end = min(self.calendar.day_start(day + timedelta(days=1)), scenario.exam_at)
        if session_end_at is not None:
            if session_end_at.tzinfo is None:
                raise ValueError("session end must be an aware instant")
            end = min(end, session_end_at)
        if scenario.daily_time_cap_seconds is not None:
            end = min(
                end,
                at + timedelta(seconds=max(0, scenario.daily_time_cap_seconds - time_today)),
            )
        normal_cap = daily_cap(scenario, day)
        if normal_cap is None:
            normal_cap = used_today + max(0, (end - at) // timedelta(seconds=self.options.attempt_seconds))
        cap = max(0, ceil(normal_cap * policy.workload_fraction) - used_today)
        if scenario.total_attempt_cap is not None:
            cap = min(cap, max(0, scenario.total_attempt_cap - attempts_used))
        if scenario.total_time_cap_seconds is not None:
            cap = min(
                cap,
                max(0, scenario.total_time_cap_seconds - seconds_used)
                // self.options.attempt_seconds,
            )
        starts = 0
        if scenario.new_card_policy.mode == "capped":
            starts = scenario.new_card_policy.maximum_per_day
        elif scenario.new_card_policy.mode == "optimizer_decides":
            starts = cap
        if today and scenario.new_card_policy.mode == "capped":
            starts = max(0, starts - self.progress.starts_today)
        ordinal = self.original_days.index(day) + 1
        starts_by_tier = {
            1: policy.protection_start,
            2: policy.b_protection_start or policy.protection_start,
            3: policy.protection_start,
        }
        reserve = {
            tier: max(
                0,
                ceil(normal_cap * policy.reserve_fraction)
                - (
                    self.progress.attempts_by_tier_today[tier - 1]
                    if today
                    else 0
                ),
            )
            for tier in self.floors
            if ordinal >= starts_by_tier[tier]
        }
        mode = self.options.mode
        thresholds = (
            self.options.relearning_thresholds if strategy == "fully_optimized" else {}
        )
        if thresholds:
            if revision_attempts is None:
                revision_attempts = Counter(dict(self.progress.revision_attempt_counts))
        else:
            revision_attempts = None
        discretionary = (
            (2, 3)
            if mode == "protect_a"
            else (3,)
            if mode == "protect_ab_maximize_c"
            else ()
        )
        return self.scheduler.session(
            self.cards if cards is None else cards,
            at,
            end,
            cap,
            self.weights,
            self.floors,
            reserve,
            starts_left=starts,
            eligible_tiers=(1, 2, 3),
            initially_seen=self.progress.seen_today if today else (),
            discretionary_tiers=discretionary,
            additional_new_tiers=self.options.additional_new_tiers,
            strategy=strategy,
            regular_starts=min(
                starts,
                max(
                    0,
                    self.options.regular_new_per_day
                    - (self.progress.starts_today if today else 0),
                ),
            ),
            new_minimums=self.options.new_minimum_recalls,
            coverage_minimums=self.options.coverage_minimum_recalls,
            maximize_new_starts=self.options.maximize_new_starts,
            allowed_new_tiers=self.options.allowed_new_tiers,
            revision_attempts=revision_attempts,
            relearning_thresholds=thresholds,
        )

    def _rollout(
        self,
        policy: RevisionPolicy,
        absences: frozenset[date],
        seed: int,
        *,
        checkpoints: dict[int, _Outcome] | None = None,
        strategy: str = "fully_optimized",
        final_cards: dict[str, CardMemoryState] | None = None,
        day_completed: Callable[[], None] | None = None,
        before_day: date | None = None,
        trace: RevisionTrace | None = None,
        final_attempt_counts: dict[str, int] | None = None,
    ) -> _Outcome:
        cards = self.cards
        counts: dict[str, int] = {}
        revision_attempts = (
            Counter(dict(self.progress.revision_attempt_counts))
            if strategy == "fully_optimized" and self.options.relearning_thresholds
            else None
        )
        used = 0
        seconds = 0
        cohort_totals = self.scheduler.cohort_totals(cards)
        if checkpoints is not None:
            checkpoints[0] = self._outcome(cohort_totals, 0)
        if strategy == "no_reviews":
            if checkpoints is not None:
                checkpoints.update(
                    {i: checkpoints[0] for i in range(1, len(self.days) + 1)}
                )
            return self._outcome(cohort_totals, 0)
        for day in self.days:
            if before_day is not None and day >= before_day:
                break
            if day in absences:
                continue
            session = self.session(
                day,
                policy,
                cards,
                attempts_used=self.progress.attempts_before_today
                + self.progress.attempts_today
                + used,
                seconds_used=self.progress.seconds_before_today
                + self.progress.seconds_today
                + seconds,
                strategy=strategy,
                revision_attempts=revision_attempts,
            )
            while (attempt := session.next()) is not None:
                index = counts.get(attempt.card_id, 0)
                draw = (
                    int.from_bytes(
                        blake2b(
                            f"{seed}:{attempt.card_id}:{index}".encode(), digest_size=8
                        ).digest(),
                        "big",
                    )
                    / 2**64
                )
                grade = Rating.AGAIN
                for candidate_grade, probability in self.scheduler.distribution(
                    session.cards[attempt.card_id], attempt.at
                ):
                    grade = candidate_grade
                    draw -= probability
                    if draw < 0:
                        break
                session.rate(attempt, grade)
                if trace is not None:
                    trace.record(attempt, grade, session.cards[attempt.card_id])
                counts[attempt.card_id] = index + 1
            cards = session.cards
            cohort_totals = session.cohorts
            used += session.used
            seconds += session.used * self.options.attempt_seconds
            if checkpoints is not None:
                checkpoints[len(checkpoints)] = self._outcome(cohort_totals, used)
            if day_completed is not None:
                day_completed()
        if final_cards is not None:
            final_cards.update(cards)
        if final_attempt_counts is not None:
            final_attempt_counts.update(counts)
        if trace is not None:
            trace.finish(cards)
        return self._outcome(cohort_totals, used)

    def _outcome(self, totals: CohortTotals, used: int) -> _Outcome:
        existing, new, starts = totals.existing, totals.new, totals.new_counts
        weighted_existing = totals.weighted_existing
        weighted_new = totals.weighted_new
        recalls: tuple[float, float, float] = (
            existing[1] + new[1],
            existing[2] + new[2],
            existing[3] + new[3],
        )
        gaps: tuple[float, float, float] = (
            max(0.0, self.floors.get(1, 0.0) - existing[1]),
            max(0.0, self.floors.get(2, 0.0) - existing[2]),
            max(0.0, self.floors.get(3, 0.0) - existing[3]),
        )
        return _Outcome(
            recalls=recalls,
            used=used,
            gaps=gaps,
            tiers=tuple(
                (
                    existing[tier],
                    new[tier],
                    starts[tier],
                    weighted_existing[tier] + weighted_new[tier],
                    weighted_new[tier],
                )
                for tier in (1, 2, 3)
            ),
        )

    def _cohort_forecast(
        self,
        samples: Sequence[tuple[float, float]],
        target: float | None,
        *,
        empty_status: str,
    ) -> RevisionCohortForecast:
        cards = mean(size for size, _ in samples)
        recalled = mean(recall for _, recall in samples)
        if not cards:
            return RevisionCohortForecast(0, 0, None, None, None, empty_status)
        if target is None:
            return RevisionCohortForecast(cards, recalled, None, None, None, "no_target")
        gaps = [size * target - recall for size, recall in samples]
        success = mean(size > 0 and gap <= 1e-8 for (size, _), gap in zip(samples, gaps, strict=True))
        shortfall = mean(max(0.0, gap) for gap in gaps)
        if success >= self.options.minimum_joint_success:
            status = "met"
        else:
            status = "shortfall" if shortfall > 1e-8 else "no_starts_in_some_rollouts"
        return RevisionCohortForecast(
            cards, recalled, cards * target, shortfall, success, status
        )

    def _requirement(
        self, samples: Sequence[tuple[float, float]], goal: float
    ) -> RevisionCohortForecast | None:
        if not goal:
            return None
        recalls = mean(recall for _, recall in samples)
        success = mean(recall + 1e-8 >= goal for _, recall in samples)
        return RevisionCohortForecast(
            mean(size for size, _ in samples),
            recalls,
            goal,
            mean(max(0.0, goal - recall) for _, recall in samples),
            success,
            "met" if success >= self.options.minimum_joint_success else "shortfall",
        )

    def _tier_forecast(self, runs: Sequence[_Outcome], index: int) -> RevisionTierForecast:
        size = self.existing_sizes[index]
        eligible = self.sizes[index]
        target = self.targets[index]
        values = [run.tiers[index] for run in runs]
        existing = self._cohort_forecast(
            [(size, row[0]) for row in values], target, empty_status="no_existing_cards"
        )
        new_samples = [(row[2], row[1]) for row in values]
        new = self._cohort_forecast(
            new_samples, target, empty_status="no_new_cards_started"
        )
        return RevisionTierForecast(
            existing,
            new,
            eligible - size - new.cards,
            eligible,
            index + 1 in self.floors,
            self._requirement(new_samples, self.options.new_minimum_recalls[index]),
            self._requirement(
                [(eligible, row[0] + row[1]) for row in values],
                self.options.coverage_minimum_recalls[index],
            ),
        )

    def _passes(self, outcome: _Outcome) -> bool:
        return (
            max(outcome.gaps) <= 1e-8
            and all(
                row[1] + 1e-8 >= goal
                for row, goal in zip(
                    outcome.tiers, self.options.new_minimum_recalls, strict=True
                )
            )
            and all(
                recall + 1e-8 >= goal
                for recall, goal in zip(
                    outcome.recalls, self.options.coverage_minimum_recalls, strict=True
                )
            )
        )

    def _evaluate(
        self,
        policy: RevisionPolicy,
        rollouts: int,
        offset: int,
        *,
        strategy: str = "fully_optimized",
        progress: Callable[[int, int], None] | None = None,
        trace_factory: Callable[[int], RevisionTrace] | None = None,
    ) -> RevisionAlternative:
        forecasts: list[RevisionForecast] = []
        seeds = range(self.options.seed + offset, self.options.seed + offset + rollouts)
        prefixes: dict[int, dict[int, _Outcome]] = {}
        calendars = tuple(self._calendars())
        completed = 0
        total = len(calendars) * rollouts
        if strategy != "no_reviews":
            total += rollouts * sum(
                len(self.days) - count for pattern, count in calendars if pattern != "final"
            )

        def advance() -> None:
            nonlocal completed
            completed += 1
            if progress is not None:
                progress(completed, total)

        if progress is not None:
            progress(0, total)
        day_completed = advance if progress is not None else None
        for pattern, count in calendars:
            runs: list[_Outcome] = []
            for seed in seeds:
                if pattern == "full":
                    prefixes[seed] = {}
                    trace = trace_factory(seed) if trace_factory is not None else None
                    outcome = self._rollout(
                        policy,
                        frozenset(),
                        seed,
                        checkpoints=prefixes[seed],
                        strategy=strategy,
                        day_completed=day_completed,
                        trace=trace,
                    )
                elif pattern == "final":
                    outcome = prefixes[seed][len(self.days) - count]
                else:
                    outcome = self._rollout(
                        policy,
                        self._absences(pattern, count, seed),
                        seed,
                        strategy=strategy,
                        day_completed=day_completed,
                    )
                runs.append(outcome)
                if progress is not None:
                    advance()
            forecasts.append(
                RevisionForecast(
                    pattern=pattern,
                    extra_misses=count,
                    rollouts=rollouts,
                    recalls=tuple(mean(r.recalls[i] for r in runs) for i in range(3)),
                    attempts=mean(r.used for r in runs),
                    joint_success=mean(self._passes(r) for r in runs),
                    shortfalls=tuple(mean(r.gaps[i] for r in runs) for i in range(3)),
                    tiers=tuple(self._tier_forecast(runs, i) for i in range(3)),
                    weighted_recalls=tuple(
                        mean(r.tiers[i][3] for r in runs) for i in range(3)
                    ),
                    weighted_new_recalls=tuple(
                        mean(r.tiers[i][4] for r in runs) for i in range(3)
                    ),
                    rollout_recalls=tuple(r.recalls for r in runs),
                )
            )
        return RevisionAlternative(
            policy,
            tuple(forecasts),
            all(
                forecast.joint_success >= self.options.minimum_joint_success
                for forecast in forecasts
            ),
        )

    def _rank(self, alternative: RevisionAlternative) -> tuple[float, ...]:
        full = alternative.forecasts[0]
        mode = self.options.mode
        if mode == "protect_ab":
            objective = -full.attempts
        elif mode == "protect_a":
            objective = sum(
                x * w
                for x, w in zip(
                    full.weighted_recalls[1:], self.weights[1:], strict=True
                )
            )
        else:
            objective = full.weighted_recalls[2] * self.weights[2]
        discretionary = (2, 3) if mode == "protect_a" else (3,)
        if mode != "protect_ab":
            for tier in sorted(set(self.options.additional_new_tiers) - set(discretionary)):
                objective += (
                    full.weighted_new_recalls[tier - 1] * self.weights[tier - 1]
                )
        if alternative.passed_validation:
            if self.options.maximize_new_starts:
                return (
                    1.0,
                    float(sum(tier.new.cards for tier in full.tiers)),
                    objective,
                    -full.attempts,
                )
            return (1.0, objective, -full.attempts)
        worst = min(forecast.joint_success for forecast in alternative.forecasts)
        shortfall = max(
            sum(forecast.shortfalls)
            + sum(
                goal.shortfall_cards or 0.0
                for tier in forecast.tiers
                for goal in (tier.new_requirement, tier.coverage_requirement)
                if goal is not None
            )
            for forecast in alternative.forecasts
        )
        return (0.0, worst, -shortfall, objective)

    def plan(
        self,
        *,
        progress: Callable[..., None] | None = None,
        trace_for_policy: (
            Callable[[RevisionPolicy], Callable[[int], RevisionTrace] | None] | None
        ) = None,
    ) -> RevisionPlan:
        # Screen the trigger dates, then test partial allocations around the leader.
        starts = tuple(self.original_days.index(day) + 1 for day in self.days)
        fractions = (0.25, 0.5, 0.75, 1.0) if self.options.mode == "protect_ab" else (1.0,)
        quota = self.options.fixed_protection_quota
        if quota is not None:
            quota_policies = [RevisionPolicy(1, quota, fraction) for fraction in fractions]
            selected = max(
                (
                    self._evaluate(
                        policy,
                        self.options.validation_rollouts,
                        self.options.search_rollouts,
                        trace_factory=(
                            trace_for_policy(policy) if trace_for_policy else None
                        ),
                    )
                    for policy in quota_policies
                ),
                key=self._rank,
            )
            return self._plan_result(selected, selected, len(quota_policies))
        baseline = [RevisionPolicy(1, 1.0, fraction) for fraction in fractions]
        policies = dict.fromkeys(
            [
                *baseline,
                *(
                    RevisionPolicy(day, 1.0, fraction)
                    for day in (*starts, len(self.original_days) + 1)
                    for fraction in fractions
                ),
            ]
        )

        def evaluate_batch(
            phase: str,
            candidates: Iterable[RevisionPolicy],
            rollouts: int,
            offset: int,
            trace: (
                Callable[[RevisionPolicy], Callable[[int], RevisionTrace] | None] | None
            ) = None,
        ) -> dict[RevisionPolicy, RevisionAlternative]:
            results: dict[RevisionPolicy, RevisionAlternative] = {}
            batch = tuple(candidates)
            for index, policy in enumerate(batch):
                callback: Callable[[int, int], None] | None = None
                if progress is not None:

                    def callback(
                        done: int, total: int, _index: int = index
                    ) -> None:
                        progress(phase, _index, len(batch), done, total)

                results[policy] = self._evaluate(
                    policy,
                    rollouts,
                    offset,
                    progress=callback,
                    trace_factory=trace(policy) if trace else None,
                )
                if progress is not None:
                    progress(phase, index + 1, len(batch), 0, 0)
            return results

        screened: dict[RevisionPolicy, RevisionAlternative]
        if self.options.timing_search == "full_scan":
            screened = evaluate_batch(
                "Screening protection policies",
                policies,
                self.options.search_rollouts,
                0,
            )
        else:
            screened = {}

            def evaluate_duration(
                duration: int, index: int, budget: int
            ) -> tuple[float, ...]:
                start = starts[-duration] if duration else len(self.original_days) + 1
                alternatives = []
                for fraction_index, fraction in enumerate(fractions):
                    policy = RevisionPolicy(start, 1.0, fraction)
                    step = index * len(fractions) + fraction_index
                    total = budget * len(fractions)

                    def update(
                        done: int,
                        remaining: int,
                        _step: int = step,
                        _total: int = total,
                    ) -> None:
                        if progress is not None:
                            progress(
                                "Screening protection policies (SOO)",
                                _step,
                                _total,
                                done,
                                remaining,
                            )

                    screened[policy] = self._evaluate(
                        policy,
                        self.options.search_rollouts,
                        0,
                        progress=update if progress else None,
                    )
                    if progress is not None:
                        progress(
                            "Screening protection policies (SOO)", step + 1, total, 0, 0
                        )
                    alternatives.append(screened[policy])
                return max(self._rank(alternative) for alternative in alternatives)

            _screen_durations(len(starts), evaluate_duration)
            extra_baselines = [policy for policy in baseline if policy not in screened]
            screened.update(
                evaluate_batch(
                    "Screening day-1 baseline",
                    extra_baselines,
                    self.options.search_rollouts,
                    0,
                )
            )
            screened = {
                policy: screened[policy] for policy in policies if policy in screened
            }
        leader = max(screened.values(), key=self._rank).policy
        nearby = (
            sorted(
                {
                    starts[0],
                    leader.protection_start,
                    max(starts[0], leader.protection_start - 1),
                }
            )
            if starts
            else []
        )
        refinements: dict[RevisionPolicy, RevisionAlternative | None] = {}
        for day in nearby:
            for reserve in (0.25, 0.5, 0.75):
                policy = RevisionPolicy(day, reserve, leader.workload_fraction)
                refinements[policy] = None
        if 2 in self.floors and starts:
            for day in nearby:
                for a_start, b_start in (
                    (day, leader.protection_start),
                    (leader.protection_start, day),
                ):
                    policy = RevisionPolicy(a_start, 1.0, leader.workload_fraction, b_start)
                    if policy not in screened and policy not in refinements:
                        refinements[policy] = None
        screened.update(
            evaluate_batch(
                "Refining protection policies",
                refinements,
                self.options.search_rollouts,
                0,
            )
        )
        ranked = sorted(screened.values(), key=self._rank, reverse=True)
        finalists = dict.fromkeys(
            [*(alternative.policy for alternative in ranked[:4]), *baseline]
        )
        validated = evaluate_batch(
            "Validating finalist policies",
            finalists,
            self.options.validation_rollouts,
            self.options.search_rollouts,
            trace_for_policy,
        )
        return self._plan_result(
            max(validated.values(), key=self._rank),
            max((validated[policy] for policy in baseline), key=self._rank),
            len(screened),
        )

    def _plan_result(
        self, adaptive: RevisionAlternative, day_one: RevisionAlternative, candidates: int
    ) -> RevisionPlan:
        return RevisionPlan(
            adaptive=adaptive,
            day_one=day_one,
            eligible_days=self.days,
            initial_miss_allowance=self.initial_allowance,
            remaining_miss_allowance=self.remaining,
            tier_sizes=self.sizes,
            snapshot_fingerprint=self.snapshot.source_fingerprint,
            candidates_evaluated=candidates,
            memory_version=self.scheduler.memory.engine_version,
            grade_model_id=self.scheduler.grades.model_id,
            grade_model_version=self.scheduler.grades.model_version,
        )
