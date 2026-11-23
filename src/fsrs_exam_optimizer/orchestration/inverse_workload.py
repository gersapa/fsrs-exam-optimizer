"""Inverse workload search over an ascending daily-attempt grid."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from ..contracts.models import ExamScenario, MemorySnapshot, ScheduleStatus
from ..contracts.orchestration import (
    WorkloadFrontier,
    WorkloadFrontierPoint,
    WorkloadSearchSpace,
    WorkloadTarget,
)
from ..contracts.policy import PolicyComparisonOptions
from ..contracts.policy_ids import PolicyId, normalize_policies
from ..domain import effective_study_days
from ..evaluation.policy_comparison import PolicyEvaluator, run_comparison
from ..ports.calendar import CalendarPort


def _target_value(recalls: Mapping[str, float], target: WorkloadTarget) -> float | None:
    selected = recalls.get(target.policy.value)
    reference = recalls.get(target.reference_policy.value)
    if selected is None:
        return None
    if target.kind == "final_expected_cards":
        return selected
    if reference is None:
        return None
    if target.kind == "delta_expected_cards":
        return selected - reference
    if reference <= 0:
        return None
    return (selected - reference) / reference


def find_minimum_workload(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    target: WorkloadTarget,
    search_space: WorkloadSearchSpace,
    *,
    evaluators: Mapping[PolicyId, PolicyEvaluator],
    options: PolicyComparisonOptions,
    calendar: CalendarPort,
) -> WorkloadFrontier:
    """Find the smallest *evaluated* daily cap meeting the target."""
    days = effective_study_days(scenario, calendar)
    if not days:
        return WorkloadFrontier(
            target=target,
            points=(),
            minimum_feasible=None,
            bracket_low=None,
            bracket_high=None,
            status=ScheduleStatus.INFEASIBLE,
            warnings=(
                "no_allowed_study_days: no workload can be evaluated before the exam.",
            ),
        )
    policies = normalize_policies(
        (PolicyId.NO_REVIEWS, target.reference_policy, target.policy)
    )
    points: list[WorkloadFrontierPoint] = []
    minimum: WorkloadFrontierPoint | None = None
    bracket_low: int | None = None
    bracket_high: int | None = None
    previous_failing: int | None = None
    for daily in search_space.daily_values():
        total = daily * len(days)
        frontier_scenario = replace(
            scenario,
            daily_attempt_cap=daily,
            daily_attempt_caps=None,
            total_attempt_cap=total,
        )
        comparison = run_comparison(
            snapshot,
            frontier_scenario,
            policies,
            evaluators=evaluators,
            options=options,
        )
        recalls = {
            result.policy.value: result.weighted_recall
            for result in comparison.policy_results
        }
        value = _target_value(recalls, target)
        meets = value is not None and value >= target.value
        point = WorkloadFrontierPoint(
            daily_attempt_cap=daily,
            total_attempt_cap=total,
            policy_recalls=recalls,
            target_value=value,
            meets_target=meets,
        )
        points.append(point)
        if meets and minimum is None:
            minimum = point
            bracket_low = previous_failing
            bracket_high = daily
        if not meets:
            previous_failing = daily
    status = (
        ScheduleStatus.FEASIBLE if minimum is not None else ScheduleStatus.INFEASIBLE
    )
    warnings = [
        "evaluated_grid_only: the smallest evaluated feasible cap is reported; "
        "this is not a proven mathematical minimum.",
        "model_based: gains depend on the configured simulator and grade model.",
    ]
    if minimum is None:
        warnings.append(
            "target_unattainable: no evaluated grid point met the declared target."
        )
    return WorkloadFrontier(
        target=target,
        points=tuple(points),
        minimum_feasible=minimum,
        bracket_low=bracket_low,
        bracket_high=bracket_high,
        status=status,
        warnings=tuple(warnings),
    )


__all__ = ["find_minimum_workload"]
