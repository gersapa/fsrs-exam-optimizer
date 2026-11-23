"""Run a policy through the stochastic simulator and aggregate the result."""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from datetime import date
from statistics import stdev

from ..contracts.models import (
    DailyPlan,
    ExamScenario,
    MemorySnapshot,
    PlannedAction,
    ScheduleStatus,
    SimulationResult,
)
from ..contracts.policy import (
    PairingMethod,
    PolicyComparisonOptions,
    PolicyProvenance,
    PolicyResult,
    PolicyUncertainty,
)
from ..contracts.policy_ids import PolicyId
from ..domain import daily_cap, total_attempt_capacity
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from ..ports.policy import Policy
from ..simulation import EventSimulator

_Z_95 = 1.959963984540054


class SimulatedPolicyEvaluator:
    """Evaluate a policy over paired-by-index simulator rollouts."""

    def __init__(
        self,
        memory_model: MemoryModel,
        grade_model: GradeModel,
        calendar: CalendarPort,
        policy_factory: Callable[[MemorySnapshot, ExamScenario], Policy],
        *,
        evaluator_id: str,
        fuzz_seed: int | None = None,
    ) -> None:
        self._memory = memory_model
        self._grades = grade_model
        self._calendar = calendar
        self._factory = policy_factory
        self._evaluator_id = evaluator_id
        self._fuzz_seed = fuzz_seed

    def evaluate(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        policy: PolicyId,
        options: PolicyComparisonOptions,
        *,
        deadline_at: float | None = None,
    ) -> PolicyResult:
        if deadline_at is None and options.deadline_seconds is not None:
            deadline_at = time.monotonic() + options.deadline_seconds
        simulations: list[SimulationResult] = []
        stopped_early = False
        for rollout in range(options.evaluation_rollouts):
            if (
                rollout > 0
                and deadline_at is not None
                and time.monotonic() >= deadline_at
            ):
                stopped_early = True
                break
            simulator = EventSimulator(self._memory, self._grades, self._calendar)
            simulations.append(
                simulator.simulate(
                    snapshot,
                    scenario,
                    self._factory(snapshot, scenario),
                    seed=options.evaluation_seed + rollout,
                    work_unit_budget=options.work_unit_budget,
                    deadline_at=deadline_at,
                    fuzz_seed=(
                        self._fuzz_seed + rollout
                        if self._fuzz_seed is not None
                        else None
                    ),
                )
            )

        recalls = tuple(result.weighted_recall for result in simulations)
        unweighted = tuple(result.unweighted_recall for result in simulations)
        means = tuple(result.mean_terminal_recall for result in simulations)
        attempts_by_day = _mean_attempts_by_day(simulations)
        attempts_used = sum(attempts_by_day.values())
        uncertainty = _policy_uncertainty(recalls, options)
        first = simulations[0]
        truncated = stopped_early or any(result.truncated for result in simulations)
        work_units_used = sum(result.work_units_used for result in simulations)
        work_units_allowed = (
            options.work_unit_budget * len(simulations)
            if options.work_unit_budget is not None
            else None
        )
        warnings = list(first.warnings)
        for result in simulations[1:]:
            for warning in result.warnings:
                if warning not in warnings:
                    warnings.append(warning)
        if options.evaluation_rollouts > 1:
            warnings.append(
                "representative_rollout_schedule: the daily schedule is from the "
                "first evaluation rollout, not an expected plan."
            )
        if options.work_unit_budget is not None:
            warnings.append(
                "work_unit_budget: per-rollout cap of "
                f"{options.work_unit_budget} simulated attempt(s), applied to every "
                f"policy; total allowed across {len(simulations)} rollout(s) is "
                f"{work_units_allowed}."
            )
        if options.deadline_seconds is not None:
            warnings.append(
                "deadline_seconds: wall-clock guard of "
                f"{options.deadline_seconds:g}s; a deadline-truncated result is "
                "machine-dependent and not reproducible across machines."
            )
        if self._fuzz_seed is not None:
            warnings.append(
                "fuzz_sensitivity_preview: seeded fuzz draws perturb due dates; "
                "this is not the primary comparison."
            )
        if truncated:
            warnings.append(
                "truncated_result: at least one rollout or the evaluation stopped at "
                "a budget; this estimate is partial."
            )

        return PolicyResult(
            policy=policy,
            status=(
                ScheduleStatus.PARTIAL if truncated else first.status
            ),
            weighted_recall=_mean(recalls),
            unweighted_recall=_mean(unweighted),
            mean_terminal_recall=_mean(means),
            attempts_used=attempts_used,
            attempts_allowed=total_attempt_capacity(scenario, self._calendar),
            uncertainty=uncertainty,
            provenance=PolicyProvenance(
                engine_id=first.engine_id,
                engine_version=first.engine_version,
                memory_model_id=first.memory_model_id,
                memory_model_version=first.memory_model_version,
                grade_model_id=first.grade_model_id,
                grade_model_version=first.grade_model_version,
            ),
            attempts_by_day=attempts_by_day,
            daily_schedule=_schedule_from(first, scenario),
            warnings=tuple(warnings),
            rollout_recalls=recalls,
            work_units_used=work_units_used,
            work_units_allowed=work_units_allowed,
        )


def _mean(values: tuple[float, ...]) -> float:
    return sum(values) / len(values)


def _policy_uncertainty(
    recalls: tuple[float, ...],
    options: PolicyComparisonOptions,
) -> PolicyUncertainty:
    count = len(recalls)
    if count < 2:
        return PolicyUncertainty(
            method="independent",
            sample_count=count,
            standard_error=None,
            ci_low=None,
            ci_high=None,
            paired=False,
        )
    standard_error = stdev(recalls) / math.sqrt(count)
    mean = _mean(recalls)
    method: PairingMethod = (
        "paired_index" if options.pairing != "independent" else "independent"
    )
    return PolicyUncertainty(
        method=method,
        sample_count=count,
        standard_error=standard_error,
        ci_low=mean - _Z_95 * standard_error,
        ci_high=mean + _Z_95 * standard_error,
        paired=method == "paired_index",
    )


def _mean_attempts_by_day(
    simulations: list[SimulationResult],
) -> dict[date, int]:
    days: set[date] = set()
    for result in simulations:
        days.update(result.attempts_by_day)
    averages: dict[date, int] = {}
    for day in sorted(days):
        total = sum(result.attempts_by_day.get(day, 0) for result in simulations)
        value = round(total / len(simulations))
        if value:
            averages[day] = value
    return averages


def _schedule_from(
    result: SimulationResult,
    scenario: ExamScenario,
) -> tuple[DailyPlan, ...]:
    plans: list[DailyPlan] = []
    for day, card_ids in sorted(result.actions_by_day.items()):
        actions = tuple(
            PlannedAction(card_id=card_id, priority=index + 1)
            for index, card_id in enumerate(card_ids)
        )
        cap = daily_cap(scenario, day)
        plans.append(
            DailyPlan(
                study_date=day,
                planned_actions=actions,
                expected_attempts=len(actions),
                attempt_cap=cap,
                remaining_budget=None if cap is None else cap - len(actions),
            )
        )
    return tuple(plans)


__all__ = ["SimulatedPolicyEvaluator"]
