"""Canonical policy identifiers and alias normalization."""

from __future__ import annotations

import pytest

from fsrs_exam_optimizer import (
    ALL_POLICIES,
    ExamScenario,
    InvalidScenario,
    PolicyId,
    normalize_policies,
    normalize_policy_id,
)
from fsrs_exam_optimizer.contracts.policy_ids import canonical_policy_order
from tests.support import make_scenario

CANONICAL = (
    PolicyId.NO_REVIEWS,
    PolicyId.REGULAR_FSRS,
    PolicyId.FSRS_PLUS_OPTIMIZED,
    PolicyId.FULLY_OPTIMIZED,
)


def test_canonical_values_and_order() -> None:
    assert tuple(policy.value for policy in PolicyId) == (
        "NO_REVIEWS",
        "REGULAR_FSRS",
        "FSRS_PLUS_OPTIMIZED",
        "FULLY_OPTIMIZED",
    )
    assert ALL_POLICIES == CANONICAL


@pytest.mark.parametrize(
    ("alias", "canonical"),
    [
        ("NO_EXTRA_REVIEWS", PolicyId.NO_REVIEWS),
        ("no_extra_reviews", PolicyId.NO_REVIEWS),
        ("CONTINUE_STANDARD_POLICY", PolicyId.REGULAR_FSRS),
        ("continue_standard_policy", PolicyId.REGULAR_FSRS),
        (PolicyId.FULLY_OPTIMIZED, PolicyId.FULLY_OPTIMIZED),
    ],
)
def test_alias_normalization(alias: str | PolicyId, canonical: PolicyId) -> None:
    assert normalize_policy_id(alias) is canonical


def test_unknown_policy_is_rejected() -> None:
    with pytest.raises(InvalidScenario):
        normalize_policy_id("monte_carlo_v1")
    with pytest.raises(InvalidScenario):
        normalize_policy_id(123)  # type: ignore[arg-type]


def test_policies_are_deduplicated_and_canonically_ordered() -> None:
    assert normalize_policies(
        ["FULLY_OPTIMIZED", "no_extra_reviews", "REGULAR_FSRS", "FULLY_OPTIMIZED"]
    ) == (
        PolicyId.NO_REVIEWS,
        PolicyId.REGULAR_FSRS,
        PolicyId.FULLY_OPTIMIZED,
    )
    with pytest.raises(InvalidScenario):
        normalize_policies([])


def test_canonical_order_helper_rejects_duplicates_and_unknown() -> None:
    with pytest.raises(InvalidScenario):
        canonical_policy_order((PolicyId.NO_REVIEWS, PolicyId.NO_REVIEWS))
    with pytest.raises(InvalidScenario):
        canonical_policy_order(("NOT_A_POLICY",))  # type: ignore[arg-type]


def test_policy_selection_is_not_a_scenario_field() -> None:
    scenario: ExamScenario = make_scenario()
    assert not hasattr(scenario, "policies")
    assert "policies" not in scenario.to_dict()
