"""Adaptive greedy scheduling on the neutral optimizer contracts."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from heapq import heappop, heappush

from .expectation import normalized_grade_distribution
from .fsrs_adapter import FsrsMemoryModel
from .models import CardState, Rating
from .objective import terminal_recall
from .state import card_after

FOLLOW_UP = (CardState.LEARNING, CardState.RELEARNING)


def unseen_score_key(card):
    # For NEW cards the remaining FSRS state is fixed. Built-in scoring ignores
    # identity and selection metadata, which the queues still use for each card.
    return (card.preset_id, card.retention_override, card.created_at, card.due_at)


@dataclass(frozen=True)
class Attempt:
    card_id: str
    tier: int
    at: datetime
    state: CardState


class AdaptiveScheduler:
    """Reuse the same scoring and grade transitions in previews and live sessions."""

    def __init__(self, snapshot, scenario, memory, grades, tiers, attempt_seconds,
                 *, existing_ids=None, deck_factors=(), calendar=None):
        self.snapshot = snapshot
        self.scenario = scenario
        self.memory = memory
        self.uses_native_memory = (type(memory) is FsrsMemoryModel
                                   and getattr(memory, "uses_native_engine", False))
        self.grades = grades
        self.tiers = tiers
        self.deck_factors = dict(deck_factors)
        self.calendar = calendar
        self.existing_ids = (frozenset(card.card_id for card in snapshot.cards
                                      if card.state != CardState.NEW)
                             if existing_ids is None else frozenset(existing_ids))
        self.duration = timedelta(seconds=attempt_seconds)
        self.recall = lru_cache(maxsize=150_000)(self._recall)
        self.score = lru_cache(maxsize=200_000)(self._score)
        self.batch_scorer = None

    def _recall(self, card):
        return terminal_recall(card, self.scenario.exam_at,
                               self.snapshot.presets[card.preset_id], self.memory)

    def distribution(self, card, at):
        return normalized_grade_distribution(
            card, at, self.snapshot.presets[card.preset_id], self.memory,
            self.grades, card.last_rating,
        )

    def apply(self, card, at, rating):
        move = self.memory.review(card, rating, at, self.snapshot.presets[card.preset_id])
        lapsed = int(card.state == CardState.REVIEW and rating == Rating.AGAIN)
        return card_after(card, at, move, suspended=card.suspended,
                          buried=card.buried, lapses=card.lapses + lapsed)

    def _score(self, card, at, end):
        preset = self.snapshot.presets[card.preset_id]
        previews = self.memory.preview(card, at, preset)
        expected_recall = expected_attempts = 0.0
        elapsed_to_exam = None
        for grade, probability in self.distribution(card, at):
            move = previews[grade]
            if (self.uses_native_memory and move.state_after is CardState.REVIEW
                    and move.stability_after is not None):
                if elapsed_to_exam is None:
                    elapsed_to_exam = self.memory.elapsed_study_days(at, self.scenario.exam_at)
                recall = self.memory.review_retrievability(move.stability_after, elapsed_to_exam, preset)
                expected_recall += probability * recall
                expected_attempts += probability
                continue
            child = card_after(card, at, move)
            attempts = 1
            cursor = at + self.duration
            # Value the first grade distribution with Good follow-up continuations.
            while child.state in FOLLOW_UP and attempts < 12:
                cursor = max(cursor, child.due_at)
                if cursor + self.duration > end:
                    break
                child = self.apply(child, cursor, Rating.GOOD)
                attempts += 1
                cursor += self.duration
            expected_recall += probability * self.recall(child)
            expected_attempts += probability * attempts
        return (expected_recall - self.recall(card)) / expected_attempts

    def score_many(self, cards, at, end):
        if self.batch_scorer is not None:
            return self.batch_scorer(cards, at, end)
        return map(lambda card: self.score(card, at, end), cards)

    def score_many_grouping_unseen(self, cards, at, end):
        """Share initial scores when the simulator uses its built-in models."""
        unseen_scores = {}
        for card in cards:
            if card.state is not CardState.NEW:
                yield self.score(card, at, end)
                continue
            key = unseen_score_key(card)
            gain = unseen_scores.get(key)
            if gain is None:
                gain = unseen_scores[key] = self.score(card, at, end)
            yield gain

    def expected_rating_gain(self, card, at):
        """Estimate exam recall gained from one rating at the current instant."""
        preset = self.snapshot.presets[card.preset_id]
        previews = self.memory.preview(card, at, preset)
        return sum(probability * self.recall(card_after(card, at, previews[grade]))
                   for grade, probability in self.distribution(card, at)) - self.recall(card)

    def session(self, cards, at, end, cap, weights, floors, reserve, *, starts_left=0,
                eligible_tiers=(1, 2, 3), initially_seen=(), discretionary_tiers=(1, 2, 3),
                additional_new_tiers=(), strategy="fully_optimized", regular_starts=0,
                new_minimums=(0., 0., 0.), coverage_minimums=(0., 0., 0.),
                maximize_new_starts=False, allowed_new_tiers=None, revision_attempts=None,
                relearning_thresholds=None):
        return Session(self, cards, at, end, cap, weights, floors, reserve,
                       starts_left, eligible_tiers, initially_seen, discretionary_tiers,
                       additional_new_tiers, strategy, regular_starts, new_minimums,
                       coverage_minimums, maximize_new_starts, allowed_new_tiers, revision_attempts,
                       relearning_thresholds)

    def cohort_totals(self, cards):
        existing_recall, new_recall, new_counts = Counter(), Counter(), Counter()
        weighted_existing, weighted_new = Counter(), Counter()
        for card in cards.values():
            tier = self.tiers[card.card_id]
            factor = self.deck_factors.get(card.deck_id, 1.0)
            if card.card_id in self.existing_ids:
                recall = self.recall(card)
                existing_recall[tier] += recall
                weighted_existing[tier] += recall * factor
            elif card.state != CardState.NEW:
                recall = self.recall(card)
                new_recall[tier] += recall
                weighted_new[tier] += recall * factor
                new_counts[tier] += 1
        return existing_recall, new_recall, new_counts, weighted_existing, weighted_new


class Session:
    def __init__(self, scheduler, cards, at, end, cap, weights, floors, reserve,
                 starts_left, eligible_tiers, initially_seen, discretionary_tiers,
                 additional_new_tiers, strategy, regular_starts, new_minimums, coverage_minimums,
                 maximize_new_starts, allowed_new_tiers, revision_attempts=None,
                 relearning_thresholds=None):
        self.scheduler = scheduler
        self.cards = dict(cards)
        self.now, self.end, self.cap = at, end, cap
        self.weights, self.floors, self.reserve = weights, floors, reserve
        self.starts_left = starts_left
        self.seen = set(initially_seen)
        self.used = 0
        self.attempts_by_tier = Counter()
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
        self.intake = []
        self.regular = []
        self.regular_new = []
        self.cohorts = scheduler.cohort_totals(self.cards)
        self.existing_recall, self.new_recall, self.new_counts = self.cohorts[:3]
        self.forecast = self.existing_recall + self.new_recall
        self.eligible_tiers = eligible_tiers
        self.pending = []
        self.offered = None
        next_day = (scheduler.calendar.day_start(scheduler.calendar.study_day(at) + timedelta(days=1))
                    if scheduler.calendar else at + timedelta(microseconds=1))
        for card_id, card in self.cards.items():
            if card.state in FOLLOW_UP:
                heappush(self.pending, (card.due_at, card_id))
            elif strategy != "fully_optimized" and card_id not in self.seen:
                if (card.state == CardState.REVIEW and card.due_at is not None
                        and card.due_at < next_day):
                    heappush(self.regular, (card.due_at, card_id))
                elif (card.state == CardState.NEW and regular_starts
                      and self._start_allowed(card_id)):
                    heappush(self.regular_new, (card.created_at, card_id))
        self.queues = None

    def _start_allowed(self, card_id):
        return (self.allowed_new_tiers is None
                or self.scheduler.tiers[card_id] in self.allowed_new_tiers)

    def _build_adaptive_queues(self):
        scheduler = self.scheduler
        ranks = []
        candidates = []
        for card_id, card in self.cards.items():
            tier = scheduler.tiers[card_id]
            if card.state == CardState.NEW and (not self.starts_left or not self._start_allowed(card_id)):
                continue
            existing = card_id in scheduler.existing_ids
            eligible = (tier in self.discretionary_tiers or self.coverage_minimums[tier - 1] or
                        (existing and self.reserve.get(tier, 0)) or
                        (not existing and (tier in self.additional_new_tiers or self.new_minimums[tier - 1])))
            if (tier in self.eligible_tiers and eligible and card.state not in FOLLOW_UP
                    and card_id not in self.seen):
                candidates.append(card)
            if self.maximize_new_starts and card.state == CardState.NEW and card_id not in self.seen:
                self.intake.append((card.created_at, card_id))
        for card, gain in zip(candidates, scheduler.score_many(candidates, self.now, self.end), strict=True):
            if gain > 0:
                tier = scheduler.tiers[card.card_id]
                factor = scheduler.deck_factors.get(card.deck_id, 1.0)
                ranks.append((-gain * self.weights[tier - 1] * factor, card.card_id))
        self.intake.sort(reverse=True)
        ranks.sort()
        self.queues = {(tier, existing): [] for tier in self.eligible_tiers for existing in (True, False)}
        for score, card_id in reversed(ranks):
            key = (scheduler.tiers[card_id], card_id in scheduler.existing_ids)
            self.queues[key].append((score, card_id))

    def _regular_choice(self):
        for queue in (self.regular, self.regular_new):
            while queue and queue[0][1] in self.seen:
                heappop(queue)
        if self.regular:
            return self.regular[0][1]
        if self.regular_new and self.regular_starts and self.starts_left:
            return self.regular_new[0][1]
        return None

    def _adaptive_candidates(self):
        if self.queues is None:
            self._build_adaptive_queues()
        candidates = {}
        for key, queue in self.queues.items():
            while queue and (queue[-1][1] in self.seen or
                             (self.cards[queue[-1][1]].state == CardState.NEW
                              and not self.starts_left)):
                queue.pop()
            if queue:
                candidates[key] = queue[-1]
        return candidates

    def _protected_slot(self, tier):
        return (tier in self.floors and self.existing_recall[tier] + 1e-8 < self.floors[tier]
                and self.attempts_by_tier[tier] < self.reserve.get(tier, 0))

    def _required_choice(self, candidates):
        for tier in sorted(self.floors):
            if (tier, True) in candidates and self._protected_slot(tier):
                return candidates[tier, True][1]
        required = [value for (tier, existing), value in candidates.items()
                    if self.forecast[tier] + 1e-8 < self.coverage_minimums[tier - 1]
                    or (not existing and self.new_recall[tier] + 1e-8 < self.new_minimums[tier - 1])]
        if required:
            return min(required)[1]
        if self.maximize_new_starts and self.starts_left:
            while self.intake and self.intake[-1][1] in self.seen:
                self.intake.pop()
            if self.intake:
                return self.intake[-1][1]

    def _adaptive_choice(self):
        candidates = self._adaptive_candidates()
        required = self._required_choice(candidates)
        if required is not None:
            return required
        discretionary = [value for (tier, existing), value in candidates.items()
                         if tier in self.discretionary_tiers or
                         (not existing and tier in self.additional_new_tiers)]
        return min(discretionary)[1] if discretionary else None

    def _discretionary_relearning_alternative(self, pending):
        # Only compare discretionary reviews when no required selection takes the slot.
        if self._required_choice(self._adaptive_candidates()) is not None:
            return None
        scheduler = self.scheduler

        def gain(card_id):
            card = self.cards[card_id]
            return (scheduler.expected_rating_gain(card, self.now)
                    * self.weights[scheduler.tiers[card_id] - 1]
                    * scheduler.deck_factors.get(card.deck_id, 1.0))

        best_card = None
        best_gain = max(0., gain(pending)) + 1e-8
        for (tier, _), queue in self.queues.items():
            if tier not in self.discretionary_tiers:
                continue
            for _, card_id in reversed(queue):
                if card_id in self.seen or self.cards[card_id].state != CardState.REVIEW:
                    continue
                candidate_gain = gain(card_id)
                if candidate_gain > best_gain:
                    best_card, best_gain = card_id, candidate_gain
        return best_card

    def _better_relearning_alternative(self, pending):
        tier = self.scheduler.tiers[pending]
        threshold = self.relearning_thresholds.get(tier)
        if (self.revision_attempts is None
                or threshold is None or self.revision_attempts.get(pending, 0) < threshold
                or self.cards[pending].state != CardState.RELEARNING):
            return None
        if tier in self.discretionary_tiers:
            return self._discretionary_relearning_alternative(pending)
        if pending not in self.scheduler.existing_ids or not self._protected_slot(tier):
            return None
        candidate = self._adaptive_candidates().get((tier, True))
        if candidate is None:
            return None
        alternative = candidate[1]
        score = self.scheduler.expected_rating_gain
        if score(self.cards[alternative], self.now) > max(0., score(self.cards[pending], self.now)) + 1e-8:
            return alternative
        return None

    def next(self):
        if self.offered:
            return self.offered
        duration = self.scheduler.duration
        if self.used >= self.cap or self.now + duration > self.end:
            return None
        pending = self.pending[0][1] if self.pending else None
        if pending and self.cards[pending].due_at <= self.now:
            alternative = self._better_relearning_alternative(pending)
            if alternative is not None:
                # Leave the FSRS state and due time intact for the next eligible session.
                heappop(self.pending)
            selected = alternative or pending
        else:
            selected = self._regular_choice()
            if selected is None and self.strategy != "regular_fsrs":
                selected = self._adaptive_choice()
            if selected is None:
                if not pending:
                    return None
                at, selected = self.pending[0]
                if at + duration > self.end:
                    return None
                self.now = at
        card = self.cards[selected]
        self.offered = Attempt(selected, self.scheduler.tiers[selected], self.now, card.state)
        return self.offered

    def rate(self, attempt, rating, *, at=None):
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
        self.cohorts[index][attempt.tier] += delta
        self.cohorts[index + 3][attempt.tier] += delta * self.scheduler.deck_factors.get(card.deck_id, 1.0)
        self.cards[attempt.card_id] = child
        if card.state in FOLLOW_UP:
            heappop(self.pending)
        if child.state in FOLLOW_UP:
            heappush(self.pending, (child.due_at, attempt.card_id))
        if card.state == CardState.NEW:
            self.starts_left -= 1
            self.regular_starts = max(0, self.regular_starts - 1)
            self.new_counts[attempt.tier] += 1
        self.seen.add(attempt.card_id)
        self.used += 1
        self.attempts_by_tier[attempt.tier] += 1
        if self.revision_attempts is not None:
            self.revision_attempts[attempt.card_id] = self.revision_attempts.get(attempt.card_id, 0) + 1
        self.now = when + self.scheduler.duration
        self.offered = None
        return child
