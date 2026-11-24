"""Public policy-comparison contract and backward compatibility."""

from __future__ import annotations

import json

import fsrs_exam_optimizer as optimizer
from fsrs_exam_optimizer import (
    ALL_POLICIES,
    COMPARISON_NAMES,
    POLICY_SCHEMA_VERSION,
    SCHEMA_VERSION,
    PolicyComparisonOptions,
    PolicyId,
    compare_policies,
    no_extra_reviews,
    optimize_schedule,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from tests.support import SUBJECT_ID, make_review_card, make_scenario, make_snapshot


def _snapshot():  # type: ignore[no-untyped-def]
    return make_snapshot((make_review_card(SUBJECT_ID),))


def test_schema_versions_are_separate() -> None:
    assert SCHEMA_VERSION == "0.1.0"
    assert POLICY_SCHEMA_VERSION == "0.2.0"


def test_compare_policies_default_returns_four(
    memory_model: FsrsMemoryModel,
) -> None:
    comparison = compare_policies(
        _snapshot(),
        make_scenario(),
        options=PolicyComparisonOptions(evaluation_rollouts=2),
        memory_model=memory_model,
    )
    assert comparison.policies == (
        PolicyId.NO_REVIEWS,
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    )
    assert all(
        comparison.comparisons[name] is not None for name in COMPARISON_NAMES
    )
    assert comparison.primary_comparison == "optimized_vs_regular"


def test_three_policy_comparison_shape(memory_model: FsrsMemoryModel) -> None:
    comparison = compare_policies(
        _snapshot(),
        make_scenario(),
        policies=(
            PolicyId.NO_REVIEWS,
            PolicyId.REGULAR_FSRS,
            PolicyId.FSRS_PLUS_OPTIMIZED,
        ),
        memory_model=memory_model,
    )
    payload = comparison.to_dict()
    assert payload["policies"] == [
        "NO_REVIEWS",
        "REGULAR_FSRS",
        "FSRS_PLUS_OPTIMIZED",
    ]
    assert payload["comparisons"]["regular_vs_none"] is not None
    assert payload["comparisons"]["supplemental_vs_regular"] is not None
    assert payload["comparisons"]["optimized_vs_regular"] is None
    json.dumps(payload)


def test_two_policy_comparison_shape(memory_model: FsrsMemoryModel) -> None:
    comparison = compare_policies(
        _snapshot(),
        make_scenario(),
        policies=(PolicyId.NO_REVIEWS, PolicyId.REGULAR_FSRS),
        memory_model=memory_model,
    )
    payload = comparison.to_dict()
    assert payload["policies"] == ["NO_REVIEWS", "REGULAR_FSRS"]
    assert payload["comparisons"]["regular_vs_none"] is not None
    assert payload["comparisons"]["optimized_vs_regular"] is None
    json.dumps(payload)


def test_policy_only_comparison_shape(memory_model: FsrsMemoryModel) -> None:
    comparison = compare_policies(
        _snapshot(),
        make_scenario(),
        policies=(PolicyId.NO_REVIEWS,),
        memory_model=memory_model,
    )
    payload = comparison.to_dict()
    assert payload["schema_version"] == POLICY_SCHEMA_VERSION
    assert payload["policies"] == ["NO_REVIEWS"]
    assert payload["primary_comparison"] == "optimized_vs_regular"
    assert list(payload["comparisons"]) == list(COMPARISON_NAMES)
    assert all(value is None for value in payload["comparisons"].values())
    result = payload["policy_results"][0]
    assert {"policy", "weighted_recall", "attempts_used", "attempts_allowed"} <= set(result)
    assert result["attempts_used"] == 0
    json.dumps(payload)


def test_alias_input_normalizes_to_canonical(memory_model: FsrsMemoryModel) -> None:
    canonical = compare_policies(
        _snapshot(),
        make_scenario(),
        policies=(PolicyId.NO_REVIEWS,),
        memory_model=memory_model,
    )
    aliased = compare_policies(
        _snapshot(),
        make_scenario(),
        policies=("no_extra_reviews",),
        memory_model=memory_model,
    )
    assert aliased.policies == canonical.policies
    assert aliased.run_id == canonical.run_id
    assert aliased.to_dict() == canonical.to_dict()


def test_scenario_contract_is_unchanged(memory_model: FsrsMemoryModel) -> None:
    scenario = make_scenario()
    assert "policies" not in scenario.to_dict()
    baseline = no_extra_reviews(_snapshot(), scenario, memory_model=memory_model)
    result = optimize_schedule(_snapshot(), scenario, memory_model=memory_model)
    assert "policies" not in baseline.to_dict()
    assert "policies" not in result.to_dict()
    assert result.engine_id == "greedy_v2"


def test_public_exports_and_comparison_names() -> None:
    assert tuple(policy.value for policy in ALL_POLICIES) == (
        "NO_REVIEWS",
        "REGULAR_FSRS",
        "FSRS_PLUS_OPTIMIZED",
        "FULLY_OPTIMIZED",
    )
    assert COMPARISON_NAMES == (
        "regular_vs_none",
        "supplemental_vs_regular",
        "optimized_vs_regular",
        "optimized_vs_none",
        "optimized_vs_supplemental",
    )
    for name in (
        "compare_policies",
        "PolicyId",
        "PolicyComparison",
        "PolicyResult",
        "PolicyUncertainty",
        "normalize_policy_id",
    ):
        assert hasattr(optimizer, name)
