"""Deterministic expected-value valuation over the grade model.

The planner and the online greedy selector share these helpers: the archived
heuristic is the immediate marginal gain over the grade distribution
(``docs/architecture/05_MONTE_CARLO_ENGINE.md``), not a single ``Good`` branch.
Everything here integrates probabilities exactly; no sampling or seed is used.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from math import isfinite

from ..contracts.errors import InvalidScenario
from ..contracts.models import (
    CardMemoryState,
    CardState,
    ExamScenario,
    PresetConfig,
    Rating,
)
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from .objective import terminal_recall
from .state import card_after

RATING_ORDER: tuple[Rating, ...] = (
    Rating.AGAIN,
    Rating.HARD,
    Rating.GOOD,
    Rating.EASY,
)
EXPECTATION_MASS_TOLERANCE = 1e-9
MAX_EXPECTATION_ATTEMPTS = 64
MAX_EXPECTATION_NODES = 256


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


@dataclass(frozen=True, slots=True)
class _Node:
    card: CardMemoryState
    at: datetime
    previous_rating: Rating | None
    mass: float
    depth: int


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
    """Integrate one planned episode over the four grade outcomes.

    Returns ``None`` when ``start_at`` is not a legal review instant, matching
    the deterministic Good-path planner. Every retained branch is expanded with
    the authoritative memory model; branches below the mass tolerance, episodes
    that reach a terminal condition, and nodes left after the node cap contribute
    their current terminal recall.
    """
    if card.state is CardState.NEW:
        return None
    if not attempt_instant_legal(
        card, start_at, scenario.exam_at, calendar, allowed_days
    ):
        return None

    stack: list[_Node] = [
        _Node(
            card=card,
            at=start_at,
            previous_rating=previous_rating_for(card),
            mass=1.0,
            depth=0,
        )
    ]
    expected_attempts = 0.0
    expected_recall = 0.0
    pruned_mass = 0.0
    attempts_by_day: dict[date, float] = {}
    node_count = 0
    truncated = False

    while stack and node_count < MAX_EXPECTATION_NODES:
        node = stack.pop()
        node_count += 1
        if node.depth >= MAX_EXPECTATION_ATTEMPTS:
            expected_recall += node.mass * terminal_recall(
                node.card, scenario.exam_at, preset, memory_model
            )
            truncated = True
            continue

        expected_attempts += node.mass
        day = calendar.study_day(node.at)
        attempts_by_day[day] = attempts_by_day.get(day, 0.0) + node.mass

        distribution = normalized_grade_distribution(
            node.card,
            node.at,
            preset,
            memory_model,
            grade_model,
            node.previous_rating,
        )
        children: list[_Node] = []
        for rating, probability in distribution:
            if probability <= 0.0:
                continue
            child_mass = node.mass * probability
            transition = memory_model.review(node.card, rating, node.at, preset)
            child = card_after(node.card, node.at, transition)
            if child_mass < EXPECTATION_MASS_TOLERANCE:
                expected_recall += child_mass * terminal_recall(
                    child, scenario.exam_at, preset, memory_model
                )
                pruned_mass += child_mass
                continue
            if transition.state_after is CardState.REVIEW:
                expected_recall += child_mass * terminal_recall(
                    child, scenario.exam_at, preset, memory_model
                )
                continue
            if not follow_up_instant_legal(
                transition.due_at,
                node.at,
                scenario.exam_at,
                calendar,
                allowed_days,
            ):
                expected_recall += child_mass * terminal_recall(
                    child, scenario.exam_at, preset, memory_model
                )
                continue
            children.append(
                _Node(
                    card=child,
                    at=transition.due_at,
                    previous_rating=rating,
                    mass=child_mass,
                    depth=node.depth + 1,
                )
            )
        # LIFO pops in canonical RATING_ORDER for reproducible accumulation.
        stack.extend(reversed(children))

    if stack:
        truncated = True
        for node in stack:
            expected_recall += node.mass * terminal_recall(
                node.card, scenario.exam_at, preset, memory_model
            )
            pruned_mass += node.mass

    return EpisodeExpectation(
        expected_attempts=expected_attempts,
        expected_final_recall=expected_recall,
        expected_gain=(expected_recall - base_recall) * weight,
        expected_attempts_by_day=tuple(sorted(attempts_by_day.items())),
        pruned_mass=pruned_mass,
        node_count=node_count,
        truncated=truncated,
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
    "EXPECTATION_MASS_TOLERANCE",
    "MAX_EXPECTATION_ATTEMPTS",
    "MAX_EXPECTATION_NODES",
    "EpisodeExpectation",
    "attempt_instant_legal",
    "expected_episode",
    "follow_up_instant_legal",
    "normalized_grade_distribution",
    "one_step_expected_gain",
    "previous_rating_for",
]
