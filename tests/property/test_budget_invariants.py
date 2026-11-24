"""Property invariants for the work-unit budget and partial results."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from fsrs_exam_optimizer import (
    PolicyComparisonOptions,
    PolicyId,
    Rating,
    ScheduleStatus,
    compare_policies,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.simulation import EventSimulator
from tests.support import (
    DAY_START_HOUR,
    SUBJECT_ID,
    TIME_ZONE,
    FixedGradeModel,
    SequencePolicy,
    make_review_card,
    make_scenario,
    make_snapshot,
)

CALENDAR = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
MODEL = FsrsMemoryModel(CALENDAR, SUBJECT_ID)
CARDS = tuple(
    make_review_card(
        f"0000000{index}-0000-4000-8000-00000000000{index}",
        stability=5.0 + index,
    )
    for index in range(1, 4)
)
SNAPSHOT = make_snapshot(CARDS)
SCENARIO = make_scenario(daily_attempt_cap=50, total_attempt_cap=100)


def _simulator() -> EventSimulator:
    return EventSimulator(MODEL, FixedGradeModel(Rating.GOOD), CALENDAR)


@given(budget=st.integers(1, 20), seed=st.integers(0, 5))
def test_simulator_never_exceeds_the_work_budget(budget: int, seed: int) -> None:
    result = _simulator().simulate(
        SNAPSHOT,
        SCENARIO,
        SequencePolicy([card.card_id for card in CARDS]),
        seed=seed,
        work_unit_budget=budget,
    )
    assert result.work_units_used == result.total_attempts
    assert result.work_units_used <= budget
    if result.truncated:
        assert result.termination_reason == "work_unit_budget"
        assert result.work_units_used == budget
        assert result.status is ScheduleStatus.PARTIAL


def _sequence_policy() -> SequencePolicy:
    return SequencePolicy([card.card_id for card in CARDS])


@given(seed=st.integers(0, 5))
def test_a_generous_budget_matches_the_unbounded_run(seed: int) -> None:
    unbounded = _simulator().simulate(
        SNAPSHOT, SCENARIO, _sequence_policy(), seed=seed
    )
    bounded = _simulator().simulate(
        SNAPSHOT,
        SCENARIO,
        _sequence_policy(),
        seed=seed,
        work_unit_budget=10_000,
    )
    assert bounded == unbounded


@settings(deadline=None)
@given(
    budget=st.integers(1, 20),
    rollouts=st.integers(1, 2),
    seed=st.integers(0, 4),
)
def test_comparison_budget_is_deterministic_and_bounded(
    budget: int, rollouts: int, seed: int
) -> None:
    options = PolicyComparisonOptions(
        evaluation_rollouts=rollouts,
        search_rollouts=1,
        evaluation_seed=seed,
        work_unit_budget=budget,
    )
    first = compare_policies(
        SNAPSHOT, SCENARIO, options=options, memory_model=MODEL
    )
    second = compare_policies(
        SNAPSHOT, SCENARIO, options=options, memory_model=MODEL
    )
    assert first.run_id == second.run_id
    assert first.to_dict() == second.to_dict()

    for result in first.policy_results:
        if result.policy is PolicyId.NO_REVIEWS:
            assert result.status is ScheduleStatus.FEASIBLE
            continue
        assert result.work_units_allowed == budget * rollouts
        assert result.work_units_used is not None
        assert result.work_units_used <= result.work_units_allowed
