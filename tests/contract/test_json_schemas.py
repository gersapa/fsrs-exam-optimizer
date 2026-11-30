"""JSON Schema assets for the v1 DTOs.

The schemas are hand-written against the canonical ``to_dict()`` output, allow
additive fields, and are validated against both the illustrative examples and
freshly generated payloads.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from fsrs_exam_optimizer import (
    CALIBRATION_SCHEMA_VERSION,
    DEFAULT_REVISION_STRATEGIES,
    DURATION_SCHEMA_VERSION,
    ORCHESTRATION_SCHEMA_VERSION,
    POLICY_SCHEMA_VERSION,
    SCHEMA_VERSION,
    CardState,
    ExamScenario,
    PolicyComparisonOptions,
    ProgressLedger,
    Rating,
    ReviewObservation,
    RevisionRequest,
    SyntheticRevisionCollection,
    WorkloadSearchSpace,
    WorkloadTarget,
    calibrate_grade_model,
    compare_policies,
    compare_policies_fuzz_preview,
    compare_scenarios,
    find_minimum_workload,
    fit_duration_model,
    no_extra_reviews,
    optimize_new_card_allocation,
    optimize_schedule,
    run_revision_simulation,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.behavior.export import (
    CALIBRATION_OBSERVATIONS_SCHEMA,
    load_calibration_observations,
)
from fsrs_exam_optimizer.contracts.models import NewCardPolicy
from fsrs_exam_optimizer.simulation import EventSimulator
from tests.support import (
    DAY_START_HOUR,
    SUBJECT_ID,
    TIME_ZONE,
    FixedGradeModel,
    SequencePolicy,
    make_review_card,
    make_revision_options,
    make_revision_tier,
    make_scenario,
    make_snapshot,
)

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "docs" / "contracts" / "schemas"
EXAMPLES = ROOT / "docs" / "contracts" / "examples"

EXAMPLE_SCHEMAS = (
    ("snapshot.json", "memory_snapshot.schema.json"),
    ("scenario.json", "exam_scenario.schema.json"),
    ("result.json", "schedule_result.schema.json"),
    ("baseline_forecast.json", "baseline_forecast.schema.json"),
    ("policy_comparison.json", "policy_comparison.schema.json"),
    ("policy_comparison_fuzz_preview.json", "policy_comparison.schema.json"),
    ("progress_ledger.json", "progress_ledger.schema.json"),
    ("scenario_comparison.json", "scenario_comparison.schema.json"),
    ("workload_frontier.json", "workload_frontier.schema.json"),
    ("allocation_result.json", "allocation_result.schema.json"),
    ("calibration_report.json", "calibration_report.schema.json"),
    ("duration_model_report.json", "duration_model_report.schema.json"),
    ("review_observation.json", "review_observation.schema.json"),
    ("calibration_observations_export.json", "calibration_observations_export.schema.json"),
    ("simulation_result.json", "simulation_result.schema.json"),
    ("revision_simulation_request.json", "revision_simulation_request.schema.json"),
    ("revision_simulation_result.json", "revision_simulation_result.schema.json"),
)


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _registry() -> Registry:
    resources = []
    for path in sorted(SCHEMAS.glob("*.schema.json")):
        schema = _load(path)
        resources.append((schema["$id"], Resource.from_contents(schema)))
    return Registry().with_resources(resources)


def _validate(schema_name: str, payload: dict[str, Any]) -> None:
    schema = _load(SCHEMAS / schema_name)
    Draft202012Validator(
        schema, registry=_registry(), format_checker=FormatChecker()
    ).validate(payload)


def _calibration_export_payload() -> dict[str, object]:
    base = datetime(2026, 11, 17, tzinfo=UTC)
    observations = [
        ReviewObservation(
            card_id=SUBJECT_ID,
            review_time=base + timedelta(minutes=index),
            study_day=date(2026, 11, 17),
            rating=Rating.GOOD,
            state_before=CardState.REVIEW,
            state_after=CardState.REVIEW,
            sequence=index,
            log_id=f"export-test-{index}",
        ).to_dict()
        for index in range(2)
    ]
    return {
        "schema": CALIBRATION_OBSERVATIONS_SCHEMA,
        "generated_at": "2026-11-18T00:00:00+00:00",
        "source": "real",
        "personalized": False,
        "user_id": "00000000-0000-4000-8000-000000000000",
        "window": {"since": None, "until": None},
        "include_post_reset": False,
        "count": 2,
        "eligible_count": 2,
        "total_count": 2,
        "excluded_post_reset": 0,
        "minimum_data": {
            "minimum_observations": 50,
            "eligible_observations": 2,
            "meets_minimum": False,
        },
        "observations": observations,
        "reset_boundaries": [],
        "real_fitting": {"gated": True, "statement": "real_fitting_gated"},
        "warnings": [],
    }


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

    preview = compare_policies_fuzz_preview(
        snapshot,
        scenario,
        fuzz_seed=7,
        options=PolicyComparisonOptions(evaluation_rollouts=2, search_rollouts=1),
    )
    _validate("policy_comparison.schema.json", preview.to_dict())

    ledger = ProgressLedger(
        current_snapshot_fingerprint=snapshot.fingerprint(),
        completed_review_ids=("log-1", "log-2"),
        attempts_used_by_study_day={date(2026, 11, 22): 2},
        seconds_used_by_study_day={date(2026, 11, 22): 30.5},
        committed_new_cards_by_day={},
    )
    _validate("progress_ledger.schema.json", ledger.to_dict())

    small_options = PolicyComparisonOptions(evaluation_rollouts=1, search_rollouts=1)
    scenario_b = make_scenario(scenario_id="schema-scenario-b", daily_attempt_cap=250)
    scenario_comparison = compare_scenarios(
        snapshot, (scenario, scenario_b), options=small_options
    )
    _validate("scenario_comparison.schema.json", scenario_comparison.to_dict())

    frontier = find_minimum_workload(
        snapshot,
        scenario,
        WorkloadTarget(kind="final_expected_cards", value=0.0),
        WorkloadSearchSpace(min_daily_attempts=0, max_daily_attempts=2, step=1),
        options=small_options,
    )
    _validate("workload_frontier.schema.json", frontier.to_dict())

    allocation = optimize_new_card_allocation(snapshot, scenario)
    _validate("allocation_result.schema.json", allocation.to_dict())

    base = datetime(2026, 8, 1, tzinfo=UTC)
    observations = tuple(
        ReviewObservation(
            card_id=f"card-{index % 5}",
            review_time=base + timedelta(minutes=index),
            study_day=date(2026, 8, 1),
            rating=Rating.GOOD,
            state_before=CardState.REVIEW,
            state_after=CardState.REVIEW,
            sequence=index,
            log_id=f"log-{index}",
        )
        for index in range(60)
    )
    _, report = calibrate_grade_model(observations, minimum_observations=50)
    _validate("calibration_report.schema.json", report.to_dict())

    duration_observations = tuple(
        ReviewObservation(
            card_id=f"card-{index % 5}",
            review_time=base + timedelta(minutes=index),
            study_day=date(2026, 8, 1),
            rating=Rating.GOOD,
            state_before=CardState.REVIEW,
            state_after=CardState.REVIEW,
            sequence=index,
            log_id=f"duration-log-{index}",
            duration_ms=15_000 + 250 * index,
        )
        for index in range(40)
    )
    _, duration_report = fit_duration_model(
        duration_observations, minimum_samples=10
    )
    _validate("duration_model_report.schema.json", duration_report.to_dict())

    observation = ReviewObservation(
        card_id=SUBJECT_ID,
        review_time=datetime(2026, 11, 17, tzinfo=UTC),
        study_day=date(2026, 11, 17),
        rating=Rating.GOOD,
        state_before=CardState.REVIEW,
        state_after=CardState.REVIEW,
    )
    _validate("review_observation.schema.json", observation.to_dict())

    export_payload = _calibration_export_payload()
    _validate("calibration_observations_export.schema.json", export_payload)
    loaded, export_metadata = load_calibration_observations(export_payload)
    assert len(loaded) == 2
    assert export_metadata.included_count == 2

    calendar = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
    simulation = EventSimulator(
        FsrsMemoryModel(calendar, SUBJECT_ID),
        FixedGradeModel(Rating.GOOD),
        calendar,
    ).simulate(snapshot, scenario, SequencePolicy([SUBJECT_ID]), seed=3)
    _validate("simulation_result.schema.json", simulation.to_dict())


def test_schema_versions_match_the_code_constants() -> None:
    snapshot_schema = _load(SCHEMAS / "memory_snapshot.schema.json")
    scenario_schema = _load(SCHEMAS / "exam_scenario.schema.json")
    result_schema = _load(SCHEMAS / "schedule_result.schema.json")
    baseline_schema = _load(SCHEMAS / "baseline_forecast.schema.json")
    comparison_schema = _load(SCHEMAS / "policy_comparison.schema.json")
    ledger_schema = _load(SCHEMAS / "progress_ledger.schema.json")
    assert snapshot_schema["properties"]["schema_version"]["const"] == SCHEMA_VERSION
    assert scenario_schema["properties"]["schema_version"]["const"] == SCHEMA_VERSION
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
    for name in (
        "scenario_comparison.schema.json",
        "workload_frontier.schema.json",
        "allocation_result.schema.json",
    ):
        schema = _load(SCHEMAS / name)
        assert (
            schema["properties"]["schema_version"]["const"]
            == ORCHESTRATION_SCHEMA_VERSION
        )
    calibration_schema = _load(SCHEMAS / "calibration_report.schema.json")
    assert (
        calibration_schema["properties"]["schema_version"]["const"]
        == CALIBRATION_SCHEMA_VERSION
    )
    duration_schema = _load(SCHEMAS / "duration_model_report.schema.json")
    assert (
        duration_schema["properties"]["schema_version"]["const"]
        == DURATION_SCHEMA_VERSION
    )
    simulation_schema = _load(SCHEMAS / "simulation_result.schema.json")
    assert (
        simulation_schema["properties"]["schema_version"]["const"] == SCHEMA_VERSION
    )
    export_schema = _load(SCHEMAS / "calibration_observations_export.schema.json")
    assert (
        export_schema["properties"]["schema"]["const"]
        == CALIBRATION_OBSERVATIONS_SCHEMA
    )


def test_revision_payloads_validate_against_their_schemas() -> None:
    preset = make_preset_for_revision()
    start = datetime(2027, 3, 1, 4, tzinfo=UTC)
    scenario = ExamScenario(
        "revision-schema", start + timedelta(days=4), start, "UTC", daily_attempt_cap=10,
        new_card_policy=NewCardPolicy("none", 0),
    )
    collection = SyntheticRevisionCollection(
        tiers=(
            make_revision_tier(4, recall_target=0.95),
            make_revision_tier(4, recall_target=0.85),
            make_revision_tier(4),
        ),
        preset=preset,
        subject_id=SUBJECT_ID,
        deck_ids=(
            "00000000-0000-0000-0000-0000000000c8",
            "00000000-0000-0000-0000-0000000000c9",
        ),
        deck_weights=(5.0, 5.0),
    )
    request = RevisionRequest(
        scenario=scenario,
        collection=collection,
        options=make_revision_options(
            seed=194, search_rollouts=1, validation_rollouts=1
        ),
        strategies=DEFAULT_REVISION_STRATEGIES,
        recall_at=None,
        card_sample_per_tier=1,
    )
    _validate("revision_simulation_request.schema.json", request.to_dict())
    result = run_revision_simulation(request, workers=1)
    _validate("revision_simulation_result.schema.json", result.to_dict())


def make_preset_for_revision():
    from uuid import UUID

    from fsrs_exam_optimizer.adapters.fsrs import default_fsrs6_preset

    return default_fsrs6_preset(str(UUID(int=90)), desired_retention=0.9, enable_fuzzing=False)
