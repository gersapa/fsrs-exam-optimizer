"""JSON Schema assets for the v1 DTOs.

The schemas are hand-written against the canonical ``to_dict()`` output, allow
additive fields, and are validated against both the illustrative examples and
freshly generated payloads.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from fsrs_exam_optimizer import (
    ORCHESTRATION_SCHEMA_VERSION,
    POLICY_SCHEMA_VERSION,
    SCHEMA_VERSION,
    PolicyComparisonOptions,
    ProgressLedger,
    compare_policies,
    no_extra_reviews,
    optimize_schedule,
)
from tests.support import SUBJECT_ID, make_review_card, make_scenario, make_snapshot

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "docs" / "contracts" / "schemas"
EXAMPLES = ROOT / "docs" / "contracts" / "examples"

EXAMPLE_SCHEMAS = (
    ("snapshot.json", "memory_snapshot.schema.json"),
    ("scenario.json", "exam_scenario.schema.json"),
    ("result.json", "schedule_result.schema.json"),
    ("baseline_forecast.json", "baseline_forecast.schema.json"),
    ("policy_comparison.json", "policy_comparison.schema.json"),
    ("progress_ledger.json", "progress_ledger.schema.json"),
)


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _validate(schema_name: str, payload: dict[str, Any]) -> None:
    schema = _load(SCHEMAS / schema_name)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)


def _snapshot():
    return make_snapshot(
        (
            make_review_card(SUBJECT_ID, stability=6.0),
            make_review_card(
                "44444444-4444-4444-8444-444444444444", stability=12.0
            ),
        ),
        snapshot_id="schema-test-snapshot",
        source_fingerprint="schema-test-source",
    )


@pytest.mark.parametrize("schema_name", [pair[1] for pair in EXAMPLE_SCHEMAS])
def test_schemas_are_valid_json_schema(schema_name: str) -> None:
    Draft202012Validator.check_schema(_load(SCHEMAS / schema_name))


@pytest.mark.parametrize(("example_name", "schema_name"), EXAMPLE_SCHEMAS)
def test_examples_validate_against_their_schema(
    example_name: str, schema_name: str
) -> None:
    _validate(schema_name, _load(EXAMPLES / example_name))


def test_generated_payloads_validate_against_their_schemas() -> None:
    snapshot = _snapshot()
    scenario = make_scenario()
    _validate("memory_snapshot.schema.json", snapshot.to_dict())
    _validate("exam_scenario.schema.json", scenario.to_dict())

    result = optimize_schedule(snapshot, scenario)
    _validate("schedule_result.schema.json", result.to_dict())

    forecast = no_extra_reviews(snapshot, scenario)
    _validate("baseline_forecast.schema.json", forecast.to_dict())

    comparison = compare_policies(
        snapshot,
        scenario,
        options=PolicyComparisonOptions(evaluation_rollouts=2, search_rollouts=1),
    )
    _validate("policy_comparison.schema.json", comparison.to_dict())

    ledger = ProgressLedger(
        current_snapshot_fingerprint=snapshot.fingerprint(),
        completed_review_ids=("log-1", "log-2"),
        attempts_used_by_study_day={date(2026, 11, 22): 2},
        seconds_used_by_study_day={date(2026, 11, 22): 30.5},
        committed_new_cards_by_day={},
    )
    _validate("progress_ledger.schema.json", ledger.to_dict())


def test_schema_versions_match_the_code_constants() -> None:
    snapshot_schema = _load(SCHEMAS / "memory_snapshot.schema.json")
    result_schema = _load(SCHEMAS / "schedule_result.schema.json")
    baseline_schema = _load(SCHEMAS / "baseline_forecast.schema.json")
    comparison_schema = _load(SCHEMAS / "policy_comparison.schema.json")
    ledger_schema = _load(SCHEMAS / "progress_ledger.schema.json")
    assert snapshot_schema["properties"]["schema_version"]["const"] == SCHEMA_VERSION
    assert result_schema["properties"]["schema_version"]["const"] == SCHEMA_VERSION
    assert baseline_schema["properties"]["schema_version"]["const"] == SCHEMA_VERSION
    assert (
        comparison_schema["properties"]["schema_version"]["const"]
        == POLICY_SCHEMA_VERSION
    )
    assert (
        ledger_schema["properties"]["schema_version"]["const"]
        == ORCHESTRATION_SCHEMA_VERSION
    )
