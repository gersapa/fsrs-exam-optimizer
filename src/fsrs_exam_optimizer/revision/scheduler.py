"""Adaptive greedy scheduling for exam-day recall per attempt.

The scheduler ranks every candidate card by the expected exam-day recall it adds
divided by the attempts it consumes, then fills one study day under the attempt
cap, protection quotas, and new-card rules. Previews and live sessions share the
same scoring and transition code so a plan is reproducible from its inputs.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from heapq import heappop, heappush

from ..contracts.models import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    Rating,
    Transition,
)
from ..domain.expectation import normalized_grade_distribution
from ..domain.objective import terminal_recall
from ..domain.state import card_after
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel

FOLLOW_UP: tuple[CardState, ...] = (CardState.LEARNING, CardState.RELEARNING)
_MAX_CONTINUATION_ATTEMPTS = 12


@dataclass(frozen=True, slots=True)
class Attempt:
    """One offered rating: the card, its tier, the instant, and the card state."""

    card_id: str
    tier: int
    at: datetime
    state: CardState


@dataclass(frozen=True, slots=True)
class CohortTotals:
    """Starting recall totals per tier, split by existing and newly started cards."""

    existing: defaultdict[int, float]
    new: defaultdict[int, float]
    new_counts: Counter[int]
    weighted_existing: defaultdict[int, float]
    weighted_new: defaultdict[int, float]


class ScoreCache:
    """Memo for card scores that callers can introspect and pre-fill.

    Process-parallel scoring must only dispatch cache misses: a plan search
    re-scores the same card at the same instant under many candidate policies,
    so most lookups hit. The previous opaque ``lru_cache`` made every parallel
    batch recompute work the serial path reused.
    """

    __slots__ = ("_func", "_maxsize", "_data")

    def __init__(self, func: Callable[[CardMemoryState, datetime, datetime], float],
                 maxsize: int) -> None:
        self._func = func
        self._maxsize = maxsize
        self._data: dict[tuple[CardMemoryState, datetime, datetime], float] = {}

    def __call__(self, card: CardMemoryState, at: datetime, end: datetime) -> float:
        key = (card, at, end)
        value = self._data.get(key)
        if value is not None:
            return value
        if len(self._data) >= self._maxsize:
            self._data.pop(next(iter(self._data)))
        value = self._func(card, at, end)
        self._data[key] = value
        return value

    def __contains__(self, key: tuple[CardMemoryState, datetime, datetime]) -> bool:
        return key in self._data

    def __getitem__(self, key: tuple[CardMemoryState, datetime, datetime]) -> float:
        return self._data[key]

    def __setitem__(
        self, key: tuple[CardMemoryState, datetime, datetime], value: float
    ) -> None:
        if key not in self._data and len(self._data) >= self._maxsize:
            self._data.pop(next(iter(self._data)))
        self._data[key] = value

    def __len__(self) -> int:
        return len(self._data)


class AdaptiveScheduler:
    """Reuse the same scoring and grade transitions in previews and live sessions."""

    def __init__(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        memory: MemoryModel,
        grades: GradeModel,
        tiers: Mapping[str, int],
        attempt_seconds: int,
        *,
        existing_ids: Iterable[str] | None = None,
        deck_factors: Iterable[tuple[str, float]] = (),
        calendar: CalendarPort | None = None,
    ) -> None:
        self.snapshot = snapshot
        self.scenario = scenario
        self.memory = memory
        self.grades = grades
        self.tiers = dict(tiers)
        self.deck_factors = dict(deck_factors)
        self.calendar = calendar
        self.existing_ids: frozenset[str] = (
            frozenset(card.card_id for card in snapshot.cards if card.state != CardState.NEW)
            if existing_ids is None
            else frozenset(existing_ids)
        )
        self.duration = timedelta(seconds=attempt_seconds)
        self.recall: Callable[[CardMemoryState], float] = lru_cache(maxsize=150_000)(
            self._recall
        )
        self.score: ScoreCache = ScoreCache(self._score, maxsize=200_000)
        self.batch_scorer: (
            Callable[[Sequence[CardMemoryState], datetime, datetime], Iterable[float]] | None
        ) = None

    def _recall(self, card: CardMemoryState) -> float:
        return terminal_recall(
            card,
            self.scenario.exam_at,
            self.snapshot.presets[card.preset_id],
            self.memory,
        )

    def distribution(
        self, card: CardMemoryState, at: datetime
    ) -> tuple[tuple[Rating, float], ...]:
        return normalized_grade_distribution(
            card,
            at,
            self.snapshot.presets[card.preset_id],
            self.memory,
            self.grades,
            card.last_rating,
        )

    def apply(self, card: CardMemoryState, at: datetime, rating: Rating) -> CardMemoryState:
        move: Transition = self.memory.review(
            card, rating, at, self.snapshot.presets[card.preset_id]
        )
        lapsed = int(card.state == CardState.REVIEW and rating == Rating.AGAIN)
        return card_after(
            card, at, move,
            suspended=card.suspended,
            buried=card.buried,
            lapses=card.lapses + lapsed,
        )

    def _score(self, card: CardMemoryState, at: datetime, end: datetime) -> float:
        preset = self.snapshot.presets[card.preset_id]
        previews = self.memory.preview(card, at, preset)
        expected_recall = 0.0
        expected_attempts = 0.0
        for grade, probability in self.distribution(card, at):
            child = card_after(card, at, previews[grade])
            attempts = 1
            cursor = at + self.duration
            # Value the first grade distribution with Good follow-up continuations.
            while child.state in FOLLOW_UP and attempts < _MAX_CONTINUATION_ATTEMPTS:
                if child.due_at is not None:
                    cursor = max(cursor, child.due_at)
                if cursor + self.duration > end:
                    break
                child = self.apply(child, cursor, Rating.GOOD)
                attempts += 1
                cursor += self.duration
            expected_recall += probability * self.recall(child)
            expected_attempts += probability * attempts
        return (expected_recall - self.recall(card)) / expected_attempts

    def score_many(
        self, cards: Sequence[CardMemoryState], at: datetime, end: datetime
    ) -> Iterable[float]:
        if self.batch_scorer is not None:
            return self.batch_scorer(cards, at, end)
        return (self.score(card, at, end) for card in cards)

    def expected_rating_gain(self, card: CardMemoryState, at: datetime) -> float:
        """Estimate exam recall gained from one rating at the current instant."""
        preset = self.snapshot.presets[card.preset_id]
        previews = self.memory.preview(card, at, preset)
        gained = sum(
            probability * self.recall(card_after(card, at, previews[grade]))
            for grade, probability in self.distribution(card, at)
        )
        return gained - self.recall(card)

    def session(
        self,
        cards: Mapping[str, CardMemoryState],
        at: datetime,
        end: datetime,
        cap: int,
        weights: Sequence[float],
        floors: Mapping[int, float],
        reserve: Mapping[int, float],
        *,
        starts_left: int = 0,
        eligible_tiers: Sequence[int] = (1, 2, 3),
        initially_seen: Iterable[str] = (),
        discretionary_tiers: Sequence[int] = (1, 2, 3),
        additional_new_tiers: Sequence[int] = (),
        strategy: str = "fully_optimized",
        regular_starts: int = 0,
        new_minimums: Sequence[float] = (0.0, 0.0, 0.0),
        coverage_minimums: Sequence[float] = (0.0, 0.0, 0.0),
        maximize_new_starts: bool = False,
        allowed_new_tiers: Sequence[int] | None = None,
        revision_attempts: dict[str, int] | None = None,
        relearning_thresholds: Mapping[int, int] | None = None,
    ) -> Session:
        return Session(
            self,
            cards,
            at,
            end,
            cap,
            weights,
            floors,
            reserve,
            starts_left,
            eligible_tiers,
            initially_seen,
            discretionary_tiers,
            additional_new_tiers,
            strategy,
            regular_starts,
            new_minimums,
            coverage_minimums,
            maximize_new_starts,
            allowed_new_tiers,
            revision_attempts,
            relearning_thresholds,
        )

    def cohort_totals(self, cards: Mapping[str, CardMemoryState]) -> CohortTotals:
        existing_recall: defaultdict[int, float] = defaultdict(float)
        new_recall: defaultdict[int, float] = defaultdict(float)
        new_counts: Counter[int] = Counter()
        weighted_existing: defaultdict[int, float] = defaultdict(float)
        weighted_new: defaultdict[int, float] = defaultdict(float)
        for card in cards.values():
            tier = self.tiers[card.card_id]
            factor = self.deck_factors.get(card.deck_id or "", 1.0)
            if card.card_id in self.existing_ids:
                recall = self.recall(card)
                existing_recall[tier] += recall
                weighted_existing[tier] += recall * factor
            elif card.state != CardState.NEW:
                recall = self.recall(card)
                new_recall[tier] += recall
                weighted_new[tier] += recall * factor
                new_counts[tier] += 1
        return CohortTotals(
            existing_recall, new_recall, new_counts, weighted_existing, weighted_new
        )


class Session:
    """One study day: offer the next card, rate it, and track the forecast."""

    def __init__(
        self,
        scheduler: AdaptiveScheduler,
        cards: Mapping[str, CardMemoryState],
        at: datetime,
        end: datetime,
        cap: int,
        weights: Sequence[float],
        floors: Mapping[int, float],
        reserve: Mapping[int, float],
        starts_left: int,
        eligible_tiers: Sequence[int],
        initially_seen: Iterable[str],
        discretionary_tiers: Sequence[int],
        additional_new_tiers: Sequence[int],
        strategy: str,
        regular_starts: int,
        new_minimums: Sequence[float],
        coverage_minimums: Sequence[float],
        maximize_new_starts: bool,
        allowed_new_tiers: Sequence[int] | None,
        revision_attempts: dict[str, int] | None = None,
        relearning_thresholds: Mapping[int, int] | None = None,
    ) -> None:
        self.scheduler = scheduler
        self.cards = dict(cards)
        self.now, self.end, self.cap = at, end, cap
        self.weights, self.floors, self.reserve = weights, floors, reserve
        self.starts_left = starts_left
        self.seen: set[str] = set(initially_seen)
        self.used = 0
        self.attempts_by_tier: Counter[int] = Counter()
        self.discretionary_tiers = discretionary_tiers
        self.additional_new_tiers = additional_new_tiers
        self.allowed_new_tiers = allowed_new_tiers
        self.strategy = strategy
        self.revision_attempts = revision_attempts
        self.relearning_thresholds = relearning_thresholds or {}
        self.regular_starts = regular_starts
        self.new_minimums = new_minimums
        self.coverage_minimums = coverage_minimums
        self.maximize_new_starts = maximize_new_starts
        self.intake: list[tuple[datetime, str]] = []
        self.regular: list[tuple[datetime, str]] = []
        self.regular_new: list[tuple[datetime, str]] = []
        self.cohorts = scheduler.cohort_totals(self.cards)
        self.existing_recall = self.cohorts.existing
        self.new_recall = self.cohorts.new
        self.new_counts = self.cohorts.new_counts
        self.forecast: defaultdict[int, float] = defaultdict(float)
        for tier, recall in self.existing_recall.items():
            self.forecast[tier] += recall
        for tier, recall in self.new_recall.items():
            self.forecast[tier] += recall
        self.eligible_tiers = eligible_tiers
        self.pending: list[tuple[datetime, str]] = []
        self.offered: Attempt | None = None
        calendar = scheduler.calendar
        next_day = (
            calendar.day_start(calendar.study_day(at) + timedelta(days=1))
            if calendar is not None
            else at + timedelta(microseconds=1)
        )
        for card_id, card in self.cards.items():
            if card.state in FOLLOW_UP:
                if card.due_at is not None:
                    heappush(self.pending, (card.due_at, card_id))
            elif strategy != "fully_optimized" and card_id not in self.seen:
                due_at = card.due_at
                if card.state == CardState.REVIEW and due_at is not None and due_at < next_day:
                    heappush(self.regular, (due_at, card_id))
                elif (
                    card.state == CardState.NEW
                    and regular_starts
                    and self._start_allowed(card_id)
                ):
                    heappush(self.regular_new, (card.created_at, card_id))
        self.queues: dict[tuple[int, bool], list[tuple[float, str]]] | None = None

    def _start_allowed(self, card_id: str) -> bool:
        return (
            self.allowed_new_tiers is None
            or self.scheduler.tiers[card_id] in self.allowed_new_tiers
        )

    def _build_adaptive_queues(self) -> None:
        scheduler = self.scheduler
        ranks: list[tuple[float, str]] = []
        candidates: list[CardMemoryState] = []
        for card_id, card in self.cards.items():
            tier = scheduler.tiers[card_id]
            if card.state == CardState.NEW and (
                not self.starts_left or not self._start_allowed(card_id)
            ):
                continue
            existing = card_id in scheduler.existing_ids
            eligible = (
                tier in self.discretionary_tiers
                or bool(self.coverage_minimums[tier - 1])
                or (existing and self.reserve.get(tier, 0))
                or (
                    not existing
                    and (
                        tier in self.additional_new_tiers
                        or self.new_minimums[tier - 1]
                    )
                )
            )
            if (
                tier in self.eligible_tiers
                and eligible
                and card.state not in FOLLOW_UP
                and card_id not in self.seen
            ):
                candidates.append(card)
            if (
                self.maximize_new_starts
                and card.state == CardState.NEW
                and card_id not in self.seen
            ):
                self.intake.append((card.created_at, card_id))
        for card, gain in zip(
            candidates, scheduler.score_many(candidates, self.now, self.end), strict=True
        ):
            if gain > 0:
                tier = scheduler.tiers[card.card_id]
                factor = scheduler.deck_factors.get(card.deck_id or "", 1.0)
                ranks.append((-gain * self.weights[tier - 1] * factor, card.card_id))
        self.intake.sort(reverse=True)
        ranks.sort()
        self.queues = {
            (tier, existing): []
            for tier in self.eligible_tiers
            for existing in (True, False)
        }
        for score, card_id in reversed(ranks):
            key = (scheduler.tiers[card_id], card_id in scheduler.existing_ids)
            self.queues[key].append((score, card_id))

    def _regular_choice(self) -> str | None:
        for queue in (self.regular, self.regular_new):
            while queue and queue[0][1] in self.seen:
                heappop(queue)
        if self.regular:
            return self.regular[0][1]
        if self.regular_new and self.regular_starts and self.starts_left:
            return self.regular_new[0][1]
        return None

    def _adaptive_candidates(self) -> dict[tuple[int, bool], tuple[float, str]]:
        if self.queues is None:
            self._build_adaptive_queues()
        assert self.queues is not None
        candidates: dict[tuple[int, bool], tuple[float, str]] = {}
        for key, queue in self.queues.items():
            while queue and (
                queue[-1][1] in self.seen
                or (
                    self.cards[queue[-1][1]].state == CardState.NEW
                    and not self.starts_left
                )
            ):
                queue.pop()
            if queue:
                candidates[key] = queue[-1]
        return candidates

    def _protected_slot(self, tier: int) -> bool:
        return (
            tier in self.floors
            and self.existing_recall[tier] + 1e-8 < self.floors[tier]
            and self.attempts_by_tier[tier] < self.reserve.get(tier, 0)
        )

    def _adaptive_choice(self) -> str | None:
        candidates = self._adaptive_candidates()
        for tier in sorted(self.floors):
            if (tier, True) in candidates and self._protected_slot(tier):
                return candidates[tier, True][1]
        required = [
            value
            for (tier, existing), value in candidates.items()
            if self.forecast[tier] + 1e-8 < self.coverage_minimums[tier - 1]
            or (
                not existing
                and self.new_recall[tier] + 1e-8 < self.new_minimums[tier - 1]
            )
        ]
        if required:
            return min(required)[1]
        if self.maximize_new_starts and self.starts_left:
            while self.intake and self.intake[-1][1] in self.seen:
                self.intake.pop()
            if self.intake:
                return self.intake[-1][1]
        discretionary = [
            value
            for (tier, existing), value in candidates.items()
            if tier in self.discretionary_tiers
            or (not existing and tier in self.additional_new_tiers)
        ]
        return min(discretionary)[1] if discretionary else None

    def _better_relearning_alternative(self, pending: str) -> str | None:
        tier = self.scheduler.tiers[pending]
        threshold = self.relearning_thresholds.get(tier)
        if (
            self.revision_attempts is None
            or threshold is None
            or self.revision_attempts.get(pending, 0) < threshold
            or pending not in self.scheduler.existing_ids
            or self.cards[pending].state != CardState.RELEARNING
            or not self._protected_slot(tier)
        ):
            return None
        candidate = self._adaptive_candidates().get((tier, True))
        if candidate is None:
            return None
        alternative = candidate[1]
        score = self.scheduler.expected_rating_gain
        if (
            score(self.cards[alternative], self.now)
            > max(0.0, score(self.cards[pending], self.now)) + 1e-8
        ):
            return alternative
        return None

    def next(self) -> Attempt | None:
        if self.offered:
            return self.offered
        duration = self.scheduler.duration
        if self.used >= self.cap or self.now + duration > self.end:
            return None
        pending = self.pending[0][1] if self.pending else None
        selected: str | None
        if pending is not None:
            due_at = self.cards[pending].due_at
            if due_at is not None and due_at <= self.now:
                alternative = self._better_relearning_alternative(pending)
                if alternative is not None:
                    # Leave the FSRS state and due time intact for the next eligible session.
                    heappop(self.pending)
                selected = alternative or pending
            else:
                selected = self._next_regular_or_adaptive()
        else:
            selected = self._next_regular_or_adaptive()
        if selected is None:
            if not self.pending:
                return None
            at, pending_id = self.pending[0]
            if at + duration > self.end:
                return None
            self.now = at
            selected = pending_id
        card = self.cards[selected]
        self.offered = Attempt(
            selected, self.scheduler.tiers[selected], self.now, card.state
        )
        return self.offered

    def _next_regular_or_adaptive(self) -> str | None:
        selected = self._regular_choice()
        if selected is None and self.strategy != "regular_fsrs":
            selected = self._adaptive_choice()
        return selected

    def rate(self, attempt: Attempt, rating: int | Rating, *, at: datetime | None = None) -> CardMemoryState:
        if self.offered is None or attempt != self.offered:
            raise ValueError("rating must match the current offered attempt")
        when = attempt.at if at is None else at
        if when < attempt.at or when + self.scheduler.duration > self.end:
            raise ValueError("rating falls outside the remaining session")
        card = self.cards[attempt.card_id]
        child = self.scheduler.apply(card, when, Rating(rating))
        delta = self.scheduler.recall(child) - self.scheduler.recall(card)
        self.forecast[attempt.tier] += delta
        index = 0 if attempt.card_id in self.scheduler.existing_ids else 1
        cohorts = self.cohorts
        cohort = (cohorts.existing, cohorts.new)[index]
        weighted = (cohorts.weighted_existing, cohorts.weighted_new)[index]
        cohort[attempt.tier] += delta
        weighted[attempt.tier] += delta * self.scheduler.deck_factors.get(
            card.deck_id or "", 1.0
        )
        self.cards[attempt.card_id] = child
        if card.state in FOLLOW_UP:
            heappop(self.pending)
        if child.state in FOLLOW_UP:
            if child.due_at is not None:
                heappush(self.pending, (child.due_at, attempt.card_id))
        if card.state == CardState.NEW:
            self.starts_left -= 1
            self.regular_starts = max(0, self.regular_starts - 1)
            self.new_counts[attempt.tier] += 1
        self.seen.add(attempt.card_id)
        self.used += 1
        self.attempts_by_tier[attempt.tier] += 1
        if (
            self.revision_attempts is not None
            and attempt.card_id in self.scheduler.existing_ids
        ):
            self.revision_attempts[attempt.card_id] = (
                self.revision_attempts.get(attempt.card_id, 0) + 1
            )
        self.now = when + self.scheduler.duration
        self.offered = None
        return child
