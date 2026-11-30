"""Contract DTO validation and immutability tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from fsrs_exam_optimizer import (
    CardMemoryState,
    CardState,
    InvalidMemorySnapshot,
    InvalidScenario,
    MemorySnapshot,
    OptimizerOptions,
    PolicyComparisonOptions,
    PresetConfig,
    Rating,
    ScheduleStatus,
    Scope,
)
from tests.support import (
    ALLOWED_DATES,
    EXAM_AT,
    PLAN_START,
    PRESET_ID,
    SUBJECT_ID,
    TIME_ZONE,
    make_new_card,
    make_preset,
    make_review_card,
    make_scenario,
    make_snapshot,
)


def test_new_card_must_not_carry_memory_state() -> None:
    with pytest.raises(InvalidMemorySnapshot):
        CardMemoryState(
            card_id=SUBJECT_ID,
            preset_id=PRESET_ID,
            state=CardState.NEW,
            created_at=PLAN_START,
            step=0,
            stability=1.0,
            reps=0,
        )


def test_new_card_must_not_carry_a_last_rating() -> None:
    with pytest.raises(InvalidMemorySnapshot, match="last rating"):
        make_new_card(SUBJECT_ID, last_rating=Rating.GOOD)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("GOOD", Rating.GOOD),
        (1, Rating.AGAIN),
        (Rating.EASY, Rating.EASY),
    ],
)
def test_last_rating_accepts_names_and_integers(
    value: object, expected: Rating
) -> None:
    card = make_review_card(SUBJECT_ID, last_rating=value)
    assert card.last_rating is expected


@pytest.mark.parametrize("value", [0, 5, True, "MAYBE", 2.5])
def test_last_rating_rejects_invalid_values(value: object) -> None:
    with pytest.raises(InvalidMemorySnapshot):
        make_review_card(SUBJECT_ID, last_rating=value)


def test_review_card_must_not_have_a_step() -> None:
    with pytest.raises(InvalidMemorySnapshot):
        make_review_card(SUBJECT_ID, step=0)


def test_review_card_requires_last_review() -> None:
    with pytest.raises(InvalidMemorySnapshot):
        make_review_card(SUBJECT_ID, last_review_at=None)


def test_duplicate_card_ids_are_rejected() -> None:
    card = make_review_card(SUBJECT_ID)
    with pytest.raises(InvalidMemorySnapshot):
        make_snapshot((card, card))


def test_missing_preset_is_rejected() -> None:
    card = make_review_card(SUBJECT_ID)
    preset = make_preset(preset_id="33333333-3333-4333-8333-333333333333")
    with pytest.raises(InvalidMemorySnapshot):
        MemorySnapshot(
            snapshot_id="snapshot-x",
            subject_id=SUBJECT_ID,
            created_at=PLAN_START,
            cards=(card,),
            presets={preset.preset_id: preset},
        )


def test_preset_requires_exactly_21_parameters() -> None:
    with pytest.raises(InvalidMemorySnapshot):
        PresetConfig(preset_id=PRESET_ID, desired_retention=0.9, parameters=(0.9,) * 20)


def test_lapses_cannot_exceed_reps() -> None:
    with pytest.raises(InvalidMemorySnapshot):
        make_review_card(SUBJECT_ID, reps=1, lapses=2)


def test_new_cards_are_valid() -> None:
    card = make_new_card(SUBJECT_ID)
    assert card.state is CardState.NEW
    assert card.stability is None


def test_budget_options_require_positive_values() -> None:
    with pytest.raises(InvalidScenario):
        OptimizerOptions(work_unit_budget=0)
    with pytest.raises(InvalidScenario):
        OptimizerOptions(deadline_seconds=0.0)
    with pytest.raises(InvalidScenario):
        PolicyComparisonOptions(work_unit_budget=-1)
    with pytest.raises(InvalidScenario):
        PolicyComparisonOptions(deadline_seconds=-0.5)


def test_scenario_requires_exam_after_start() -> None:
    with pytest.raises(InvalidScenario):
        make_scenario(exam_at=PLAN_START - timedelta(days=1))


def test_scenario_rejects_unknown_timezone() -> None:
    with pytest.raises(InvalidScenario):
        make_scenario(time_zone="Mars/Olympus")


def test_scenario_rejects_two_daily_cap_forms() -> None:
    with pytest.raises(InvalidScenario):
        make_scenario(
            daily_attempt_cap=10,
            daily_attempt_caps={ALLOWED_DATES[0]: 10},
        )


def test_scenario_rejects_unknown_baseline() -> None:
    with pytest.raises(InvalidScenario):
        make_scenario(baseline="do_whatever")


def test_scenario_requires_aware_datetimes() -> None:
    with pytest.raises(InvalidScenario):
        make_scenario(exam_at=datetime(2026, 12, 4, 9, 0))


def test_snapshot_is_immutable_and_fingerprinted() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    with pytest.raises(TypeError):
        snapshot.presets["injected"] = make_preset()  # type: ignore[index]
    first = snapshot.fingerprint()
    rebuilt = make_snapshot((make_review_card(SUBJECT_ID),))
    assert rebuilt.fingerprint() == first
    changed = make_snapshot((make_review_card(SUBJECT_ID),), source_fingerprint="source-2")
    assert changed.fingerprint() != first


def test_scope_defaults() -> None:
    scope = Scope()
    assert scope.exclude_suspended is True
    assert scope.exclude_buried is True


def test_rating_and_status_values_are_stable() -> None:
    assert [rating.value for rating in Rating] == [1, 2, 3, 4]
    assert ScheduleStatus.FEASIBLE.value == "feasible"
    assert ScheduleStatus.UNSUPPORTED.value == "unsupported"


def test_exam_scenario_round_trips_to_dict() -> None:
    scenario = make_scenario()
    payload = scenario.to_dict()
    assert payload["scenario_id"] == "scenario-1"
    assert payload["time_zone"] == TIME_ZONE
    assert payload["allowed_study_dates"][0] == "2026-11-22"
    assert payload["exam_at"] == EXAM_AT.isoformat()


def test_snapshot_subject_must_be_uuid() -> None:
    with pytest.raises(InvalidMemorySnapshot):
        MemorySnapshot(
            snapshot_id="snapshot-x",
            subject_id="not-a-uuid",
            created_at=datetime(2026, 11, 22, tzinfo=UTC),
            cards=(),
            presets={},
        )
