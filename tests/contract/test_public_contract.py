"""Public-contract tests: required fields, statuses, serialization."""

from __future__ import annotations

import json

import pytest

import fsrs_exam_optimizer as optimizer
from fsrs_exam_optimizer import (
    MemorySnapshot,
    UnsupportedCapability,
    no_extra_reviews,
    optimize_schedule,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from tests.support import SUBJECT_ID, make_new_card, make_review_card, make_scenario, make_snapshot

RESULT_FIELDS = {
    "schema_version",
    "run_id",
    "scenario_id",
    "snapshot_fingerprint",
    "status",
    "engine_id",
    "engine_version",
    "memory_model_id",
    "memory_model_version",
    "seed",
    "exam_at",
    "daily_plan",
    "predictions",
    "warnings",
    "diagnostics",
    "quality",
}


def _snapshot() -> MemorySnapshot:
    return make_snapshot(
        (
            make_review_card(SUBJECT_ID),
            make_new_card("55555555-5555-4555-8555-555555555555"),
        )
    )


def test_package_version_and_schema_version() -> None:
    assert optimizer.__version__ == "0.1.0"
    assert optimizer.SCHEMA_VERSION == "0.1.0"


def test_result_has_every_contract_field(memory_model: FsrsMemoryModel) -> None:
    payload = optimize_schedule(
        _snapshot(), make_scenario(), memory_model=memory_model
    ).to_dict()
    assert set(payload) == RESULT_FIELDS
    assert payload["status"] in {
        "feasible",
        "infeasible",
        "partial",
        "unsupported",
        "stale",
        "insufficient_data",
    }


def test_result_is_json_serializable(memory_model: FsrsMemoryModel) -> None:
    payload = optimize_schedule(
        _snapshot(), make_scenario(), memory_model=memory_model
    ).to_dict()
    encoded = json.dumps(payload)
    assert "snapshot_fingerprint" in encoded


def test_daily_plan_shape(memory_model: FsrsMemoryModel) -> None:
    result = optimize_schedule(_snapshot(), make_scenario(), memory_model=memory_model)
    assert result.daily_plan
    day = result.daily_plan[0]
    payload = day.to_dict()
    assert {"study_date", "planned_actions", "expected_attempts", "attempt_cap"} <= set(payload)
    action = payload["planned_actions"][0]
    assert {"card_id", "action_type", "priority", "estimated_marginal_gain"} <= set(action)


def test_baseline_forecast_shape(memory_model: FsrsMemoryModel) -> None:
    forecast = no_extra_reviews(_snapshot(), make_scenario(), memory_model=memory_model)
    payload = forecast.to_dict()
    assert payload["engine_id"] == "no_extra_reviews_v1"
    assert payload["baseline"] == "no_extra_reviews"
    assert payload["denominator"] == "all_eligible_cards"
    assert payload["eligible_cards"] == 2
    assert payload["unlearned_cards"] == 1
    assert payload["run_id"].startswith("baseline-")
    assert payload["memory_model_id"] == "fsrs_core"
    assert payload["memory_model_version"] == "0.4.0"
    assert payload["parameter_hashes"]
    json.dumps(payload)


def test_predictions_name_their_baseline_and_denominator(
    memory_model: FsrsMemoryModel,
) -> None:
    result = optimize_schedule(_snapshot(), make_scenario(), memory_model=memory_model)
    payload = result.predictions.to_dict()
    assert payload["baseline"] == "no_extra_reviews"
    assert payload["denominator"] == "all_eligible_cards"
    assert payload["estimate_kind"] == "deterministic_good_proxy"


def test_capability_error_is_typed_and_explicit() -> None:
    with pytest.raises(UnsupportedCapability) as raised:
        optimize_schedule(_snapshot(), make_scenario(), optimizer="not_an_engine")
    assert "not available" in str(raised.value)


def test_public_names_are_exported() -> None:
    for name in (
        "optimize_schedule",
        "no_extra_reviews",
        "MemorySnapshot",
        "ExamScenario",
        "ScheduleResult",
        "UnsupportedCapability",
    ):
        assert hasattr(optimizer, name)
