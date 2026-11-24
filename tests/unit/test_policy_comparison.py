"""Policy-comparison arithmetic, uncertainty, and registry behavior."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import replace
from statistics import stdev

import pytest

from fsrs_exam_optimizer import (
    ALL_POLICIES,
    InvalidScenario,
    PolicyComparisonOptions,
    PolicyId,
    PolicyProvenance,
    PolicyResult,
    PolicyUncertainty,
    ScheduleStatus,
    UnsupportedCapability,
    compare_policies,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from fsrs_exam_optimizer.adapters.grade_model import ProfileGradeModel
from fsrs_exam_optimizer.contracts.policy import COMPARISON_NAMES
from fsrs_exam_optimizer.evaluation import default_evaluators, run_comparison
from tests.support import SUBJECT_ID, make_review_card, make_scenario, make_snapshot

PROVENANCE = PolicyProvenance(
    engine_id="test",
    engine_version="1",
    memory_model_id="fsrs_core",
    memory_model_version="0.4.1",
    grade_model_id="fixed",
    grade_model_version="1",
)


def _uncertainty(rollouts: tuple[float, ...] | None) -> PolicyUncertainty:
    if not rollouts:
        return PolicyUncertainty(method="none", sample_count=0)
    se = stdev(rollouts) / math.sqrt(len(rollouts))
    mean = sum(rollouts) / len(rollouts)
    return PolicyUncertainty(
        method="paired_index",
        sample_count=len(rollouts),
        standard_error=se,
        ci_low=mean - 1.96 * se,
        ci_high=mean + 1.96 * se,
        paired=True,
    )


def _result(
    policy: PolicyId,
    recall: float,
    *,
    rollouts: tuple[float, ...] | None = None,
    attempts: int = 1,
    allowed: int = 10,
    provenance: PolicyProvenance = PROVENANCE,
) -> PolicyResult:
    return PolicyResult(
        policy=policy,
        status=ScheduleStatus.FEASIBLE,
        weighted_recall=recall,
        unweighted_recall=recall,
        mean_terminal_recall=recall / 3.0,
        attempts_used=attempts,
        attempts_allowed=allowed,
        uncertainty=_uncertainty(rollouts),
        provenance=provenance,
        rollout_recalls=rollouts,
    )


class _FakeEvaluator:
    def __init__(self, results: Mapping[PolicyId, PolicyResult]) -> None:
        self._results = results

    def evaluate(  # type: ignore[no-untyped-def]
        self, snapshot, scenario, policy, options, *, deadline_at=None
    ):
        return self._results[policy]


def _registry(
    values: Mapping[PolicyId, float],
    *,
    provenance: PolicyProvenance = PROVENANCE,
) -> dict:
    return {
        policy: _FakeEvaluator(
            {policy: _result(policy, recall, provenance=provenance)}
        )
        for policy, recall in values.items()
    }


def _comparison(
    values: Mapping[PolicyId, float],
    *,
    provenance: PolicyProvenance = PROVENANCE,
    **overrides: object,
):  # type: ignore[no-untyped-def]
    options = PolicyComparisonOptions(**overrides) if overrides else PolicyComparisonOptions()
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario()
    return run_comparison(
        snapshot,
        scenario,
        tuple(values),
        evaluators=_registry(values, provenance=provenance),
        options=options,
    )


def test_all_five_deltas_and_primary() -> None:
    comparison = _comparison(
        {
            PolicyId.NO_REVIEWS: 10.0,
            PolicyId.REGULAR_FSRS: 12.0,
            PolicyId.FSRS_PLUS_OPTIMIZED: 13.0,
            PolicyId.FULLY_OPTIMIZED: 15.0,
        }
    )
    assert comparison.policies == ALL_POLICIES
    values = comparison.comparisons
    assert values["regular_vs_none"].difference == pytest.approx(2.0)
    assert values["supplemental_vs_regular"].difference == pytest.approx(1.0)
    assert values["optimized_vs_regular"].difference == pytest.approx(3.0)
    assert values["optimized_vs_none"].difference == pytest.approx(5.0)
    assert values["optimized_vs_supplemental"].difference == pytest.approx(2.0)
    assert comparison.primary_comparison == "optimized_vs_regular"
    assert values["optimized_vs_regular"].denominator is PolicyId.REGULAR_FSRS
    assert values["optimized_vs_regular"].relative == pytest.approx(0.25)


def test_negative_results_are_reported() -> None:
    comparison = _comparison(
        {
            PolicyId.NO_REVIEWS: 10.0,
            PolicyId.REGULAR_FSRS: 12.0,
            PolicyId.FSRS_PLUS_OPTIMIZED: 11.0,
            PolicyId.FULLY_OPTIMIZED: 9.0,
        }
    )
    assert comparison.comparisons["optimized_vs_regular"].difference == pytest.approx(-3.0)
    assert comparison.comparisons["supplemental_vs_regular"].difference == pytest.approx(-1.0)


def test_zero_denominator_has_no_relative_value() -> None:
    comparison = _comparison(
        {PolicyId.NO_REVIEWS: 0.0, PolicyId.REGULAR_FSRS: 2.0}
    )
    value = comparison.comparisons["regular_vs_none"]
    assert value.difference == pytest.approx(2.0)
    assert value.relative is None


def test_paired_difference_standard_error() -> None:
    left = (1.0, 2.0, 3.0)
    right = (2.0, 3.0, 5.0)
    registry = {
        PolicyId.REGULAR_FSRS: _FakeEvaluator(
            {PolicyId.REGULAR_FSRS: _result(PolicyId.REGULAR_FSRS, 2.0, rollouts=left)}
        ),
        PolicyId.FULLY_OPTIMIZED: _FakeEvaluator(
            {PolicyId.FULLY_OPTIMIZED: _result(PolicyId.FULLY_OPTIMIZED, 10.0 / 3.0, rollouts=right)}
        ),
    }
    comparison = run_comparison(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(),
        (PolicyId.REGULAR_FSRS, PolicyId.FULLY_OPTIMIZED),
        evaluators=registry,
        options=PolicyComparisonOptions(pairing="paired_index", evaluation_rollouts=3),
    )
    value = comparison.comparisons["optimized_vs_regular"]
    expected = stdev([1.0, 1.0, 2.0]) / math.sqrt(3)
    assert value.uncertainty.method == "paired_index"
    assert value.uncertainty.paired is True
    assert value.uncertainty.standard_error == pytest.approx(expected)


def test_independent_pairing_uses_combined_error() -> None:
    rollouts_left = (1.0, 2.0, 3.0)
    rollouts_right = (2.0, 3.0, 5.0)
    registry = {
        PolicyId.REGULAR_FSRS: _FakeEvaluator(
            {PolicyId.REGULAR_FSRS: _result(PolicyId.REGULAR_FSRS, 2.0, rollouts=rollouts_left)}
        ),
        PolicyId.FULLY_OPTIMIZED: _FakeEvaluator(
            {PolicyId.FULLY_OPTIMIZED: _result(PolicyId.FULLY_OPTIMIZED, 10.0 / 3.0, rollouts=rollouts_right)}
        ),
    }
    comparison = run_comparison(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(),
        (PolicyId.REGULAR_FSRS, PolicyId.FULLY_OPTIMIZED),
        evaluators=registry,
        options=PolicyComparisonOptions(pairing="independent", evaluation_rollouts=3),
    )
    value = comparison.comparisons["optimized_vs_regular"]
    se_left = stdev(rollouts_left) / math.sqrt(3)
    se_right = stdev(rollouts_right) / math.sqrt(3)
    assert value.uncertainty.paired is False
    assert value.uncertainty.standard_error == pytest.approx(
        math.sqrt(se_left * se_left + se_right * se_right)
    )


def test_deterministic_policies_have_zero_error() -> None:
    comparison = _comparison(
        {PolicyId.NO_REVIEWS: 10.0, PolicyId.REGULAR_FSRS: 12.0}
    )
    value = comparison.comparisons["regular_vs_none"]
    assert value.uncertainty.method == "none"
    assert value.uncertainty.standard_error == 0.0
    assert value.uncertainty.ci_low == value.uncertainty.ci_high == pytest.approx(2.0)


def test_single_policy_has_no_comparisons() -> None:
    comparison = _comparison({PolicyId.NO_REVIEWS: 10.0})
    assert comparison.result_for(PolicyId.NO_REVIEWS) is not None
    assert all(value is None for value in comparison.comparisons.values())
    assert any("single_policy" in warning for warning in comparison.warnings)


def test_equal_policies_produce_a_zero_tie() -> None:
    comparison = _comparison(
        {
            PolicyId.NO_REVIEWS: 10.0,
            PolicyId.REGULAR_FSRS: 10.0,
            PolicyId.FSRS_PLUS_OPTIMIZED: 10.0,
            PolicyId.FULLY_OPTIMIZED: 10.0,
        }
    )
    for value in comparison.comparisons.values():
        assert value is not None
        assert value.difference == 0.0
        assert value.relative == 0.0


def test_fully_optimized_can_lose_to_regular_fsrs() -> None:
    comparison = _comparison(
        {
            PolicyId.NO_REVIEWS: 8.0,
            PolicyId.REGULAR_FSRS: 12.0,
            PolicyId.FSRS_PLUS_OPTIMIZED: 12.5,
            PolicyId.FULLY_OPTIMIZED: 9.0,
        }
    )
    primary = comparison.comparisons["optimized_vs_regular"]
    assert primary is not None
    assert primary.difference == pytest.approx(-3.0)


def test_missing_policy_fails_closed_naming_policies() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    with pytest.raises(UnsupportedCapability) as raised:
        run_comparison(
            snapshot,
            make_scenario(),
            ALL_POLICIES,
            evaluators=_registry({PolicyId.NO_REVIEWS: 10.0}),
        )
    message = str(raised.value)
    assert "REGULAR_FSRS" in message
    assert "FSRS_PLUS_OPTIMIZED" in message
    assert "FULLY_OPTIMIZED" in message


def test_default_facade_returns_four_policies(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario()
    comparison = compare_policies(
        snapshot,
        scenario,
        options=PolicyComparisonOptions(evaluation_rollouts=2),
        memory_model=memory_model,
    )
    assert comparison.policies == ALL_POLICIES
    assert all(
        comparison.comparisons[name] is not None for name in COMPARISON_NAMES
    )
    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    assert regular is not None
    assert regular.attempts_used >= 0
    assert regular.rollout_recalls is not None
    assert comparison.shared_conditions_fingerprint


def test_registry_shape_and_default_evaluators(memory_model: FsrsMemoryModel) -> None:
    from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar

    calendar = FsrsCalendar("America/Denver", 4)
    assert set(
        default_evaluators(memory_model, calendar, ProfileGradeModel())
    ) == set(ALL_POLICIES)


def test_run_id_is_deterministic_and_policy_sensitive() -> None:
    values = {
        PolicyId.NO_REVIEWS: 10.0,
        PolicyId.REGULAR_FSRS: 12.0,
    }
    first = _comparison(values)
    second = _comparison(values)
    changed = _comparison({PolicyId.NO_REVIEWS: 10.0})
    assert first.run_id == second.run_id
    assert first.run_id != changed.run_id
    assert first.shared_conditions_fingerprint == second.shared_conditions_fingerprint
    assert first.run_id.startswith("cmp-")


def test_run_id_includes_the_grade_model() -> None:
    values = {
        PolicyId.NO_REVIEWS: 10.0,
        PolicyId.REGULAR_FSRS: 12.0,
    }
    fallback = _comparison(values)
    fitted = _comparison(
        values,
        provenance=replace(
            PROVENANCE,
            grade_model_id="fitted_state_rating_v1",
            grade_model_version="0.1.0",
        ),
    )
    assert fallback.run_id != fitted.run_id


def test_result_validation() -> None:
    with pytest.raises(InvalidScenario):
        _result(PolicyId.NO_REVIEWS, 1.0, attempts=11, allowed=10)
    with pytest.raises(InvalidScenario):
        PolicyComparisonOptions(evaluation_rollouts=0)
    with pytest.raises(InvalidScenario):
        PolicyComparisonOptions(pairing="not-a-method")  # type: ignore[arg-type]
    with pytest.raises(InvalidScenario):
        PolicyResult(
            policy=PolicyId.NO_REVIEWS,
            status=ScheduleStatus.FEASIBLE,
            weighted_recall=1.0,
            unweighted_recall=1.0,
            mean_terminal_recall=1.0,
            attempts_used=0,
            attempts_allowed=None,
            uncertainty=PolicyUncertainty(method="none", sample_count=2),
            provenance=PROVENANCE,
            rollout_recalls=(1.0,),
        )


def test_payload_serializes() -> None:
    comparison = _comparison(
        {
            PolicyId.NO_REVIEWS: 10.0,
            PolicyId.REGULAR_FSRS: 12.0,
            PolicyId.FSRS_PLUS_OPTIMIZED: 13.0,
            PolicyId.FULLY_OPTIMIZED: 15.0,
        }
    )
    payload = comparison.to_dict()
    assert payload["policies"] == [policy.value for policy in ALL_POLICIES]
    assert list(payload["comparisons"]) == list(COMPARISON_NAMES)
    assert payload["primary_comparison"] == "optimized_vs_regular"
    assert payload["schema_version"] == "0.2.0"
    json.dumps(payload)
