"""Integration: scenario comparison, frontier search, and allocation refusal."""

from __future__ import annotations

import json
from datetime import date

from fsrs_exam_optimizer import (
    PolicyComparisonOptions,
    PolicyId,
    ScheduleStatus,
    WorkloadSearchSpace,
    WorkloadTarget,
    compare_scenarios,
    find_minimum_workload,
    optimize_new_card_allocation,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from tests.support import (
    SUBJECT_ID,
    make_review_card,
    make_scenario,
    make_snapshot,
)


def _snapshot():  # type: ignore[no-untyped-def]
    return make_snapshot((make_review_card(SUBJECT_ID),))


def _options() -> PolicyComparisonOptions:
    return PolicyComparisonOptions(
        evaluation_rollouts=1,
        search_rollouts=1,
        search_seed=5,
        evaluation_seed=6,
    )


def test_compare_scenarios_returns_one_comparison_each(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = _snapshot()
    fingerprint = snapshot.fingerprint()
    scenarios = (
        make_scenario(scenario_id="cap-1", daily_attempt_cap=1, total_attempt_cap=10),
        make_scenario(scenario_id="cap-2", daily_attempt_cap=2, total_attempt_cap=10),
    )
    result = compare_scenarios(
        snapshot,
        scenarios,
        options=_options(),
        memory_model=memory_model,
    )
    assert [item.scenario_id for item in result.scenario_results] == ["cap-1", "cap-2"]
    assert result.result_for("cap-2") is not None
    assert result.snapshot_fingerprint == fingerprint
    for item in result.scenario_results:
        assert item.policies == (
            PolicyId.NO_REVIEWS,
            PolicyId.REGULAR_FSRS,
            PolicyId.FSRS_PLUS_OPTIMIZED,
            PolicyId.FULLY_OPTIMIZED,
        )
        assert all(value is not None for value in item.comparisons.values())
    assert snapshot.fingerprint() == fingerprint
    json.dumps(result.to_dict())


def test_workload_frontier_finds_the_first_feasible_grid_point(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = _snapshot()
    before = snapshot.fingerprint()
    scenario = make_scenario(daily_attempt_cap=0, total_attempt_cap=0)
    frontier = find_minimum_workload(
        snapshot,
        scenario,
        WorkloadTarget(kind="final_expected_cards", value=0.0),
        WorkloadSearchSpace(min_daily_attempts=0, max_daily_attempts=2, step=1),
        options=_options(),
        memory_model=memory_model,
    )
    assert frontier.status is ScheduleStatus.FEASIBLE
    assert frontier.minimum_feasible is not None
    assert frontier.minimum_feasible.daily_attempt_cap == 0
    assert frontier.bracket_high == 0
    assert len(frontier.points) == 3
    assert snapshot.fingerprint() == before


def test_workload_frontier_reports_unattainable_target(
    memory_model: FsrsMemoryModel,
) -> None:
    frontier = find_minimum_workload(
        _snapshot(),
        make_scenario(),
        WorkloadTarget(kind="final_expected_cards", value=10_000_000.0),
        WorkloadSearchSpace(min_daily_attempts=0, max_daily_attempts=1, step=1),
        options=_options(),
        memory_model=memory_model,
    )
    assert frontier.status is ScheduleStatus.INFEASIBLE
    assert frontier.minimum_feasible is None
    assert any("unattainable" in warning for warning in frontier.warnings)


def test_workload_frontier_without_allowed_days(
    memory_model: FsrsMemoryModel,
) -> None:
    scenario = make_scenario(
        allowed_study_dates=(date(2026, 12, 4),),
        blackout_dates=(),
    )
    frontier = find_minimum_workload(
        _snapshot(),
        scenario,
        WorkloadTarget(kind="final_expected_cards", value=0.0),
        WorkloadSearchSpace(0, 1, 1),
        options=_options(),
        memory_model=memory_model,
    )
    assert frontier.status is ScheduleStatus.INFEASIBLE
    assert frontier.points == ()


def test_new_card_allocation_is_typed_unsupported() -> None:
    result = optimize_new_card_allocation(_snapshot(), make_scenario())
    assert result.status is ScheduleStatus.UNSUPPORTED
    assert "no candidate new-card pool" in result.reason
    result_with_pool = optimize_new_card_allocation(
        _snapshot(), make_scenario(), candidate_pool=object()
    )
    assert result_with_pool.status is ScheduleStatus.UNSUPPORTED
    assert "first-learning" in result_with_pool.reason
