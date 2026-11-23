"""ExamScenario canonical JSON round-trip and validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fsrs_exam_optimizer import (
    ExamScenario,
    InvalidScenario,
    NewCardPolicy,
    Objective,
    OptimizerOptions,
    Replanning,
    Scope,
)
from tests.support import ALLOWED_DATES, BLACKOUT_DATES, make_scenario

_EXAMPLE = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "contracts"
    / "examples"
    / "scenario.json"
)


def _rich_scenario() -> ExamScenario:
    return make_scenario(
        scenario_id="roundtrip-scenario",
        allowed_study_dates=ALLOWED_DATES,
        blackout_dates=BLACKOUT_DATES,
        daily_attempt_cap=None,
        daily_attempt_caps={
            ALLOWED_DATES[0]: 100,
            ALLOWED_DATES[1]: 50,
        },
        total_attempt_cap=5000,
        scope=Scope(
            include_decks=("deck-a",),
            exclude_tags=("skip",),
            exclude_suspended=False,
        ),
        new_card_policy=NewCardPolicy(
            mode="capped",
            maximum_per_day=5,
            candidate_pool_ref="pool-1",
        ),
        objective=Objective(default_card_weight=2.0),
        replanning=Replanning(mode="rolling", trigger="daily"),
        optimizer=OptimizerOptions(
            seed=7,
            search_rollouts=2,
            evaluation_rollouts=4,
            search_seed=11,
            evaluation_seed=12,
            work_unit_budget=1000,
            deadline_seconds=5.5,
        ),
    )


def test_shipped_example_round_trips() -> None:
    payload = json.loads(_EXAMPLE.read_text(encoding="utf-8"))
    assert ExamScenario.from_dict(payload).to_dict() == payload


def test_scenario_round_trip_preserves_every_field() -> None:
    scenario = _rich_scenario()
    payload = scenario.to_dict()

    assert payload["schema_version"] == "0.1.0"
    assert payload["optimizer"] == {
        "seed": 7,
        "search_rollouts": 2,
        "evaluation_rollouts": 4,
        "search_seed": 11,
        "evaluation_seed": 12,
        "work_unit_budget": 1000,
        "deadline_seconds": 5.5,
    }
    assert payload["new_card_policy"]["candidate_pool_ref"] == "pool-1"
    assert payload["scope"]["include_decks"] == ["deck-a"]

    restored = ExamScenario.from_dict(payload)
    assert restored == scenario
    assert restored.to_dict() == payload


def test_scenario_round_trip_handles_nullable_collections() -> None:
    scenario = make_scenario(
        allowed_study_dates=None,
        daily_attempt_cap=None,
        total_attempt_cap=None,
        daily_attempt_caps=None,
    )
    payload = scenario.to_dict()
    assert payload["allowed_study_dates"] is None
    assert payload["daily_attempt_caps"] is None
    assert ExamScenario.from_dict(payload) == scenario


def test_legacy_seed_and_missing_optional_blocks_are_tolerated() -> None:
    payload = make_scenario().to_dict()
    payload.pop("schema_version")
    payload.pop("optimizer")
    payload["seed"] = 42

    restored = ExamScenario.from_dict(payload)
    assert restored.optimizer.seed == 42
    assert restored.optimizer.search_rollouts == 1
    assert restored.optimizer.evaluation_rollouts == 3


def test_unknown_additive_keys_are_ignored() -> None:
    payload = _rich_scenario().to_dict()
    payload["future_field"] = {"anything": True}
    assert ExamScenario.from_dict(payload) == _rich_scenario()


def test_from_dict_rejects_unsupported_schema_version() -> None:
    payload = make_scenario().to_dict()
    payload["schema_version"] = "9.9.9"
    with pytest.raises(InvalidScenario):
        ExamScenario.from_dict(payload)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda payload: payload.__setitem__("day_start_hour", True),
        lambda payload: payload.__setitem__("allowed_study_dates", ["not-a-date"]),
        lambda payload: payload.__setitem__(
            "daily_attempt_caps", {ALLOWED_DATES[0].isoformat(): True}
        ),
        lambda payload: payload["new_card_policy"].__setitem__("mode", "bogus"),
        lambda payload: payload["optimizer"].__setitem__("deadline_seconds", 0),
    ],
)
def test_from_dict_rejects_invalid_values(mutate) -> None:  # type: ignore[no-untyped-def]
    payload = make_scenario().to_dict()
    mutate(payload)
    with pytest.raises(InvalidScenario):
        ExamScenario.from_dict(payload)


def test_from_dict_rejects_a_non_object_payload() -> None:
    with pytest.raises(InvalidScenario):
        ExamScenario.from_dict([])  # type: ignore[arg-type]
