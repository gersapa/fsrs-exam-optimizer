"""Event-simulator forced paths, caps, blackouts, and determinism."""

from __future__ import annotations

import time

import pytest

from fsrs_exam_optimizer import (
    InvalidScenario,
    NewCardPolicy,
    Rating,
    ScheduleStatus,
    UnsupportedCapability,
    no_extra_reviews,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.adapters.grade_model import ProfileGradeModel
from fsrs_exam_optimizer.domain import card_after, review_instant, terminal_recall
from fsrs_exam_optimizer.simulation import EventSimulator
from tests.support import (
    ALLOWED_DATES,
    DAY_START_HOUR,
    PLAN_START,
    SUBJECT_ID,
    TIME_ZONE,
    FixedGradeModel,
    OneShotPolicy,
    SequencePolicy,
    make_learning_card,
    make_new_card,
    make_preset,
    make_review_card,
    make_scenario,
    make_snapshot,
)

CALENDAR = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)


def _model() -> FsrsMemoryModel:
    return FsrsMemoryModel(CALENDAR, SUBJECT_ID)


def _simulator(grade: FixedGradeModel | ProfileGradeModel | None = None) -> EventSimulator:
    return EventSimulator(_model(), grade or FixedGradeModel(Rating.GOOD), CALENDAR)


def test_card_after_propagates_the_last_rating() -> None:
    card = make_learning_card(SUBJECT_ID)
    transition = _model().review(card, Rating.EASY, PLAN_START, make_preset())
    after = card_after(card, PLAN_START, transition)
    assert after.last_rating is Rating.EASY


def test_simulator_seeds_the_previous_rating_from_the_snapshot() -> None:
    card = make_learning_card(SUBJECT_ID, last_rating=Rating.EASY)
    snapshot = make_snapshot((card,))
    seen: list[Rating | None] = []

    class RecordingGradeModel(FixedGradeModel):
        def probabilities(self, card, at, preset, memory_model, previous_rating=None):
            seen.append(previous_rating)
            return super().probabilities(
                card, at, preset, memory_model, previous_rating
            )

    simulator = EventSimulator(
        _model(), RecordingGradeModel(Rating.GOOD), CALENDAR
    )
    simulator.simulate(
        snapshot,
        make_scenario(daily_attempt_cap=1, total_attempt_cap=1),
        OneShotPolicy(SUBJECT_ID),
        seed=1,
    )
    assert seen[0] is Rating.EASY


def test_no_policy_matches_the_no_extra_review_baseline() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario()
    result = _simulator().simulate(
        snapshot, scenario, SequencePolicy([]), seed=1
    )
    baseline = no_extra_reviews(snapshot, scenario, memory_model=_model())
    assert result.total_attempts == 0
    assert result.attempts_by_day == {}
    assert result.weighted_recall == pytest.approx(baseline.weighted_recall)
    assert result.unweighted_recall == pytest.approx(baseline.unweighted_recall)


def test_zero_weight_cards_are_never_reviewed() -> None:
    zero_id = "00000009-0000-4000-8000-000000000009"
    snapshot = make_snapshot(
        (
            make_review_card(SUBJECT_ID),
            make_review_card(zero_id, weight=0.0),
        )
    )
    result = _simulator().simulate(
        snapshot,
        make_scenario(),
        SequencePolicy([zero_id, SUBJECT_ID]),
        seed=3,
    )
    reviewed = [
        card_id for card_ids in result.actions_by_day.values() for card_id in card_ids
    ]
    assert zero_id not in reviewed
    assert SUBJECT_ID in reviewed


def test_simulation_discloses_fuzz_and_exam_time_conventions() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    result = _simulator().simulate(
        snapshot, make_scenario(), SequencePolicy([]), seed=1
    )
    assert any(warning.startswith("fuzz_convention") for warning in result.warnings)
    assert any(
        warning.startswith("exam_time_resolution") for warning in result.warnings
    )


def test_work_unit_budget_truncates_the_rollout() -> None:
    card = make_learning_card(SUBJECT_ID)  # two Good attempts to graduate
    snapshot = make_snapshot((card,), preset=make_preset())
    scenario = make_scenario(daily_attempt_cap=10, total_attempt_cap=10)
    result = _simulator().simulate(
        snapshot,
        scenario,
        SequencePolicy([SUBJECT_ID]),
        seed=7,
        work_unit_budget=1,
    )
    assert result.total_attempts == 1
    assert result.work_units_used == 1
    assert result.truncated is True
    assert result.termination_reason == "work_unit_budget"
    assert result.status is ScheduleStatus.PARTIAL
    assert any("work_unit_budget" in warning for warning in result.warnings)


def test_deadline_guard_truncates_before_the_first_attempt() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    result = _simulator().simulate(
        snapshot,
        make_scenario(),
        SequencePolicy([SUBJECT_ID]),
        seed=7,
        deadline_at=time.monotonic() - 1.0,
    )
    assert result.total_attempts == 0
    assert result.truncated is True
    assert result.termination_reason == "deadline"
    assert result.status is ScheduleStatus.PARTIAL
    assert any("deadline" in warning for warning in result.warnings)


def test_fuzz_preview_is_reproducible_and_labeled() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario()
    first = _simulator().simulate(
        snapshot, scenario, SequencePolicy([SUBJECT_ID]), seed=11, fuzz_seed=5
    )
    second = _simulator().simulate(
        snapshot, scenario, SequencePolicy([SUBJECT_ID]), seed=11, fuzz_seed=5
    )
    assert first == second
    assert first.fuzz_preview is True
    assert first.fuzz_seed == 5
    assert any(
        "fuzz_sensitivity_preview" in warning for warning in first.warnings
    )


def test_fuzz_preview_requires_a_capable_model() -> None:
    class _NoFuzzModel:
        engine_id = "no-fuzz"
        engine_version = "1"

        def review(self, card, rating, at, preset):  # type: ignore[no-untyped-def]
            raise AssertionError("review should not be called")

    simulator = EventSimulator(
        _NoFuzzModel(),  # type: ignore[arg-type]
        FixedGradeModel(Rating.GOOD),
        CALENDAR,
    )
    with pytest.raises(UnsupportedCapability):
        simulator.simulate(
            make_snapshot((make_review_card(SUBJECT_ID),)),
            make_scenario(),
            SequencePolicy([SUBJECT_ID]),
            seed=1,
            fuzz_seed=1,
        )


def test_always_good_completes_a_learning_episode() -> None:
    card = make_learning_card(SUBJECT_ID)  # step 0 of two learning steps
    preset = make_preset()
    snapshot = make_snapshot((card,), preset=preset)
    scenario = make_scenario(daily_attempt_cap=10, total_attempt_cap=10)
    result = _simulator().simulate(
        snapshot, scenario, SequencePolicy([SUBJECT_ID]), seed=7
    )

    assert result.total_attempts == 2
    assert result.grade_counts["GOOD"] == 2
    assert result.incomplete_learning_cards == 0

    at = review_instant(scenario, CALENDAR, ALLOWED_DATES[0])
    current = card
    for _ in range(2):
        transition = _model().review(current, Rating.GOOD, at, preset)
        current = card_after(current, at, transition)
        at = transition.due_at
    expected = terminal_recall(current, scenario.exam_at, preset, _model())
    assert result.per_card_recall[SUBJECT_ID] == pytest.approx(expected)


def test_always_again_respects_caps_and_leaves_incomplete_learning() -> None:
    card = make_review_card(SUBJECT_ID)
    snapshot = make_snapshot((card,), preset=make_preset())
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=3)
    result = _simulator(FixedGradeModel(Rating.AGAIN)).simulate(
        snapshot, scenario, SequencePolicy([SUBJECT_ID]), seed=11
    )

    assert result.total_attempts == 3
    assert sum(result.attempts_by_day.values()) == 3
    assert all(count <= 2 for count in result.attempts_by_day.values())
    assert result.grade_counts == {"AGAIN": 3, "HARD": 0, "GOOD": 0, "EASY": 0}
    assert result.incomplete_learning_cards == 1


def test_blackout_defers_a_learning_obligation() -> None:
    card = make_learning_card(SUBJECT_ID)
    preset = make_preset(learning_steps_seconds=(60, 90000))
    snapshot = make_snapshot((card,), preset=preset)
    scenario = make_scenario(
        blackout_dates=(ALLOWED_DATES[1],),
        daily_attempt_cap=5,
        total_attempt_cap=5,
    )
    result = _simulator().simulate(
        snapshot, scenario, SequencePolicy([SUBJECT_ID]), seed=3
    )

    assert ALLOWED_DATES[1] not in result.attempts_by_day
    assert set(result.attempts_by_day) == {ALLOWED_DATES[0], ALLOWED_DATES[2]}
    assert result.total_attempts == 2
    assert result.incomplete_learning_cards == 0


def test_same_seed_is_reproducible() -> None:
    cards = (
        make_review_card(SUBJECT_ID, stability=3.0),
        make_review_card("44444444-4444-4444-8444-444444444444", stability=12.0),
        make_learning_card("55555555-5555-4555-8555-555555555555"),
    )
    snapshot = make_snapshot(cards)
    scenario = make_scenario(daily_attempt_cap=3, total_attempt_cap=6)
    policy_ids = [card.card_id for card in cards]

    first = _simulator(ProfileGradeModel()).simulate(
        snapshot, scenario, SequencePolicy(policy_ids), seed=42
    )
    second = _simulator(ProfileGradeModel()).simulate(
        snapshot, scenario, SequencePolicy(policy_ids), seed=42
    )
    other_seed = _simulator(ProfileGradeModel()).simulate(
        snapshot, scenario, SequencePolicy(policy_ids), seed=43
    )
    assert first.to_dict() == second.to_dict()
    assert first.run_id == second.run_id
    assert first.run_id != other_seed.run_id
    assert snapshot.fingerprint() == first.snapshot_fingerprint


def test_new_cards_are_never_introduced() -> None:
    new_card = make_new_card(SUBJECT_ID)
    snapshot = make_snapshot((new_card,))
    result = _simulator().simulate(
        snapshot, make_scenario(), OneShotPolicy(SUBJECT_ID), seed=1
    )
    assert result.total_attempts == 0
    assert result.unlearned_cards == 1
    assert result.per_card_recall[SUBJECT_ID] == 0.0


def test_unknown_card_selection_is_rejected() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    with pytest.raises(InvalidScenario):
        _simulator().simulate(
            snapshot, make_scenario(), OneShotPolicy("missing-card"), seed=1
        )


def test_time_caps_are_refused() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario(daily_time_cap_seconds=60)
    with pytest.raises(UnsupportedCapability):
        _simulator().simulate(snapshot, scenario, SequencePolicy([]), seed=1)


def test_new_card_policy_is_refused() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario(new_card_policy=NewCardPolicy(mode="capped", maximum_per_day=5))
    with pytest.raises(UnsupportedCapability):
        _simulator().simulate(snapshot, scenario, SequencePolicy([]), seed=1)


def test_zero_capacity_yields_no_attempts() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario(daily_attempt_cap=0)
    result = _simulator().simulate(
        snapshot, scenario, SequencePolicy([SUBJECT_ID]), seed=1
    )
    assert result.total_attempts == 0
    assert result.attempts_by_day == {}


def test_attempt_days_are_allowed_and_before_the_exam() -> None:
    cards = (
        make_review_card(SUBJECT_ID),
        make_learning_card("44444444-4444-4444-8444-444444444444"),
    )
    snapshot = make_snapshot(cards)
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=20)
    result = _simulator(ProfileGradeModel()).simulate(
        snapshot,
        scenario,
        SequencePolicy([card.card_id for card in cards]),
        seed=5,
    )
    for day in result.attempts_by_day:
        assert day in ALLOWED_DATES
        assert CALENDAR.day_start(day) < scenario.exam_at


def test_result_dto_is_json_serializable() -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    result = _simulator().simulate(
        snapshot, make_scenario(), SequencePolicy([SUBJECT_ID]), seed=1
    )
    import json

    payload = result.to_dict()
    json.dumps(payload)
    assert payload["engine_id"] == "event_simulator_v1"
    assert payload["grade_model_id"] == "fixed"
    assert payload["policy_id"] == "sequence"
    assert payload["seed"] == 1
