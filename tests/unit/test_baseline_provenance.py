"""Baseline provenance and explicit labeling tests (ADR-0011, ADR-0026)."""

from __future__ import annotations

import json
from datetime import timedelta

from fsrs_exam_optimizer import (
    SCHEMA_VERSION,
    MemorySnapshot,
    no_extra_reviews,
    optimize_schedule,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.evaluation import evaluate_no_extra_reviews
from tests.support import (
    DAY_START_HOUR,
    SUBJECT_ID,
    TIME_ZONE,
    make_learning_card,
    make_new_card,
    make_review_card,
    make_scenario,
    make_snapshot,
)


def _snapshot() -> MemorySnapshot:
    return make_snapshot(
        (
            make_review_card(SUBJECT_ID),
            make_learning_card("44444444-4444-4444-8444-444444444444"),
            make_new_card("55555555-5555-4555-8555-555555555555"),
        )
    )


def _model() -> FsrsMemoryModel:
    return FsrsMemoryModel(FsrsCalendar(TIME_ZONE, DAY_START_HOUR), SUBJECT_ID)


def test_baseline_is_explicitly_labeled() -> None:
    forecast = evaluate_no_extra_reviews(_snapshot(), make_scenario(), _model())
    assert forecast.baseline == "no_extra_reviews"
    assert forecast.denominator == "all_eligible_cards"
    assert forecast.status.value == "feasible"


def test_baseline_carries_full_provenance() -> None:
    snapshot = _snapshot()
    scenario = make_scenario()
    forecast = evaluate_no_extra_reviews(snapshot, scenario, _model())

    assert forecast.run_id.startswith("baseline-")
    assert forecast.scenario_id == scenario.scenario_id
    assert forecast.snapshot_id == snapshot.snapshot_id
    assert forecast.snapshot_fingerprint == snapshot.fingerprint()
    assert forecast.source_fingerprint == snapshot.source_fingerprint
    assert forecast.exam_at == scenario.exam_at
    assert forecast.schema_version == SCHEMA_VERSION
    assert forecast.engine_id == "no_extra_reviews_v1"
    assert forecast.engine_version == "0.3.0"
    assert forecast.memory_model_id == "fsrs_core"
    assert forecast.memory_model_version == "0.4.1"
    assert forecast.parameter_hashes == tuple(
        (preset_id, preset.parameter_hash)
        for preset_id, preset in sorted(snapshot.presets.items())
    )


def test_baseline_run_id_is_deterministic_and_scenario_sensitive() -> None:
    snapshot = _snapshot()
    first = evaluate_no_extra_reviews(snapshot, make_scenario(), _model())
    second = evaluate_no_extra_reviews(snapshot, make_scenario(), _model())
    changed = evaluate_no_extra_reviews(
        snapshot,
        make_scenario(exam_at=make_scenario().exam_at + timedelta(days=1)),
        _model(),
    )
    assert first.run_id == second.run_id
    assert first.run_id != changed.run_id


def test_baseline_payload_is_json_serializable() -> None:
    payload = evaluate_no_extra_reviews(_snapshot(), make_scenario(), _model()).to_dict()
    assert payload["baseline"] == "no_extra_reviews"
    assert payload["denominator"] == "all_eligible_cards"
    assert payload["parameter_hashes"]
    assert payload["snapshot_fingerprint"]
    encoded = json.dumps(payload)
    assert "no_extra_reviews" in encoded


def test_baseline_denominator_includes_unlearned_cards() -> None:
    forecast = evaluate_no_extra_reviews(_snapshot(), make_scenario(), _model())
    assert forecast.eligible_cards == 3
    assert forecast.unlearned_cards == 1
    assert forecast.counts_by_state == {"LEARNING": 1, "NEW": 1, "REVIEW": 1}


def test_optimizer_predictions_name_the_same_baseline() -> None:
    snapshot = _snapshot()
    scenario = make_scenario()
    forecast = evaluate_no_extra_reviews(snapshot, scenario, _model())
    result = optimize_schedule(snapshot, scenario)
    predictions = result.predictions
    assert predictions.baseline == forecast.baseline
    assert predictions.denominator == forecast.denominator
    assert predictions.no_extra_review_weighted_recall == forecast.weighted_recall
    assert result.snapshot_fingerprint == forecast.snapshot_fingerprint
    assert result.seed is None


def test_facade_baseline_matches_the_evaluator() -> None:
    snapshot = _snapshot()
    scenario = make_scenario()
    direct = evaluate_no_extra_reviews(snapshot, scenario, _model())
    facade = no_extra_reviews(snapshot, scenario)
    assert facade.to_dict() == direct.to_dict()
