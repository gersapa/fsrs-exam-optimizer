"""Public orchestration contract and serialization."""

from __future__ import annotations

import json

import fsrs_exam_optimizer as optimizer
from fsrs_exam_optimizer import (
    ORCHESTRATION_SCHEMA_VERSION,
    PolicyId,
    ScheduleStatus,
    WorkloadSearchSpace,
    WorkloadTarget,
    optimize_new_card_allocation,
)
from tests.support import make_review_card, make_scenario, make_snapshot

SUBJECT_ID = "11111111-1111-4111-8111-111111111111"


def test_orchestration_names_are_exported() -> None:
    for name in (
        "compare_scenarios",
        "find_minimum_workload",
        "optimize_new_card_allocation",
        "rolling_replan",
        "ProgressLedger",
        "ScenarioComparison",
        "WorkloadFrontier",
        "WorkloadTarget",
        "WorkloadSearchSpace",
        "AllocationResult",
    ):
        assert hasattr(optimizer, name)
    assert ORCHESTRATION_SCHEMA_VERSION == "0.1.0"


def test_allocation_payload_is_serializable() -> None:
    result = optimize_new_card_allocation(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(),
    )
    payload = result.to_dict()
    assert payload["status"] == "unsupported"
    assert payload["schema_version"] == "0.1.0"
    assert payload["warnings"]
    json.dumps(payload)


def test_workload_target_and_space_defaults() -> None:
    target = WorkloadTarget()
    assert target.kind == "delta_expected_cards"
    assert target.policy is PolicyId.FULLY_OPTIMIZED
    assert target.reference_policy is PolicyId.REGULAR_FSRS
    assert WorkloadSearchSpace(0, 500, 100).daily_values()[-1] == 500


def test_status_enum_is_shared() -> None:
    assert ScheduleStatus.UNSUPPORTED.value == "unsupported"
