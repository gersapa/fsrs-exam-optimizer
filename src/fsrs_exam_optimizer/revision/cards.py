"""Paired, full-attendance per-card traces behind a strategy comparison.

A deterministic sample of cards per tier is replayed under regular FSRS and the
optimizer on paired seeds, so the page can show exactly which ratings moved a
card's exam-day recall.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from random import Random
from statistics import mean

from ..contracts.models import CardMemoryState, Rating
from ..contracts.policy_ids import PolicyId
from ..contracts.revision import (
    RevisionAlternative,
    RevisionCardComparisonResult,
    RevisionCardSnapshot,
    RevisionCardStrategyTrace,
    RevisionCardTimeline,
    RevisionTierTraceSummary,
    RevisionTimelineAttempt,
)
from ..domain.objective import terminal_recall
from .planner import RevisionPlanner
from .scheduler import Attempt

COMPARED_STRATEGIES: tuple[PolicyId, ...] = (
    PolicyId.REGULAR_FSRS,
    PolicyId.FULLY_OPTIMIZED,
)


class RevisionCardComparison:
    """Sample cards once, then trace them under each compared strategy."""

    def __init__(
        self,
        planner: RevisionPlanner,
        seed: int,
        *,
        sample_per_tier: int,
    ) -> None:
        self.planner = planner
        self.scheduler = planner.scheduler
        self.start = planner.scenario.plan_start_at
        self.exam = planner.scenario.exam_at
        self.seed = seed
        pools: dict[int, list[CardMemoryState]] = {tier: [] for tier in (1, 2, 3)}
        for card_id, card in planner.cards.items():
            if card_id in self.scheduler.existing_ids:
                pools[self.scheduler.tiers[card_id]].append(card)
        self.cards: dict[str, CardMemoryState] = {
            card.card_id: card
            for tier, pool in pools.items()
            for card in Random(f"card-comparison:{seed}:{tier}").sample(
                pool, min(sample_per_tier, len(pool))
            )
        }
        self.traces: dict[PolicyId, StrategyTrace] = {}

    def recall(self, card: CardMemoryState, at: datetime) -> float:
        return terminal_recall(
            card,
            at,
            self.scheduler.snapshot.presets[card.preset_id],
            self.scheduler.memory,
        )

    def new_trace(self, strategy: PolicyId) -> StrategyTrace:
        """A fresh trace; the caller keeps it and passes ``trace.rollout`` down."""
        return StrategyTrace(self, strategy)

    def register(self, strategy: PolicyId, trace: StrategyTrace) -> None:
        """Bind the trace that produced a strategy's headline alternative."""
        self.traces[strategy] = trace

    def result(
        self,
        regular: RevisionAlternative,
        optimized: RevisionAlternative,
    ) -> RevisionCardComparisonResult:
        alternatives = {
            PolicyId.REGULAR_FSRS: regular,
            PolicyId.FULLY_OPTIMIZED: optimized,
        }
        traces = {
            policy: self.traces[policy] for policy in COMPARED_STRATEGIES
        }
        cards = tuple(
            RevisionCardSnapshot(
                card_id=card_id,
                tier=self.scheduler.tiers[card_id],
                starting_recall=self.recall(card, self.start),
                stability_days=card.stability,
                difficulty=card.difficulty,
                original_due=card.due_at.isoformat() if card.due_at else None,
                strategies=tuple(
                    (policy, traces[policy].card_result(card_id))
                    for policy in COMPARED_STRATEGIES
                ),
            )
            for card_id, card in self.cards.items()
        )
        tiers: list[RevisionTierTraceSummary] = []
        for index in range(3):
            summaries: list[tuple[PolicyId, float, float, float]] = []
            for policy in COMPARED_STRATEGIES:
                full = next(
                    forecast
                    for forecast in alternatives[policy].forecasts
                    if forecast.pattern == "full"
                )
                cohort = full.tiers[index].existing
                summaries.append(
                    (
                        policy,
                        cohort.cards,
                        cohort.expected_recalls,
                        mean(
                            run[index + 1] for run in traces[policy].tier_attempts
                        ),
                    )
                )
            tiers.append(RevisionTierTraceSummary(tuple(summaries)))
        regular_trace = traces[PolicyId.REGULAR_FSRS]
        return RevisionCardComparisonResult(
            sample_seed=self.seed,
            example_seed=regular_trace.first_seed,
            rollouts=len(regular_trace.tier_attempts),
            start=self.start.isoformat(),
            exam=self.exam.isoformat(),
            cards=cards,
            tiers=tuple(tiers),
        )

    def timeline(
        self, initial: CardMemoryState, events: Sequence[tuple[Attempt, Rating, CardMemoryState]]
    ) -> RevisionCardTimeline:
        points: list[tuple[str, float]] = []
        attempts: list[RevisionTimelineAttempt] = []
        card = initial
        cursor = self.start
        for attempt, grade, updated in events:
            while cursor < attempt.at:
                points.append((cursor.isoformat(), self.recall(card, cursor)))
                cursor += timedelta(days=1)
            before = self.recall(card, attempt.at)
            after = self.recall(updated, attempt.at)
            at = attempt.at.isoformat()
            points.extend(((at, before), (at, after)))
            attempts.append(
                RevisionTimelineAttempt(
                    at=at,
                    rating=grade.name.title(),
                    state=attempt.state.name.lower(),
                    before=before,
                    after=after,
                )
            )
            card = updated
        while cursor < self.exam:
            points.append((cursor.isoformat(), self.recall(card, cursor)))
            cursor += timedelta(days=1)
        points.append((self.exam.isoformat(), self.recall(card, self.exam)))
        return RevisionCardTimeline(tuple(points), tuple(attempts))


class StrategyTrace:
    """Collects per-rollout attempts for one compared strategy."""

    def __init__(self, comparison: RevisionCardComparison, strategy: PolicyId) -> None:
        self.comparison = comparison
        self.strategy = strategy
        self.first_seed: int | None = None
        self.tier_attempts: list[Counter[int]] = []
        self.samples: defaultdict[str, list[tuple[float, int, float]]] = defaultdict(list)
        self.timelines: dict[str, RevisionCardTimeline] = {}

    def rollout(self, seed: int) -> RolloutTrace:
        if self.first_seed is None:
            self.first_seed = seed
        return RolloutTrace(self, seed == self.first_seed)

    def card_result(self, card_id: str) -> RevisionCardStrategyTrace:
        recall, attempts, gap = zip(*self.samples[card_id], strict=True)
        return RevisionCardStrategyTrace(
            recall=mean(recall),
            attempts=mean(attempts),
            days_since_review=mean(gap),
            timeline=self.timelines[card_id],
        )


class RolloutTrace:
    """Records attempts for one seed; only the first seed keeps the full timeline."""

    def __init__(self, strategy: StrategyTrace, first: bool) -> None:
        self.strategy = strategy
        self.comparison = strategy.comparison
        self.first = first
        self.events: defaultdict[str, list[tuple[Attempt, Rating, CardMemoryState]]] = (
            defaultdict(list)
        )
        self.attempts: Counter[str] = Counter()
        self.tier_attempts: Counter[int] = Counter()

    def record(self, attempt: object, grade: Rating, card: CardMemoryState) -> None:
        if not isinstance(attempt, Attempt):
            raise TypeError("trace attempts must be revision Attempt values")
        if attempt.card_id in self.comparison.scheduler.existing_ids:
            self.tier_attempts[attempt.tier] += 1
        if attempt.card_id in self.comparison.cards:
            self.attempts[attempt.card_id] += 1
            if self.first:
                self.events[attempt.card_id].append((attempt, grade, card))

    def finish(self, final_cards: Mapping[str, CardMemoryState]) -> None:
        comparison = self.comparison
        self.strategy.tier_attempts.append(self.tier_attempts)
        for card_id, initial in comparison.cards.items():
            card = final_cards[card_id]
            last_review = card.last_review_at
            gap = (
                (comparison.exam.timestamp() - last_review.timestamp()) / 86400
                if last_review is not None
                else 0.0
            )
            self.strategy.samples[card_id].append(
                (
                    comparison.recall(card, comparison.exam),
                    self.attempts[card_id],
                    gap,
                )
            )
            if self.first:
                self.strategy.timelines[card_id] = comparison.timeline(
                    initial, self.events[card_id]
                )
