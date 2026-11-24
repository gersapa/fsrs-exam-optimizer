"""Bounded Monte Carlo Policy D: search finite ranking variants, then evaluate.

This is deliberately a finite-policy search, not a claim of a global optimum:
it compares deterministic candidate-ranking modes with independent search
rollouts, then evaluates the selected mode with held-out evaluation seeds.
"""

from __future__ import annotations

import json
import time
from collections.abc import Mapping
from dataclasses import dataclass, replace
from hashlib import sha256

from ..contracts.errors import UnsupportedCapability
from ..contracts.models import (
    NO_EXTRA_REVIEWS,
    ExamScenario,
    MemorySnapshot,
    OptimizerOptions,
    Predictions,
    ScheduleResult,
    ScheduleStatus,
)
from ..contracts.policy import (
    PolicyComparisonOptions,
    PolicyProvenance,
    PolicyResult,
)
from ..contracts.policy_ids import PolicyId
from ..evaluation.baseline import evaluate_no_extra_reviews
from ..evaluation.policy_runners import SimulatedPolicyEvaluator
from ..policies import FullOptimizedPolicy, GreedyGainConfig
from ..policies.greedy_gain import RANK_MODES
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from ..ports.optimizer import OptimizationContext
from ..version import __version__

ENGINE_ID = "monte_carlo_v1"
_SUPPORTED_BASELINE = NO_EXTRA_REVIEWS


@dataclass(frozen=True, slots=True)
class MonteCarloEvaluation:
    result: PolicyResult
    chosen_rank_mode: str
    candidate_recalls: Mapping[str, float]


def _require_supported(scenario: ExamScenario) -> None:
    if scenario.baseline != _SUPPORTED_BASELINE:
        raise UnsupportedCapability(
            "the Monte Carlo engine compares only against the no_extra_reviews baseline"
        )
    if scenario.new_card_policy.mode != "none":
        raise UnsupportedCapability(
            "the Monte Carlo engine does not implement new-card introduction"
        )
    if scenario.daily_time_cap_seconds is not None or scenario.total_time_cap_seconds is not None:
        raise UnsupportedCapability(
            "time caps require a review-duration model; the Monte Carlo engine does "
            "not implement one"
        )


class MonteCarloPolicyEvaluator:
    """Search ranking variants, then evaluate the selected Policy D."""

    engine_id = ENGINE_ID

    def __init__(
        self,
        memory_model: MemoryModel,
        grade_model: GradeModel,
        calendar: CalendarPort,
        *,
        fuzz_seed: int | None = None,
    ) -> None:
        self._memory = memory_model
        self._grades = grade_model
        self._calendar = calendar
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
        return self.evaluate_detailed(
            snapshot, scenario, policy, options, deadline_at=deadline_at
        ).result

    def evaluate_detailed(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        policy: PolicyId,
        options: PolicyComparisonOptions,
        *,
        deadline_at: float | None = None,
    ) -> MonteCarloEvaluation:
        search_seed = (
            options.search_seed
            if options.search_seed is not None
            else options.evaluation_seed + 1_000_003
        )
        search_options = PolicyComparisonOptions(
            evaluation_rollouts=options.search_rollouts,
            search_rollouts=1,
            search_seed=search_seed,
            evaluation_seed=search_seed,
            pairing="independent",
            work_unit_budget=options.work_unit_budget,
            deadline_seconds=options.deadline_seconds,
        )
        candidates: list[tuple[str, PolicyResult]] = []
        for mode in RANK_MODES:
            evaluator = self._evaluator_for(mode)
            candidates.append(
                (
                    mode,
                    evaluator.evaluate(
                        snapshot,
                        scenario,
                        policy,
                        search_options,
                        deadline_at=deadline_at,
                    ),
                )
            )
        # Deterministic tie-break by canonical mode order.
        chosen_mode, _ = max(
            enumerate(candidates),
            key=lambda item: (item[1][1].weighted_recall, -item[0]),
        )[1]
        evaluator = self._evaluator_for(chosen_mode)
        evaluation_options = PolicyComparisonOptions(
            evaluation_rollouts=options.evaluation_rollouts,
            search_rollouts=options.search_rollouts,
            search_seed=search_seed,
            evaluation_seed=options.evaluation_seed,
            pairing=options.pairing,
            work_unit_budget=options.work_unit_budget,
            deadline_seconds=options.deadline_seconds,
        )
        result = evaluator.evaluate(
            snapshot,
            scenario,
            policy,
            evaluation_options,
            deadline_at=deadline_at,
        )
        provenance = PolicyProvenance(
            engine_id=ENGINE_ID,
            engine_version=__version__,
            memory_model_id=result.provenance.memory_model_id,
            memory_model_version=result.provenance.memory_model_version,
            grade_model_id=result.provenance.grade_model_id,
            grade_model_version=result.provenance.grade_model_version,
        )
        warnings = result.warnings + (
            "monte_carlo_best_found: selected rank mode "
            f"{chosen_mode!r} from {len(RANK_MODES)} candidates after "
            f"{options.search_rollouts} search rollout(s); not a global optimum.",
            "monte_carlo_held_out: search seed and evaluation seed are distinct.",
        )
        result = replace(result, provenance=provenance, warnings=warnings)
        return MonteCarloEvaluation(
            result=result,
            chosen_rank_mode=chosen_mode,
            candidate_recalls={
                mode: candidate.weighted_recall for mode, candidate in candidates
            },
        )

    def _evaluator_for(self, mode: str) -> SimulatedPolicyEvaluator:
        return SimulatedPolicyEvaluator(
            self._memory,
            self._grades,
            self._calendar,
            lambda snapshot, scenario: FullOptimizedPolicy(
                snapshot,
                scenario,
                self._memory,
                GreedyGainConfig(rank_mode=mode),  # type: ignore[arg-type]
                grade_model=self._grades,
            ),
            evaluator_id=ENGINE_ID,
            fuzz_seed=self._fuzz_seed,
        )


class MonteCarloOptimizer:
    """`ScheduleOptimizer` implementation for Policy D's Monte Carlo engine."""

    engine_id = ENGINE_ID
    engine_version = __version__

    def __init__(
        self,
        memory_model: MemoryModel,
        grade_model: GradeModel,
        calendar: CalendarPort,
    ) -> None:
        self._memory = memory_model
        self._grades = grade_model
        self._calendar = calendar

    def optimize(self, context: OptimizationContext) -> ScheduleResult:
        scenario = context.scenario
        snapshot = context.snapshot
        _require_supported(scenario)
        options = scenario.optimizer
        evaluation_seed = (
            options.evaluation_seed
            if options.evaluation_seed is not None
            else (options.seed if options.seed is not None else 0)
        )
        search_seed = (
            options.search_seed
            if options.search_seed is not None
            else evaluation_seed + 1_000_003
        )
        comparison_options = PolicyComparisonOptions(
            evaluation_rollouts=options.evaluation_rollouts,
            search_rollouts=options.search_rollouts,
            search_seed=search_seed,
            evaluation_seed=evaluation_seed,
            pairing="paired_index",
            work_unit_budget=options.work_unit_budget,
            deadline_seconds=options.deadline_seconds,
        )
        deadline_at = (
            time.monotonic() + options.deadline_seconds
            if options.deadline_seconds is not None
            else None
        )
        detailed = MonteCarloPolicyEvaluator(
            self._memory, self._grades, self._calendar
        ).evaluate_detailed(
            snapshot,
            scenario,
            PolicyId.FULLY_OPTIMIZED,
            comparison_options,
            deadline_at=deadline_at,
        )
        result = detailed.result
        baseline = evaluate_no_extra_reviews(snapshot, scenario, self._memory)
        selected_cards = {
            action.card_id
            for day in result.daily_schedule
            for action in day.planned_actions
        }
        predictions = Predictions(
            estimate_kind="monte_carlo",
            baseline="no_extra_reviews",
            denominator="all_eligible_cards",
            no_extra_review_weighted_recall=baseline.weighted_recall,
            no_extra_review_unweighted_recall=baseline.unweighted_recall,
            optimized_weighted_recall=result.weighted_recall,
            optimized_unweighted_recall=result.unweighted_recall,
            delta_weighted_recall=result.weighted_recall - baseline.weighted_recall,
            delta_fraction_of_baseline=(
                (result.weighted_recall - baseline.weighted_recall)
                / baseline.weighted_recall
                if baseline.weighted_recall > 0
                else None
            ),
            mean_terminal_recall=result.mean_terminal_recall,
            eligible_cards=baseline.eligible_cards,
            unlearned_cards=baseline.unlearned_cards,
            cards_not_selected=max(0, baseline.eligible_cards - len(selected_cards)),
        )
        snapshot_fingerprint = snapshot.fingerprint()
        run_id = _run_id(
            snapshot_fingerprint=snapshot_fingerprint,
            scenario=scenario,
            options=options,
            search_seed=search_seed,
            evaluation_seed=evaluation_seed,
            chosen_mode=detailed.chosen_rank_mode,
            grade_model_id=self._grades.model_id,
            grade_model_version=self._grades.model_version,
        )
        diagnostics: dict[str, object] = {
            "chosen_rank_mode": detailed.chosen_rank_mode,
            "candidate_recalls": dict(detailed.candidate_recalls),
            "search_rollouts": options.search_rollouts,
            "evaluation_rollouts": options.evaluation_rollouts,
            "search_seed": search_seed,
            "evaluation_seed": evaluation_seed,
            "work_unit_budget": options.work_unit_budget,
            "deadline_seconds": options.deadline_seconds,
            "estimate_kind": "monte_carlo",
            "grade_model_id": self._grades.model_id,
            "grade_model_version": self._grades.model_version,
        }
        grade_label = _grade_model_label(self._grades)
        if grade_label is not None:
            diagnostics["grade_model_label"] = grade_label
        quality: dict[str, object] = {
            "simulation_count": options.evaluation_rollouts,
            "search_rollouts": options.search_rollouts,
            "deterministic_estimate": False,
            "termination_reason": (
                "completed"
                if result.status is not ScheduleStatus.PARTIAL
                else "budget_stop"
            ),
            "truncated": result.status is ScheduleStatus.PARTIAL,
            "grading_model": self._grades.model_id,
            "grading_model_version": self._grades.model_version,
            "budget_model": (
                "work_units"
                if options.work_unit_budget is not None
                else "sampled_attempts"
            ),
            "work_unit_budget": options.work_unit_budget,
            "deadline_seconds": options.deadline_seconds,
            "work_units_used": result.work_units_used,
            "work_units_allowed": result.work_units_allowed,
            "best_found": True,
        }
        if grade_label is not None:
            quality["grading_model_label"] = grade_label
        return ScheduleResult(
            run_id=run_id,
            scenario_id=scenario.scenario_id,
            snapshot_fingerprint=snapshot_fingerprint,
            status=result.status,
            engine_id=self.engine_id,
            engine_version=self.engine_version,
            memory_model_id=self._memory.engine_id,
            memory_model_version=self._memory.engine_version,
            seed=evaluation_seed,
            exam_at=scenario.exam_at,
            daily_plan=result.daily_schedule,
            predictions=predictions,
            warnings=result.warnings,
            diagnostics=diagnostics,
            quality=quality,
        )


def _grade_model_label(grade_model: GradeModel) -> str | None:
    label = getattr(grade_model, "label", None)
    if label is None:
        return None
    return str(getattr(label, "value", label))


def _run_id(
    *,
    snapshot_fingerprint: str,
    scenario: ExamScenario,
    options: OptimizerOptions,
    search_seed: int,
    evaluation_seed: int,
    chosen_mode: str,
    grade_model_id: str,
    grade_model_version: str,
) -> str:
    option_payload: dict[str, object] = {
        "search_rollouts": options.search_rollouts,
        "evaluation_rollouts": options.evaluation_rollouts,
    }
    if options.work_unit_budget is not None:
        option_payload["work_unit_budget"] = options.work_unit_budget
    if options.deadline_seconds is not None:
        option_payload["deadline_seconds"] = options.deadline_seconds
    payload = json.dumps(
        {
            "engine": [ENGINE_ID, __version__],
            "snapshot": snapshot_fingerprint,
            "scenario": scenario.to_dict(),
            "options": option_payload,
            "search_seed": search_seed,
            "evaluation_seed": evaluation_seed,
            "chosen_mode": chosen_mode,
            "grade_model": [grade_model_id, grade_model_version],
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return "mc-" + sha256(payload.encode("utf-8")).hexdigest()[:16]


__all__ = [
    "ENGINE_ID",
    "RANK_MODES",
    "MonteCarloEvaluation",
    "MonteCarloOptimizer",
    "MonteCarloPolicyEvaluator",
]
