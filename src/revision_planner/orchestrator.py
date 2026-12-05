"""Scenario search over revision protection policies with rolling replanning."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from hashlib import blake2b
from math import ceil, isfinite, isqrt
from random import Random
from statistics import mean

from .fsrs_adapter import FsrsCalendar, FsrsMemoryModel
from .grade_model import ProfileGradeModel
from .models import CardState
from .rollout_cache import RolloutCache
from .scheduler import MAX_FOLLOW_UP_DEPTH, AdaptiveScheduler
from .scope import eligible_cards
from .study_calendar import daily_cap, effective_study_days, review_instant

MODES = ("protect_a", "protect_ab", "protect_ab_maximize_c")
PATTERNS = ("none", "scattered", "final", "both")
TIMING_SEARCHES = ("soo", "full_scan")


def _screen_durations(count, evaluate):
    """Screen about half the integer durations using SOO tree traversal."""
    budget = (count + 2) // 2
    scores = {}

    def sample(duration):
        if duration not in scores:
            scores[duration] = evaluate(duration, len(scores), budget)

    def midpoint(interval):
        return (interval[1] + interval[2]) // 2

    for duration in (0, count, count // 2):
        if len(scores) < budget:
            sample(duration)
    leaves = [(0, 0, count)] if count else []
    expansions = 1
    while len(scores) < budget and leaves:
        best_at_shallower_depth = None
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
            lengths = ((1, 1) if size == 0 else
                       (size + (extra == 2), size + (extra == 1), size + (extra == 2)))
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


@dataclass(frozen=True)
class Options:
    mode: str
    a_floor: float | None
    b_floor: float | None = .85
    weights: tuple[float, float, float] = (9., 5., 2.)
    missed_fraction: float = 0
    missed_days: int | None = None
    pattern: str = "both"
    minimum_joint_success: float = 1
    attempt_seconds: int = 12
    search_rollouts: int = 2
    validation_rollouts: int = 8
    seed: int = 193
    c_floor: float | None = None
    additional_new_tiers: tuple[int, ...] = ()
    deck_factors: tuple[tuple[str, float], ...] = ()
    regular_new_per_day: int = 0
    new_minimum_recalls: tuple[float, float, float] = (0., 0., 0.)
    coverage_minimum_recalls: tuple[float, float, float] = (0., 0., 0.)
    protect_c: bool = False
    maximize_new_starts: bool = False
    allowed_new_tiers: tuple[int, ...] | None = None
    fixed_protection_quota: float | None = None
    reassess_vital_relearning: bool = False
    vital_relearning_after: int = 3
    reassess_high_yield_relearning: bool = False
    high_yield_relearning_after: int = 1
    timing_search: str = "soo"
    reassess_testable_relearning: bool = False
    testable_relearning_after: int = 1
    follow_up_depth: int = 0

    def __post_init__(self):
        if self.timing_search not in TIMING_SEARCHES:
            raise ValueError("unknown protection timing search")
        for label, enabled, threshold in (
            ("Vital", self.reassess_vital_relearning, self.vital_relearning_after),
            ("High-Yield", self.reassess_high_yield_relearning, self.high_yield_relearning_after),
            ("Testable", self.reassess_testable_relearning, self.testable_relearning_after),
        ):
            if type(enabled) is not bool:
                raise ValueError(f"{label} relearning reassessment must be on or off")
            if type(threshold) is not int or threshold < 0:
                raise ValueError(f"{label} relearning threshold must be a nonnegative whole number")
        if self.mode not in MODES or self.pattern not in PATTERNS:
            raise ValueError("unknown revision mode or absence pattern")
        if any(target is not None and not 0 <= target <= 1
               for target in (self.a_floor, self.b_floor)):
            raise ValueError("tier floors must be fractions from zero to one")
        if self.c_floor is not None and not 0 <= self.c_floor <= 1:
            raise ValueError("Tier C target must be a fraction from zero to one")
        if self.protect_c and self.c_floor is None:
            raise ValueError("protecting Tier C requires a target")
        if self.fixed_protection_quota is not None and not 0 <= self.fixed_protection_quota <= 1:
            raise ValueError("fixed protection quota must be a fraction from zero to one")
        if (len(dict(self.deck_factors)) != len(self.deck_factors) or
                any(not key or not isfinite(factor) or factor < 0 for key, factor in self.deck_factors)):
            raise ValueError("deck factors require unique IDs and finite nonnegative factors")
        if type(self.regular_new_per_day) is not int or self.regular_new_per_day < 0:
            raise ValueError("regular new-card intake must be a nonnegative integer")
        for targets in (self.new_minimum_recalls, self.coverage_minimum_recalls):
            if len(targets) != 3 or any(not isfinite(n) or n < 0 for n in targets):
                raise ValueError("recall requirements must be three nonnegative expected-card counts")
        if any(type(tier) is not int or tier not in (1, 2, 3)
               for tier in self.additional_new_tiers):
            raise ValueError("additional new-card tiers must be 1, 2, or 3")
        if self.allowed_new_tiers is not None:
            if any(type(tier) is not int or tier not in (1, 2, 3)
                   for tier in self.allowed_new_tiers):
                raise ValueError("allowed new-card tiers must be 1, 2, or 3")
            if any(count and tier not in self.allowed_new_tiers
                   for tier, count in enumerate(self.new_minimum_recalls, 1)):
                raise ValueError("Enable new cards in every tier with a required new-card recall goal.")
        if self.mode == "protect_ab" and self.additional_new_tiers:
            raise ValueError("minimum-work mode does not allocate discretionary new starts")
        if len(self.weights) != 3 or not all(isfinite(w) and w > 0 for w in self.weights):
            raise ValueError("three positive finite importance weights are required")
        if not 0 <= self.missed_fraction <= 1 or not 0 < self.minimum_joint_success <= 1:
            raise ValueError("invalid missed fraction or joint success threshold")
        if self.missed_days is not None and (type(self.missed_days) is not int or self.missed_days < 0):
            raise ValueError("missed_days must be a nonnegative integer")
        if any(type(n) is not int or n < 1 for n in
               (self.attempt_seconds, self.search_rollouts, self.validation_rollouts)):
            raise ValueError("attempt duration and rollout counts must be positive integers")
        if (type(self.follow_up_depth) is not int
                or not 0 <= self.follow_up_depth <= MAX_FOLLOW_UP_DEPTH):
            raise ValueError(
                "follow-up depth must be an integer from zero to "
                f"{MAX_FOLLOW_UP_DEPTH}"
            )

    @property
    def relearning_thresholds(self):
        thresholds = {}
        if self.reassess_vital_relearning:
            thresholds[1] = self.vital_relearning_after
        if self.reassess_high_yield_relearning:
            thresholds[2] = self.high_yield_relearning_after
        if self.reassess_testable_relearning and self.mode != "protect_ab":
            thresholds[3] = self.testable_relearning_after
        return thresholds


@dataclass(frozen=True)
class Policy:
    protection_start: int
    reserve_fraction: float
    workload_fraction: float = 1
    b_protection_start: int | None = None

    def __post_init__(self):
        starts = (self.protection_start,) if self.b_protection_start is None else (
            self.protection_start, self.b_protection_start)
        if any(type(day) is not int or day < 1 for day in starts):
            raise ValueError("protection starts must be positive session ordinals")
        if not 0 <= self.reserve_fraction <= 1 or not 0 < self.workload_fraction <= 1:
            raise ValueError("invalid reserve or workload fraction")


@dataclass(frozen=True)
class CohortForecast:
    cards: float
    expected_recalls: float
    target_cards: float | None
    shortfall_cards: float | None
    success_fraction: float | None
    status: str


@dataclass(frozen=True)
class TierForecast:
    existing: CohortForecast
    new: CohortForecast
    untouched_cards: float
    eligible_cards: int
    existing_protected: bool
    new_requirement: CohortForecast | None = None
    coverage_requirement: CohortForecast | None = None


@dataclass(frozen=True)
class Forecast:
    pattern: str
    extra_misses: int
    rollouts: int
    recalls: tuple[float, float, float]
    attempts: float
    joint_success: float
    shortfalls: tuple[float, float, float]
    tiers: tuple[TierForecast, ...] = ()
    weighted_recalls: tuple[float, ...] = ()
    weighted_new_recalls: tuple[float, ...] = ()
    rollout_recalls: tuple[tuple[float, ...], ...] = ()
    joint_success_with_c_target: float | None = None


@dataclass(frozen=True)
class Alternative:
    policy: Policy
    forecasts: tuple[Forecast, ...]
    passed_validation: bool


@dataclass(frozen=True)
class Plan:
    adaptive: Alternative
    day_one: Alternative
    eligible_days: tuple[date, ...]
    initial_miss_allowance: int
    remaining_miss_allowance: int
    tier_sizes: tuple[int, int, int]
    snapshot_fingerprint: str
    candidates_evaluated: int
    memory_version: str
    grade_model_id: str
    grade_model_version: str
    follow_up_depth: int = 0


@dataclass(frozen=True)
class Progress:
    """Dates and actual workload since the original revision start."""
    missed: frozenset[date] = frozenset()
    attended: frozenset[date] = frozenset()
    attempts_today: int = 0
    starts_today: int = 0
    seconds_today: int = 0
    attempts_before_today: int = 0
    seconds_before_today: int = 0
    seen_today: frozenset[str] = frozenset()
    attempts_by_tier_today: tuple[int, int, int] = (0, 0, 0)
    newly_started_ids: frozenset[str] = frozenset()
    revision_attempt_counts: tuple[tuple[str, int], ...] = ()

    @classmethod
    def from_committed(cls, reviews, *, today, eligible_days, attended=(), missed=(), undone_ids=()):
        legal, undone = set(eligible_days), set(undone_ids)
        unique = {}
        for review in reviews:
            if review.review_id in undone or review.day not in legal:
                continue
            if review.day > today:
                raise ValueError("committed review is dated after the current study day")
            if unique.setdefault(review.review_id, review) != review:
                raise ValueError("conflicting committed review IDs")
        current = [review for review in unique.values() if review.day == today]
        past = [review for review in unique.values() if review.day < today]
        started = [review.card_id for review in unique.values() if review.first_start]
        if len(set(started)) != len(started):
            raise ValueError("more than one committed first rating for a card")
        by_tier = Counter(review.tier for review in current)
        return cls(frozenset(missed),
                   frozenset(attended) | frozenset(r.day for r in unique.values()),
                   len(current), sum(r.first_start for r in current), sum(r.seconds for r in current),
                   len(past), sum(r.seconds for r in past), frozenset(r.card_id for r in current),
                   tuple(by_tier[tier] for tier in (1, 2, 3)), frozenset(started),
                   tuple(sorted(Counter(r.card_id for r in unique.values()).items())))


class RevisionPlanner:
    def __init__(self, snapshot, scenario, options, *, progress=None, memory=None, grades=None):
        self.snapshot, self.scenario, self.options = snapshot, scenario, options
        self.progress = progress or Progress()
        self.calendar = FsrsCalendar(scenario.time_zone, scenario.day_start_hour)
        memory = memory or FsrsMemoryModel(self.calendar, snapshot.subject_id)
        grades = grades or ProfileGradeModel()
        self.original_days = effective_study_days(scenario, self.calendar)
        self.current_at = max(scenario.plan_start_at, snapshot.created_at)
        self.current_day = self.calendar.study_day(self.current_at)
        past = set(self.progress.missed | self.progress.attended)
        if self.progress.missed & self.progress.attended or not past <= set(self.original_days):
            raise ValueError("attendance must contain disjoint eligible study dates")
        if any(day > self.current_day for day in past):
            raise ValueError("attendance refers to a future session")
        counts = (self.progress.attempts_today, self.progress.starts_today,
                  self.progress.seconds_today, self.progress.attempts_before_today,
                  self.progress.seconds_before_today, *self.progress.attempts_by_tier_today)
        if any(type(n) is not int or n < 0 for n in counts):
            raise ValueError("progress totals must be nonnegative integers")
        if (len(self.progress.attempts_by_tier_today) != 3 or
            sum(self.progress.attempts_by_tier_today) != self.progress.attempts_today or
            self.progress.starts_today > self.progress.attempts_today):
            raise ValueError("today's attempt counts disagree")
        ledger = self.progress.revision_attempt_counts
        if (len(dict(ledger)) != len(ledger) or
                any(not card_id or type(n) is not int or n <= 0 for card_id, n in ledger) or
                sum(n for _, n in ledger) > self.progress.attempts_before_today + self.progress.attempts_today):
            raise ValueError("invalid per-card revision attempt counts")
        self.days = tuple(day for day in self.original_days if day >= self.current_day
                          and day not in self.progress.missed)
        if self.current_at > scenario.exam_at:
            raise ValueError("the snapshot must be at or before the exam")
        if scenario.new_card_policy.candidate_pool_ref is not None:
            raise ValueError("resolve the external new-card pool in the snapshot before planning")
        self.cards = {card.card_id:card for card in eligible_cards(snapshot, scenario)}
        tiers = {key: 3 if card.user_priority is None else card.user_priority
                 for key,card in self.cards.items()}
        if any(tier not in (1, 2, 3) for tier in tiers.values()):
            raise ValueError("the revision planner expects user_priority 1, 2, or 3")
        self.sizes = tuple(sum(tier == i for tier in tiers.values()) for i in (1, 2, 3))
        if any(card.state == CardState.NEW and card.card_id in self.progress.newly_started_ids
               for card in self.cards.values()):
            raise ValueError("reconcile undone first ratings before replanning")
        existing_ids = {
            key for key, card in self.cards.items()
            if card.state != CardState.NEW and key not in self.progress.newly_started_ids
        }
        self.existing_sizes = tuple(sum(tiers[key] == tier for key in existing_ids)
                                    for tier in (1, 2, 3))
        self.targets = (options.a_floor, options.b_floor, options.c_floor)
        self.floors = {}
        for tier in ((1,) if options.mode == "protect_a" else (1, 2)):
            size = self.existing_sizes[tier - 1]
            if size:
                target = self.targets[tier - 1]
                if target is None:
                    raise ValueError(f"Enter a recall target for protected Tier {'AB'[tier - 1]}.")
                self.floors[tier] = target * size
        if options.protect_c:
            if not self.existing_sizes[2]:
                raise ValueError("protected Tier C must contain cards already in study")
            self.floors[3] = options.c_floor * self.existing_sizes[2]
        for preset in snapshot.presets.values():
            memory.validate_preset(preset)
        self.scheduler = AdaptiveScheduler(snapshot, scenario, memory, grades, tiers,
                                           options.attempt_seconds, existing_ids=existing_ids,
                                           deck_factors=options.deck_factors, calendar=self.calendar,
                                           follow_up_depth=options.follow_up_depth)
        initial = (options.missed_days if options.missed_days is not None
                   else int((Decimal(str(options.missed_fraction)) * len(self.original_days))
                            .to_integral_value(rounding=ROUND_HALF_UP)))
        if initial > len(self.original_days):
            raise ValueError("missed-day allowance exceeds eligible sessions")
        if options.pattern == "none" and initial:
            raise ValueError("select a missed-day pattern for a nonzero allowance")
        self.initial_allowance = initial
        self.risk_days = tuple(day for day in self.days if day not in self.progress.attended
                               and not (day == self.current_day and self.progress.attempts_today))
        self.remaining = min(len(self.risk_days), max(0, initial - len(self.progress.missed)))

    def _calendars(self):
        yield "full", 0
        for count in range(1, self.remaining + 1):
            if self.options.pattern in ("scattered", "both"):
                yield "scattered", count
            if self.options.pattern in ("final", "both"):
                yield "final", count

    def _absences(self, pattern, count, seed):
        if pattern == "final":
            return frozenset(self.risk_days[-count:])
        if pattern == "scattered":
            return frozenset(Random(seed).sample(self.risk_days, count))
        return frozenset()

    def session(self, day, policy, cards=None, *, attempts_used=None, seconds_used=None,
                strategy="fully_optimized", now=None, session_end_at=None, revision_attempts=None):
        """Open an advisory queue from the actual snapshot and workload ledger."""
        if day not in self.days:
            raise ValueError("day is outside the remaining eligible calendar")
        if strategy not in ("fully_optimized", "regular_fsrs", "fsrs_plus_optimized"):
            raise ValueError("unknown session strategy")
        today = day == self.current_day
        used_today = self.progress.attempts_today if today else 0
        time_today = self.progress.seconds_today if today else 0
        if attempts_used is None:
            attempts_used = self.progress.attempts_before_today + self.progress.attempts_today
        if seconds_used is None:
            seconds_used = self.progress.seconds_before_today + self.progress.seconds_today
        scenario = self.scenario
        at = max(self.current_at, review_instant(scenario, self.calendar, day))
        if now is not None:
            if now.tzinfo is None or self.calendar.study_day(now) != day:
                raise ValueError("session clock must be an aware instant on the requested study day")
            at = max(at, now)
        end = min(self.calendar.day_start(day + timedelta(days=1)), scenario.exam_at)
        if session_end_at is not None:
            if session_end_at.tzinfo is None:
                raise ValueError("session end must be an aware instant")
            end = min(end, session_end_at)
        if scenario.daily_time_cap_seconds is not None:
            end = min(end, at + timedelta(seconds=max(0, scenario.daily_time_cap_seconds-time_today)))
        normal_cap = daily_cap(scenario, day)
        if normal_cap is None:
            normal_cap = used_today + max(0, (end - at) // timedelta(seconds=self.options.attempt_seconds))
        cap = max(0, ceil(normal_cap * policy.workload_fraction) - used_today)
        if scenario.total_attempt_cap is not None:
            cap = min(cap, max(0, scenario.total_attempt_cap - attempts_used))
        if scenario.total_time_cap_seconds is not None:
            cap = min(cap, max(0, scenario.total_time_cap_seconds-seconds_used)
                      // self.options.attempt_seconds)
        starts = 0
        if scenario.new_card_policy.mode == "capped":
            starts = scenario.new_card_policy.maximum_per_day
        elif scenario.new_card_policy.mode == "optimizer_decides":
            starts = cap
        if today and scenario.new_card_policy.mode == "capped":
            starts = max(0, starts-self.progress.starts_today)
        reserve = {tier: max(0, ceil(normal_cap * policy.reserve_fraction) -
                            (self.progress.attempts_by_tier_today[tier-1] if today else 0))
                   for tier in self._active_protection(day, policy)}
        mode = self.options.mode
        thresholds = self.options.relearning_thresholds if strategy == "fully_optimized" else {}
        if thresholds:
            if revision_attempts is None:
                revision_attempts = Counter(dict(self.progress.revision_attempt_counts))
        else:
            revision_attempts = None
        return self.scheduler.session(
            self.cards if cards is None else cards, at, end, cap, self.options.weights,
            self.floors, reserve, starts_left=starts,
            eligible_tiers=(1, 2, 3),
            initially_seen=self.progress.seen_today if today else (),
            discretionary_tiers=(2, 3) if mode == "protect_a" else
            (3,) if mode == "protect_ab_maximize_c" else (),
            additional_new_tiers=self.options.additional_new_tiers,
            strategy=strategy,
            regular_starts=min(starts, max(0, self.options.regular_new_per_day -
                                          (self.progress.starts_today if today else 0))),
            new_minimums=self.options.new_minimum_recalls,
            coverage_minimums=self.options.coverage_minimum_recalls,
            maximize_new_starts=self.options.maximize_new_starts,
            allowed_new_tiers=self.options.allowed_new_tiers,
            revision_attempts=revision_attempts,
            relearning_thresholds=thresholds,
        )

    def _active_protection(self, day, policy):
        ordinal = self.original_days.index(day) + 1
        return tuple(tier for tier in self.floors if ordinal >= (
            (policy.b_protection_start or policy.protection_start)
            if tier == 2 else policy.protection_start))

    def _rollout(self, policy, absences, seed, *, checkpoints=None,
                 strategy="fully_optimized", final_cards=None, day_completed=None, before_day=None,
                 trace=None, final_attempt_counts=None, prefix_cache=None):
        cards = self.cards
        counts = {}
        revision_attempts = (Counter(dict(self.progress.revision_attempt_counts))
                             if strategy == "fully_optimized" and self.options.relearning_thresholds
                             else None)
        used = seconds = 0
        outcome = self._outcome(self.scheduler.cohort_totals(cards), 0)
        if checkpoints is not None:
            checkpoints[0] = outcome
        if strategy == "no_reviews":
            if checkpoints is not None:
                checkpoints.update({i: checkpoints[0] for i in range(1, len(self.days) + 1)})
            return outcome
        # Traced finalists need their individual attempt records. Screening
        # and untraced validation can restore the end state from card deltas.
        if trace is not None:
            prefix_cache = None
        prefix = (strategy, seed)
        for day in self.days:
            if before_day is not None and day >= before_day:
                break
            if day in absences:
                continue
            changed = None
            if prefix_cache is not None:
                active = self._active_protection(day, policy)
                key = (prefix, day, policy.workload_fraction, active,
                       policy.reserve_fraction if active else 0.)
                saved = prefix_cache.get(key)
                if saved is not None:
                    if cards is self.cards:
                        cards = dict(cards)
                    self._restore_day(saved, cards, counts, revision_attempts)
                    prefix, outcome = saved.prefix, saved.outcome
                    used = outcome[1]
                    seconds = used * self.options.attempt_seconds
                    if checkpoints is not None:
                        checkpoints[len(checkpoints)] = outcome
                    if day_completed is not None:
                        day_completed()
                    continue
            session = self.session(
                day, policy, cards,
                attempts_used=self.progress.attempts_before_today+self.progress.attempts_today+used,
                seconds_used=self.progress.seconds_before_today+self.progress.seconds_today+seconds,
                strategy=strategy, revision_attempts=revision_attempts,
            )
            if prefix_cache is not None:
                if session.cap <= prefix_cache.max_changes:
                    changed = {}
                else:
                    prefix_cache = None
            while (attempt := session.next()) is not None:
                index = counts.get(attempt.card_id, 0)
                draw = int.from_bytes(blake2b(
                    f"{seed}:{attempt.card_id}:{index}".encode(), digest_size=8
                ).digest(), "big") / 2**64
                for grade, probability in self.scheduler.distribution(session.cards[attempt.card_id], attempt.at):  # noqa: B007
                    draw -= probability
                    if draw < 0:
                        break
                session.rate(attempt, grade)
                if trace is not None:
                    trace.record(attempt, grade, session.cards[attempt.card_id])
                counts[attempt.card_id] = index+1
                if changed is not None:
                    changed[attempt.card_id] = session.cards[attempt.card_id], index+1
            cards = session.cards
            used += session.used
            seconds += session.used * self.options.attempt_seconds
            outcome = self._outcome(session.cohorts, used)
            if changed is not None:
                prefix = prefix_cache.store(key, changed, outcome)
            if checkpoints is not None:
                checkpoints[len(checkpoints)] = outcome
            if day_completed is not None:
                day_completed()
        if final_cards is not None:
            final_cards.update(cards)
        if final_attempt_counts is not None:
            final_attempt_counts.update(counts)
        if trace is not None:
            trace.finish(cards)
        return outcome

    def _restore_day(self, day, cards, counts, revision_attempts):
        for card_id, (state, attempts) in day.changes.items():
            if revision_attempts is not None:
                revision_attempts[card_id] += attempts - counts.get(card_id, 0)
            cards[card_id] = state
            counts[card_id] = attempts

    def _outcome(self, cohort_totals, used):
        existing, new, starts, weighted_existing, weighted_new = cohort_totals
        recalls = tuple(existing[tier] + new[tier] for tier in (1, 2, 3))
        gaps = tuple(max(0., self.floors.get(tier, 0.) - existing[tier]) for tier in (1, 2, 3))
        return recalls, used, gaps, tuple((existing[tier], new[tier], starts[tier],
                                          weighted_existing[tier] + weighted_new[tier], weighted_new[tier])
                                          for tier in (1, 2, 3))

    def _cohort_forecast(self, samples, target, *, empty_status):
        cards = mean(size for size, _ in samples)
        recalled = mean(recall for _, recall in samples)
        if not cards:
            return CohortForecast(0, 0, None, None, None, empty_status)
        if target is None:
            return CohortForecast(cards, recalled, None, None, None, "no_target")
        gaps = [size * target - recall for size, recall in samples]
        success = mean(size > 0 and gap <= 1e-8 for (size, _), gap in zip(samples, gaps, strict=False))
        shortfall = mean(max(0., gap) for gap in gaps)
        if success >= self.options.minimum_joint_success:
            status = "met"
        else:
            status = "shortfall" if shortfall > 1e-8 else "no_starts_in_some_rollouts"
        return CohortForecast(cards, recalled, cards * target, shortfall, success, status)

    def _requirement(self, samples, goal):
        if not goal:
            return None
        recalls = mean(recall for _, recall in samples)
        success = mean(recall + 1e-8 >= goal for _, recall in samples)
        return CohortForecast(mean(size for size, _ in samples), recalls, goal,
                              mean(max(0., goal - recall) for _, recall in samples), success,
                              "met" if success >= self.options.minimum_joint_success else "shortfall")

    def _tier_forecast(self, runs, index):
        size = self.existing_sizes[index]
        eligible = self.sizes[index]
        target = self.targets[index]
        values = [run[3][index] for run in runs]
        existing = self._cohort_forecast([(size, row[0]) for row in values], target,
                                         empty_status="no_existing_cards")
        new_samples = [(row[2], row[1]) for row in values]
        new = self._cohort_forecast(new_samples, target, empty_status="no_new_cards_started")
        return TierForecast(existing, new, eligible - size - new.cards, eligible,
                            index + 1 in self.floors,
                            self._requirement(new_samples, self.options.new_minimum_recalls[index]),
                            self._requirement([(eligible, row[0] + row[1]) for row in values],
                                              self.options.coverage_minimum_recalls[index]))

    def _passes(self, outcome):
        return (max(outcome[2]) <= 1e-8
                and all(row[1] + 1e-8 >= goal
                        for row, goal in zip(outcome[3], self.options.new_minimum_recalls, strict=False))
                and all(recall + 1e-8 >= goal
                        for recall, goal in zip(outcome[0], self.options.coverage_minimum_recalls, strict=False)))

    def _evaluate(self, policy, rollouts, offset, *, strategy="fully_optimized", progress=None,
                  trace_factory=None, prefix_cache=None):
        forecasts = []
        seeds = range(self.options.seed+offset, self.options.seed+offset+rollouts)
        prefixes = {}
        calendars = tuple(self._calendars())
        completed = 0
        total = len(calendars) * rollouts
        if strategy != "no_reviews":
            total += rollouts * sum(len(self.days) - count for pattern, count in calendars
                                    if pattern != "final")

        def advance():
            nonlocal completed
            completed += 1
            progress(completed, total)

        if progress is not None:
            progress(0, total)
        day_completed = advance if progress is not None else None
        for pattern, count in calendars:
            runs = []
            for seed in seeds:
                if pattern == "full":
                    prefixes[seed] = {}
                    trace = trace_factory(seed) if trace_factory is not None else None
                    outcome = self._rollout(policy, frozenset(), seed, checkpoints=prefixes[seed],
                                            strategy=strategy, day_completed=day_completed, trace=trace,
                                            prefix_cache=prefix_cache)
                elif pattern == "final":
                    outcome = prefixes[seed][len(self.days)-count]
                else:
                    outcome = self._rollout(policy, self._absences(pattern, count, seed), seed,
                                            strategy=strategy, day_completed=day_completed,
                                            prefix_cache=prefix_cache)
                runs.append(outcome)
                if progress is not None:
                    advance()
            passes = [self._passes(run) for run in runs]
            c_target = self.targets[2]
            joint_with_c = None
            if c_target is not None and self.existing_sizes[2] and 3 not in self.floors:
                required = c_target * self.existing_sizes[2]
                joint_with_c = mean(
                    passed and run[3][2][0] + 1e-8 >= required
                    for passed, run in zip(passes, runs, strict=True)
                )
            forecasts.append(Forecast(
                pattern, count, rollouts, tuple(mean(r[0][i] for r in runs) for i in range(3)),
                mean(r[1] for r in runs), mean(passes),
                tuple(mean(r[2][i] for r in runs) for i in range(3)),
                tuple(self._tier_forecast(runs, i) for i in range(3)),
                tuple(mean(r[3][i][3] for r in runs) for i in range(3)),
                tuple(mean(r[3][i][4] for r in runs) for i in range(3)),
                tuple(r[0] for r in runs), joint_with_c,
            ))
        return Alternative(policy, tuple(forecasts), all(
            f.joint_success >= self.options.minimum_joint_success for f in forecasts
        ))

    def _rank(self, alternative):
        full = alternative.forecasts[0]
        mode = self.options.mode
        if mode == "protect_ab":
            objective = -full.attempts
        elif mode == "protect_a":
            objective = sum(x*w for x,w in zip(full.weighted_recalls[1:], self.options.weights[1:], strict=False))
        else:
            objective = full.weighted_recalls[2] * self.options.weights[2]
        discretionary = (2, 3) if mode == "protect_a" else (3,)
        if mode != "protect_ab":
            for tier in sorted(set(self.options.additional_new_tiers) - set(discretionary)):
                objective += full.weighted_new_recalls[tier - 1] * self.options.weights[tier - 1]
        if alternative.passed_validation:
            if self.options.maximize_new_starts:
                return (1, sum(tier.new.cards for tier in full.tiers), objective, -full.attempts)
            return (1, objective, -full.attempts)
        return (0, min(f.joint_success for f in alternative.forecasts),
                -max(sum(f.shortfalls) + sum(goal.shortfall_cards for tier in f.tiers
                      for goal in (tier.new_requirement, tier.coverage_requirement) if goal)
                     for f in alternative.forecasts), objective)

    def evaluate_day_one(self, *, progress=None, trace_factory=None):
        """Evaluate the configured day-one policy at full workload with the starting seed."""
        quota = self.options.fixed_protection_quota
        return self._evaluate(
            Policy(1, 1. if quota is None else quota), self.options.validation_rollouts, 0,
            progress=progress, trace_factory=trace_factory,
        )

    def plan(self, *, progress=None, trace_for_policy=None):
        # Screen the trigger dates, then test partial allocations around the leader.
        prefix_cache = RolloutCache()
        starts = tuple(self.original_days.index(day)+1 for day in self.days)
        fractions = (.25, .5, .75, 1.) if self.options.mode == "protect_ab" else (1.,)
        quota = self.options.fixed_protection_quota
        if quota is not None:
            trace_factory = trace_for_policy(Policy(1, quota)) if trace_for_policy else None
            fixed = self.evaluate_day_one(progress=progress, trace_factory=trace_factory)
            return self._plan_result(fixed, fixed, 1)
        if not self.floors:
            policies = [Policy(1, 1., fraction) for fraction in fractions]
            selected = max(
                (self._evaluate(policy, self.options.validation_rollouts, self.options.search_rollouts,
                                trace_factory=trace_for_policy(policy) if trace_for_policy else None,
                                prefix_cache=prefix_cache)
                 for policy in policies),
                key=self._rank,
            )
            return self._plan_result(selected, selected, len(policies))
        baseline = [Policy(1, 1., f) for f in fractions]
        policies = dict.fromkeys([*baseline, *(Policy(day, 1., f)
                  for day in (*starts, len(self.original_days)+1) for f in fractions)])
        def evaluate_batch(phase, candidates, rollouts, offset, trace=None):
            results = {}
            for index, policy in enumerate(candidates):
                callback = None
                if progress is not None:
                    def callback(done, total, index=index):
                        progress(phase, index, len(candidates), done, total)
                results[policy] = self._evaluate(policy, rollouts, offset, progress=callback,
                                                 trace_factory=trace(policy) if trace else None,
                                                 prefix_cache=prefix_cache)
                if progress is not None:
                    progress(phase, index + 1, len(candidates), 0, 0)
            return results

        if self.options.timing_search == "full_scan":
            screened = evaluate_batch("Screening protection policies", policies,
                                      self.options.search_rollouts, 0)
        else:
            screened = {}
            def evaluate_duration(duration, index, budget):
                start = starts[-duration] if duration else len(self.original_days) + 1
                alternatives = []
                for fraction_index, fraction in enumerate(fractions):
                    policy = Policy(start, 1., fraction)
                    step = index * len(fractions) + fraction_index
                    total = budget * len(fractions)
                    def update(done, remaining, step=step, total=total):
                        if progress is not None:
                            progress("Screening protection policies (SOO)", step, total, done, remaining)
                    screened[policy] = self._evaluate(
                        policy, self.options.search_rollouts, 0, progress=update if progress else None,
                        prefix_cache=prefix_cache,
                    )
                    if progress is not None:
                        progress("Screening protection policies (SOO)", step + 1, total, 0, 0)
                    alternatives.append(screened[policy])
                return max(map(self._rank, alternatives))

            _screen_durations(len(starts), evaluate_duration)
            extra_baselines = [policy for policy in baseline if policy not in screened]
            screened.update(evaluate_batch("Screening day-1 baseline", extra_baselines,
                                           self.options.search_rollouts, 0))
            screened = {policy: screened[policy] for policy in policies if policy in screened}
        leader = max(screened.values(), key=self._rank).policy
        nearby = sorted({starts[0], leader.protection_start,
                         max(starts[0], leader.protection_start-1)}) if starts else []
        refinements = {}
        for day in nearby:
            for reserve in (.25, .5, .75):
                policy = Policy(day, reserve, leader.workload_fraction)
                refinements[policy] = None
        if 1 in self.floors and 2 in self.floors and starts:
            for day in nearby:
                for a_start, b_start in ((day, leader.protection_start),
                                         (leader.protection_start, day)):
                    policy = Policy(a_start, 1., leader.workload_fraction, b_start)
                    if policy not in screened and policy not in refinements:
                        refinements[policy] = None
        screened.update(evaluate_batch("Refining protection policies", refinements,
                                       self.options.search_rollouts, 0))
        ranked = sorted(screened.values(), key=self._rank, reverse=True)
        finalists = dict.fromkeys([*(r.policy for r in ranked[:4]), *baseline])
        validated = evaluate_batch("Validating finalist policies", finalists,
                                   self.options.validation_rollouts, self.options.search_rollouts,
                                   trace_for_policy)
        return self._plan_result(
            max(validated.values(), key=self._rank),
            max((validated[p] for p in baseline), key=self._rank),
            len(screened),
        )

    def _plan_result(self, adaptive, day_one, candidates):
        return Plan(
            adaptive, day_one,
            self.days, self.initial_allowance, self.remaining, self.sizes,
            self.snapshot.source_fingerprint, candidates,
            self.scheduler.memory.engine_version, self.scheduler.grades.model_id,
            self.scheduler.grades.model_version, self.options.follow_up_depth,
        )
