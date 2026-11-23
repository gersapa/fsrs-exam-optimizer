"""Orchestration DTO and grid unit tests."""

from __future__ import annotations

import pytest

from fsrs_exam_optimizer import (
    AllocationResult,
    InvalidScenario,
    PolicyId,
    ScenarioComparison,
    ScheduleStatus,
    WorkloadFrontier,
    WorkloadFrontierPoint,
    WorkloadSearchSpace,
    WorkloadTarget,
)


def test_workload_search_space_includes_maximum() -> None:
    assert WorkloadSearchSpace(0, 500, 100).daily_values() == (
        0,
        100,
        200,
        300,
        400,
        500,
    )
    assert WorkloadSearchSpace(10, 25, 10).daily_values() == (10, 20, 25)
    with pytest.raises(InvalidScenario):
        WorkloadSearchSpace(10, 5, 1)
    with pytest.raises(InvalidScenario):
        WorkloadSearchSpace(0, 10, 0)


def test_workload_target_defaults_to_optimizer_vs_regular() -> None:
    target = WorkloadTarget(kind="delta_expected_cards", value=100)
    assert target.policy is PolicyId.FULLY_OPTIMIZED
    assert target.reference_policy is PolicyId.REGULAR_FSRS
    with pytest.raises(InvalidScenario):
        WorkloadTarget(kind="not-a-target")  # type: ignore[arg-type]


def test_frontier_point_serialization() -> None:
    point = WorkloadFrontierPoint(
        daily_attempt_cap=100,
        total_attempt_cap=1000,
        policy_recalls={"NO_REVIEWS": 1.0, "FULLY_OPTIMIZED": 2.0},
        target_value=1.0,
        meets_target=True,
    )
    payload = point.to_dict()
    assert payload["daily_attempt_cap"] == 100
    assert payload["policy_recalls"]["FULLY_OPTIMIZED"] == 2.0


def test_scenario_comparison_requires_unique_ids() -> None:
    class Result:
        def __init__(self, scenario_id: str) -> None:
            self.scenario_id = scenario_id

    with pytest.raises(InvalidScenario):
        ScenarioComparison(
            snapshot_fingerprint="x",
            scenario_results=(Result("same"), Result("same")),  # type: ignore[arg-type]
        )


def test_workload_frontier_serialization() -> None:
    target = WorkloadTarget(kind="final_expected_cards", value=1.0)
    point = WorkloadFrontierPoint(1, 10, {"FULLY_OPTIMIZED": 2.0}, 2.0, True)
    frontier = WorkloadFrontier(
        target=target,
        points=(point,),
        minimum_feasible=point,
        bracket_low=None,
        bracket_high=1,
        status=ScheduleStatus.FEASIBLE,
    )
    payload = frontier.to_dict()
    assert payload["status"] == "feasible"
    assert payload["minimum_feasible"]["daily_attempt_cap"] == 1


def test_allocation_result_requires_reason() -> None:
    with pytest.raises(InvalidScenario):
        AllocationResult(status=ScheduleStatus.UNSUPPORTED, reason="")
    result = AllocationResult(
        status=ScheduleStatus.UNSUPPORTED,
        reason="no pool",
    )
    assert result.to_dict()["status"] == "unsupported"
