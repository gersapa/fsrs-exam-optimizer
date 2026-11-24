"""Policy-comparison orchestration and delta arithmetic (POLICY-01).

Only ``NO_REVIEWS`` has a registered evaluator in this slice. Requesting
``REGULAR_FSRS``, ``FSRS_PLUS_OPTIMIZED``, or ``FULLY_OPTIMIZED`` fails closed
with ``UnsupportedCapability`` until POLICY-02..04 register them.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Mapping
from hashlib import sha256
from statistics import stdev
from typing import Protocol

from ..contracts.errors import InvalidScenario, UnsupportedCapability
from ..contracts.models import (
    ExamScenario,
    MemorySnapshot,
)
from ..contracts.policy import (
    COMPARISON_NAMES,
    ComparisonName,
    PairingMethod,
    PolicyComparison,
    PolicyComparisonOptions,
    PolicyComparisonValue,
    PolicyProvenance,
    PolicyResult,
    PolicyUncertainty,
)
from ..contracts.policy_ids import ALL_POLICIES, PolicyId, normalize_policies
from ..domain import total_attempt_capacity
from ..optimizers.monte_carlo import MonteCarloPolicyEvaluator
from ..policies import FsrsPlusOptimizedPolicy, RegularFsrsPolicy
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from ..version import __version__
from .baseline import evaluate_no_extra_reviews
from .policy_runners import SimulatedPolicyEvaluator

_Z_95 = 1.959963984540054

_COMPARISON_PAIRS: Mapping[ComparisonName, tuple[PolicyId, PolicyId]] = {
    "regular_vs_none": (PolicyId.NO_REVIEWS, PolicyId.REGULAR_FSRS),
    "supplemental_vs_regular": (PolicyId.REGULAR_FSRS, PolicyId.FSRS_PLUS_OPTIMIZED),
    "optimized_vs_regular": (PolicyId.REGULAR_FSRS, PolicyId.FULLY_OPTIMIZED),
    "optimized_vs_none": (PolicyId.NO_REVIEWS, PolicyId.FULLY_OPTIMIZED),
    "optimized_vs_supplemental": (
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    ),
}


class PolicyEvaluator(Protocol):
    """Evaluate one policy from one immutable snapshot and scenario."""

    def evaluate(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        policy: PolicyId,
        options: PolicyComparisonOptions,
        *,
        deadline_at: float | None = None,
    ) -> PolicyResult: ...


class NoReviewsEvaluator:
    """Policy A: deterministic no-review projection."""

    def __init__(self, memory_model: MemoryModel, calendar: CalendarPort) -> None:
        self._memory = memory_model
        self._calendar = calendar

    def evaluate(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        policy: PolicyId,
        options: PolicyComparisonOptions,
        *,
        deadline_at: float | None = None,
    ) -> PolicyResult:
        del deadline_at  # deterministic projection has no search to bound
        if policy is not PolicyId.NO_REVIEWS:
            raise InvalidScenario("NoReviewsEvaluator only evaluates NO_REVIEWS")
        forecast = evaluate_no_extra_reviews(snapshot, scenario, self._memory)
        return PolicyResult(
            policy=policy,
            status=forecast.status,
            weighted_recall=forecast.weighted_recall,
            unweighted_recall=forecast.unweighted_recall,
            mean_terminal_recall=forecast.mean_terminal_recall,
            attempts_used=0,
            attempts_allowed=total_attempt_capacity(scenario, self._calendar),
            uncertainty=PolicyUncertainty(method="none", sample_count=0),
            provenance=PolicyProvenance(
                engine_id=forecast.engine_id,
                engine_version=forecast.engine_version,
                memory_model_id=self._memory.engine_id,
                memory_model_version=self._memory.engine_version,
            ),
            warnings=forecast.warnings
            + ("no_reviews_policy: no attempts are made during the preparation period.",),
        )


def default_evaluators(
    memory_model: MemoryModel,
    calendar: CalendarPort,
    grade_model: GradeModel,
    *,
    fuzz_seed: int | None = None,
) -> Mapping[PolicyId, PolicyEvaluator]:
    """Registry available after POLICY-04 (all four policies).

    ``fuzz_seed`` enables the seeded fuzz sensitivity path for the stochastic
    policies; the primary comparison leaves it ``None``.
    """
    return {
        PolicyId.NO_REVIEWS: NoReviewsEvaluator(memory_model, calendar),
        PolicyId.REGULAR_FSRS: SimulatedPolicyEvaluator(
            memory_model,
            grade_model,
            calendar,
            lambda _snapshot, _scenario: RegularFsrsPolicy(),
            evaluator_id=RegularFsrsPolicy.policy_id,
            fuzz_seed=fuzz_seed,
        ),
        PolicyId.FSRS_PLUS_OPTIMIZED: SimulatedPolicyEvaluator(
            memory_model,
            grade_model,
            calendar,
            lambda snapshot, scenario: FsrsPlusOptimizedPolicy(
                snapshot, scenario, memory_model, grade_model=grade_model
            ),
            evaluator_id=FsrsPlusOptimizedPolicy.policy_id,
            fuzz_seed=fuzz_seed,
        ),
        PolicyId.FULLY_OPTIMIZED: MonteCarloPolicyEvaluator(
            memory_model,
            grade_model,
            calendar,
            fuzz_seed=fuzz_seed,
        ),
    }


def run_comparison(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    policies: tuple[str | PolicyId, ...] | list[str | PolicyId],
    *,
    evaluators: Mapping[PolicyId, PolicyEvaluator],
    options: PolicyComparisonOptions | None = None,
    fuzz_preview: bool = False,
    fuzz_seed: int | None = None,
) -> PolicyComparison:
    """Evaluate the requested policies and compute the five differences.

    ``fuzz_preview`` marks the seeded sensitivity path; it must be paired with
    ``fuzz_seed`` and the evaluators must have been built with the same seed.
    """
    resolved_options = options if options is not None else PolicyComparisonOptions()
    if fuzz_seed is not None and fuzz_seed < 0:
        raise InvalidScenario("fuzz_seed must be non-negative")
    if fuzz_preview != (fuzz_seed is not None):
        raise InvalidScenario("fuzz_preview and fuzz_seed must be supplied together")
    selected = normalize_policies(policies)
    missing = [policy for policy in selected if policy not in evaluators]
    if missing:
        names = ", ".join(policy.value for policy in missing)
        raise UnsupportedCapability(
            f"policy implementation not available yet: {names}; "
            "registered policies: "
            + ", ".join(policy.value for policy in evaluators)
        )

    deadline_at = (
        time.monotonic() + resolved_options.deadline_seconds
        if resolved_options.deadline_seconds is not None
        else None
    )
    results = tuple(
        evaluators[policy].evaluate(
            snapshot, scenario, policy, resolved_options, deadline_at=deadline_at
        )
        for policy in selected
    )
    by_policy = {result.policy: result for result in results}
    comparisons: dict[ComparisonName, PolicyComparisonValue | None] = {}
    for name in COMPARISON_NAMES:
        left_policy, right_policy = _COMPARISON_PAIRS[name]
        left = by_policy.get(left_policy)
        right = by_policy.get(right_policy)
        comparisons[name] = (
            None
            if left is None or right is None
            else _comparison_value(name, left, right, resolved_options)
        )

    warnings: list[str] = []
    if len(results) < 2:
        warnings.append(
            "single_policy_comparison: no pairwise differences are available."
        )
    elif len(results) < len(ALL_POLICIES):
        warnings.append(
            "partial_policy_set: results cover "
            + ", ".join(policy.value for policy in selected)
            + "."
        )
    if resolved_options.evaluation_rollouts == 1:
        warnings.append(
            "single_rollout: no Monte Carlo confidence interval is estimated."
        )
    if resolved_options.work_unit_budget is not None:
        warnings.append(
            "work_unit_budget: a per-rollout cap of "
            f"{resolved_options.work_unit_budget} simulated attempt(s) applies to "
            "every stochastic policy."
        )
    if resolved_options.deadline_seconds is not None:
        warnings.append(
            "deadline_seconds: one wall-clock guard of "
            f"{resolved_options.deadline_seconds:g}s is shared across this "
            "comparison; a truncated result is machine-dependent."
        )
    if fuzz_preview:
        warnings.append(
            "fuzz_sensitivity_preview: seeded fuzz draws perturb due dates; this is "
            "a sensitivity check, not the primary comparison. The primary "
            "compare_policies path remains deterministic."
        )

    shared = _shared_conditions_fingerprint(
        snapshot, scenario, resolved_options, fuzz_preview, fuzz_seed
    )
    run_id = _run_id(
        snapshot_fingerprint=snapshot.fingerprint(),
        scenario=scenario,
        policies=selected,
        options=resolved_options,
        results=results,
        fuzz_preview=fuzz_preview,
        fuzz_seed=fuzz_seed,
    )
    return PolicyComparison(
        run_id=run_id,
        scenario_id=scenario.scenario_id,
        snapshot_fingerprint=snapshot.fingerprint(),
        shared_conditions_fingerprint=shared,
        policy_results=results,
        comparisons=comparisons,
        search_seed=resolved_options.search_seed,
        evaluation_seed=resolved_options.evaluation_seed,
        evaluation_rollouts=resolved_options.evaluation_rollouts,
        search_rollouts=resolved_options.search_rollouts,
        pairing=resolved_options.pairing,
        fuzz_preview=fuzz_preview,
        fuzz_seed=fuzz_seed,
        warnings=tuple(warnings),
    )


def _comparison_value(
    name: ComparisonName,
    left: PolicyResult,
    right: PolicyResult,
    options: PolicyComparisonOptions,
) -> PolicyComparisonValue:
    difference = right.weighted_recall - left.weighted_recall
    denominator = left.policy
    relative = (
        difference / left.weighted_recall if left.weighted_recall > 0.0 else None
    )
    return PolicyComparisonValue(
        name=name,
        left=left.policy,
        right=right.policy,
        difference=difference,
        denominator=denominator,
        relative=relative,
        uncertainty=_difference_uncertainty(left, right, difference, options),
    )


def _difference_uncertainty(
    left: PolicyResult,
    right: PolicyResult,
    difference: float,
    options: PolicyComparisonOptions,
) -> PolicyUncertainty:
    left_se = left.uncertainty.standard_error
    right_se = right.uncertainty.standard_error
    left_rollouts = left.rollout_recalls
    right_rollouts = right.rollout_recalls

    if left.uncertainty.method == "none" and right.uncertainty.method == "none":
        return PolicyUncertainty(
            method="none",
            sample_count=0,
            standard_error=0.0,
            ci_low=difference,
            ci_high=difference,
        )

    paired = (
        options.pairing in ("paired_index", "keyed")
        and left_rollouts is not None
        and right_rollouts is not None
        and len(left_rollouts) == len(right_rollouts)
        and len(left_rollouts) >= 2
    )
    if paired:
        assert left_rollouts is not None and right_rollouts is not None
        diffs = [
            right_value - left_value
            for left_value, right_value in zip(left_rollouts, right_rollouts, strict=True)
        ]
        standard_error = stdev(diffs) / math.sqrt(len(diffs))
        method: PairingMethod = options.pairing
        sample_count = len(diffs)
    else:
        if left_se is not None and right_se is not None:
            standard_error = math.sqrt(left_se * left_se + right_se * right_se)
        elif left.uncertainty.method == "none" and right_se is not None:
            standard_error = right_se
        elif right.uncertainty.method == "none" and left_se is not None:
            standard_error = left_se
        else:
            standard_error = None
        method = "independent"
        sample_count = max(left.uncertainty.sample_count, right.uncertainty.sample_count)

    low = None if standard_error is None else difference - _Z_95 * standard_error
    high = None if standard_error is None else difference + _Z_95 * standard_error
    return PolicyUncertainty(
        method=method,
        sample_count=sample_count,
        standard_error=standard_error,
        ci_low=low,
        ci_high=high,
        paired=paired,
    )


def _shared_conditions_fingerprint(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    options: PolicyComparisonOptions,
    fuzz_preview: bool,
    fuzz_seed: int | None,
) -> str:
    payload: dict[str, object] = {
        "snapshot": snapshot.fingerprint(),
        "scenario": scenario.to_dict(),
        "evaluation_seed": options.evaluation_seed,
        "evaluation_rollouts": options.evaluation_rollouts,
        "search_seed": options.search_seed,
        "search_rollouts": options.search_rollouts,
        "pairing": options.pairing,
        "work_unit_budget": options.work_unit_budget,
        "deadline_seconds": options.deadline_seconds,
    }
    if fuzz_preview:
        payload["fuzz_preview"] = True
        payload["fuzz_seed"] = fuzz_seed
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return sha256(encoded.encode("utf-8")).hexdigest()


def _run_id(
    *,
    snapshot_fingerprint: str,
    scenario: ExamScenario,
    policies: tuple[PolicyId, ...],
    options: PolicyComparisonOptions,
    results: tuple[PolicyResult, ...],
    fuzz_preview: bool,
    fuzz_seed: int | None,
) -> str:
    provenance = results[0].provenance if results else None
    grade_provenance = next(
        (
            result.provenance
            for result in results
            if result.provenance.grade_model_id is not None
        ),
        None,
    )
    payload: dict[str, object] = {
        "kind": "policy_comparison",
        "engine": [__version__, "policy_comparison_v1"],
        "snapshot": snapshot_fingerprint,
        "scenario": scenario.to_dict(),
        "policies": [policy.value for policy in policies],
        "options": options.to_dict(),
        "memory": (
            [provenance.memory_model_id, provenance.memory_model_version]
            if provenance is not None
            else None
        ),
        "grade_model": (
            [
                grade_provenance.grade_model_id,
                grade_provenance.grade_model_version,
            ]
            if grade_provenance is not None
            else None
        ),
    }
    if fuzz_preview:
        payload["fuzz_preview"] = True
        payload["fuzz_seed"] = fuzz_seed
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return "cmp-" + sha256(encoded.encode("utf-8")).hexdigest()[:16]


__all__ = [
    "NoReviewsEvaluator",
    "PolicyEvaluator",
    "default_evaluators",
    "run_comparison",
]
