"""Deterministic expected-value valuation over the grade model.

The planner and the online greedy selector share these helpers: the archived
heuristic is the immediate marginal gain over the grade distribution
(``docs/architecture/05_MONTE_CARLO_ENGINE.md``), not a single ``Good`` branch.
Everything here integrates probabilities exactly; no sampling or seed is used.

A full branching tree over every later failure would grow exponentially for
relearning loops. The episode valuation therefore grades the first attempt
exactly and follows the deterministic ``Good`` continuation from each outcome:
the first failure's probability and its follow-up workload are counted, while
later failures are left to the simulator and disclosed. This keeps a 25k-card
plan tractable and deterministic. The scheduler's ``_score`` follows the same
Good tail by default but can optionally branch follow-ups over all grades via
``Options.follow_up_depth``; that is a separate valuation from this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from math import isfinite

from .calendar_protocol import CalendarPort
from .errors import InvalidScenario
from .grade_protocol import GradeModel
from .memory_protocol import MemoryModel
from .models import (
    CardMemoryState,
    CardState,
    ExamScenario,
    PresetConfig,
    Rating,
)
from .objective import terminal_recall
from .state import card_after

RATING_ORDER: tuple[Rating, ...] = (
    Rating.AGAIN,
    Rating.HARD,
    Rating.GOOD,
    Rating.EASY,
)
MAX_EXPECTATION_ATTEMPTS = 64


@dataclass(frozen=True, slots=True)
class EpisodeExpectation:
    """Probability-weighted outcome of one planned review episode."""

    expected_attempts: float
    expected_final_recall: float
    expected_gain: float
    expected_attempts_by_day: tuple[tuple[date, float], ...]
    pruned_mass: float
    node_count: int
    truncated: bool
    plan_attempts: tuple[tuple[datetime, date], ...]
    plan_final_recall: float


def previous_rating_for(card: CardMemoryState) -> Rating | None:
    """The plan-time previous rating: only learning states use it."""
    if card.state in (CardState.LEARNING, CardState.RELEARNING):
        return card.last_rating
    return None


def normalized_grade_distribution(
    card: CardMemoryState,
    at: datetime,
    preset: PresetConfig,
    memory_model: MemoryModel,
    grade_model: GradeModel,
    previous_rating: Rating | None,
) -> tuple[tuple[Rating, float], ...]:
    """Validate and normalise one grade distribution without sampling it."""
    probabilities = grade_model.probabilities(
        card, at, preset, memory_model, previous_rating
    )
    values: list[tuple[Rating, float]] = []
    total = 0.0
    for rating in RATING_ORDER:
        try:
            value = float(probabilities[rating])
        except KeyError as exc:
            raise InvalidScenario(
                "grade model omitted a rating probability"
            ) from exc
        if not isfinite(value) or value < 0.0:
            raise InvalidScenario("grade model returned an invalid probability")
        values.append((rating, value))
        total += value
    if total <= 0.0:
        raise InvalidScenario("grade model returned zero total probability")
    return tuple((rating, value / total) for rating, value in values)


def attempt_instant_legal(
    card: CardMemoryState,
    at: datetime,
    exam_at: datetime,
    calendar: CalendarPort,
    allowed_days: set[date],
) -> bool:
    """Whether a planned attempt may start at ``at``."""
    if at >= exam_at or calendar.study_day(at) not in allowed_days:
        return False
    return card.last_review_at is None or at > card.last_review_at


def follow_up_instant_legal(
    next_at: datetime,
    at: datetime,
    exam_at: datetime,
    calendar: CalendarPort,
    allowed_days: set[date],
) -> bool:
    """Whether an episode may continue at a follow-up due instant."""
    return (
        next_at < exam_at
        and next_at > at
        and calendar.study_day(next_at) in allowed_days
    )


def _good_continuation(
    card: CardMemoryState,
    at: datetime,
    *,
    scenario: ExamScenario,
    preset: PresetConfig,
    memory_model: MemoryModel,
    calendar: CalendarPort,
    allowed_days: set[date],
) -> tuple[float, tuple[tuple[datetime, date], ...], bool]:
    """Follow the deterministic Good path from an already-attempted state.

    Returns the terminal recall, the attempt instants and study days, and
    whether the attempt cap stopped the continuation. The first follow-up due
    instant must already be supplied; illegal instants end the continuation.
    """
    current = card
    attempts: list[tuple[datetime, date]] = []
    while len(attempts) < MAX_EXPECTATION_ATTEMPTS:
        if at >= scenario.exam_at or calendar.study_day(at) not in allowed_days:
            break
        if current.last_review_at is not None and at <= current.last_review_at:
            break
        transition = memory_model.review(current, Rating.GOOD, at, preset)
        attempts.append((at, calendar.study_day(at)))
        current = card_after(current, at, transition)
        if transition.state_after is CardState.REVIEW:
            break
        at = transition.due_at
    return (
        terminal_recall(current, scenario.exam_at, preset, memory_model),
        tuple(attempts),
        len(attempts) >= MAX_EXPECTATION_ATTEMPTS,
    )


def expected_episode(
    card: CardMemoryState,
    start_at: datetime,
    *,
    scenario: ExamScenario,
    preset: PresetConfig,
    memory_model: MemoryModel,
    grade_model: GradeModel,
    calendar: CalendarPort,
    allowed_days: set[date],
    base_recall: float,
    weight: float,
) -> EpisodeExpectation | None:
    """Value one planned episode over the first graded attempt.

    The root outcome is integrated over Again/Hard/Good/Easy. Each branch then
    follows the deterministic Good path for its follow-up workload and terminal
    recall, so an Again outcome costs its relearning attempts and is not
    credited as a best-case success. Returns ``None`` when ``start_at`` is not a
    legal review instant, matching the deterministic Good-path planner.
    """
    if card.state is CardState.NEW:
        return None
    if not attempt_instant_legal(
        card, start_at, scenario.exam_at, calendar, allowed_days
    ):
        return None

    root_day = calendar.study_day(start_at)
    distribution = normalized_grade_distribution(
        card,
        start_at,
        preset,
        memory_model,
        grade_model,
        previous_rating_for(card),
    )
    # The published plan is the deterministic Good path; compute it once and
    # reuse the Good branch inside the expectation loop.
    truncated = False
    good_transition = memory_model.review(card, Rating.GOOD, start_at, preset)
    good_child = card_after(card, start_at, good_transition)
    if good_transition.state_after is CardState.REVIEW:
        good_attempts: tuple[tuple[datetime, date], ...] = ()
        good_final_recall = terminal_recall(
            good_child, scenario.exam_at, preset, memory_model
        )
    else:
        good_final_recall, good_attempts, stopped = _good_continuation(
            good_child,
            good_transition.due_at,
            scenario=scenario,
            preset=preset,
            memory_model=memory_model,
            calendar=calendar,
            allowed_days=allowed_days,
        )
        truncated = stopped
    plan_attempts = ((start_at, root_day),) + good_attempts

    expected_recall = 0.0
    expected_attempts = 0.0
    attempts_by_day: dict[date, float] = {}
    for rating, probability in distribution:
        if probability <= 0.0:
            continue
        if rating is Rating.GOOD:
            transition = good_transition
            final_recall = good_final_recall
            continuation = good_attempts
        else:
            transition = memory_model.review(card, rating, start_at, preset)
            child = card_after(card, start_at, transition)
            if transition.state_after is CardState.REVIEW:
                final_recall = terminal_recall(
                    child, scenario.exam_at, preset, memory_model
                )
                continuation = ()
            else:
                final_recall, continuation, stopped = _good_continuation(
                    child,
                    transition.due_at,
                    scenario=scenario,
                    preset=preset,
                    memory_model=memory_model,
                    calendar=calendar,
                    allowed_days=allowed_days,
                )
                truncated = truncated or stopped
        expected_recall += probability * final_recall
        expected_attempts += probability * (1 + len(continuation))
        attempts_by_day[root_day] = attempts_by_day.get(root_day, 0.0) + probability
        for _, day in continuation:
            attempts_by_day[day] = attempts_by_day.get(day, 0.0) + probability

    return EpisodeExpectation(
        expected_attempts=expected_attempts,
        expected_final_recall=expected_recall,
        expected_gain=(expected_recall - base_recall) * weight,
        expected_attempts_by_day=tuple(sorted(attempts_by_day.items())),
        pruned_mass=0.0,
        node_count=1 + len(distribution),
        truncated=truncated,
        plan_attempts=plan_attempts,
        plan_final_recall=good_final_recall,
    )


def one_step_expected_gain(
    card: CardMemoryState,
    at: datetime,
    *,
    scenario: ExamScenario,
    preset: PresetConfig,
    memory_model: MemoryModel,
    grade_model: GradeModel,
    weight: float,
    base_recall: float | None = None,
) -> float:
    """Immediate weighted marginal gain over the grade distribution.

    This is the architecture-05 one-step heuristic used by the online selector:
    it values one attempt and ignores follow-up obligations, which the simulator
    itself will count if they occur.
    """
    if at >= scenario.exam_at:
        return 0.0
    before = (
        terminal_recall(card, scenario.exam_at, preset, memory_model)
        if base_recall is None
        else base_recall
    )
    distribution = normalized_grade_distribution(
        card,
        at,
        preset,
        memory_model,
        grade_model,
        previous_rating_for(card),
    )
    after = 0.0
    for rating, probability in distribution:
        transition = memory_model.review(card, rating, at, preset)
        child = card_after(card, at, transition)
        after += probability * terminal_recall(
            child, scenario.exam_at, preset, memory_model
        )
    return (after - before) * weight


__all__ = [
    "MAX_EXPECTATION_ATTEMPTS",
    "EpisodeExpectation",
    "attempt_instant_legal",
    "expected_episode",
    "follow_up_instant_legal",
    "normalized_grade_distribution",
    "one_step_expected_gain",
    "previous_rating_for",
]
