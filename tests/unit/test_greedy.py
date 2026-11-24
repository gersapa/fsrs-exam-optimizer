"""Greedy baseline feasibility, determinism, and refusal tests."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from fsrs_exam_optimizer import (
    CardMemoryState,
    CardState,
    MemorySnapshot,
    NewCardPolicy,
    PlannedAction,
    Rating,
    Scope,
    UnsupportedCapability,
    optimize_schedule,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.adapters.grade_model import ProfileGradeModel
from fsrs_exam_optimizer.evaluation import evaluate_no_extra_reviews
from tests.support import (
    ALLOWED_DATES,
    BLACKOUT_DATES,
    DAY_START_HOUR,
    PLAN_START,
    SUBJECT_ID,
    TIME_ZONE,
    FixedGradeModel,
    make_learning_card,
    make_new_card,
    make_preset,
    make_review_card,
    make_scenario,
    make_snapshot,
)

CARD_IDS = [f"0000000{index}-0000-4000-8000-00000000000{index}" for index in range(1, 6)]


def _card_after_for_test(
    card: CardMemoryState,
    at: object,
    transition: object,
) -> CardMemoryState:
    from datetime import datetime

    from fsrs_exam_optimizer import Transition

    assert isinstance(at, datetime)
    assert isinstance(transition, Transition)
    return CardMemoryState(
        card_id=card.card_id,
        preset_id=card.preset_id,
        state=transition.state_after,
        created_at=card.created_at,
        deck_id=card.deck_id,
        tags=card.tags,
        step=transition.step_after,
        stability=transition.stability_after,
        difficulty=transition.difficulty_after,
        due_at=transition.due_at,
        last_review_at=at,
        last_rating=transition.rating,
        reps=card.reps + 1,
        lapses=card.lapses,
        retention_override=card.retention_override,
        weight=card.weight,
    )


def _mixed_snapshot() -> MemorySnapshot:
    cards = tuple(
        make_review_card(card_id, stability=5.0 + index, difficulty=4.0 + index * 0.5)
        for index, card_id in enumerate(CARD_IDS)
    )
    return make_snapshot(cards)


def test_plan_respects_daily_and_total_caps(memory_model: FsrsMemoryModel) -> None:
    snapshot = _mixed_snapshot()
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=5)
    result = optimize_schedule(snapshot, scenario, memory_model=memory_model)

    assert result.status.value == "feasible"
    assert sum(len(day.planned_actions) for day in result.daily_plan) <= 5
    for day in result.daily_plan:
        assert len(day.planned_actions) <= 2
        assert day.expected_attempts == len(day.planned_actions)
        assert day.study_date in ALLOWED_DATES
        assert day.study_date not in BLACKOUT_DATES
        assert day.remaining_budget == day.attempt_cap - len(day.planned_actions)


def test_action_days_are_allowed_and_precede_the_exam(memory_model: FsrsMemoryModel) -> None:
    snapshot = _mixed_snapshot()
    scenario = make_scenario(daily_attempt_cap=1)
    result = optimize_schedule(snapshot, scenario, memory_model=memory_model)
    days = [day.study_date for day in result.daily_plan]
    assert set(days) <= set(ALLOWED_DATES)
    assert days == sorted(days)


def test_review_cards_are_scheduled_once(memory_model: FsrsMemoryModel) -> None:
    snapshot = _mixed_snapshot()
    result = optimize_schedule(
        snapshot, make_scenario(), memory_model=memory_model
    )
    card_ids = [
        action.card_id for day in result.daily_plan for action in day.planned_actions
    ]
    assert len(card_ids) == len(set(card_ids))


def test_new_cards_are_never_scheduled(memory_model: FsrsMemoryModel) -> None:
    new_id = "99999999-9999-4999-8999-999999999999"
    snapshot = make_snapshot((make_review_card(SUBJECT_ID), make_new_card(new_id)))
    result = optimize_schedule(snapshot, make_scenario(), memory_model=memory_model)
    scheduled = [action.card_id for day in result.daily_plan for action in day.planned_actions]
    assert new_id not in scheduled
    assert result.predictions.unlearned_cards == 1


def test_zero_weight_cards_never_consume_attempts(
    memory_model: FsrsMemoryModel,
) -> None:
    zero_id = "00000009-0000-4000-8000-000000000009"
    snapshot = make_snapshot(
        (
            make_review_card(SUBJECT_ID),
            make_review_card(zero_id, weight=0.0),
        )
    )
    result = optimize_schedule(
        snapshot,
        make_scenario(daily_attempt_cap=1, total_attempt_cap=1),
        memory_model=memory_model,
    )
    scheduled = [
        action.card_id for day in result.daily_plan for action in day.planned_actions
    ]
    assert scheduled == [SUBJECT_ID]
    assert result.diagnostics["out_of_objective_cards"] == 1


def test_higher_objective_weight_ranks_first(
    memory_model: FsrsMemoryModel,
) -> None:
    low_id = "00000010-0000-4000-8000-000000000010"
    high_id = "00000011-0000-4000-8000-000000000011"
    snapshot = make_snapshot(
        (
            make_review_card(low_id, weight=1.0),
            make_review_card(high_id, weight=3.0),
        )
    )
    scenario = make_scenario(
        allowed_study_dates=(ALLOWED_DATES[-1],),
        blackout_dates=(),
        daily_attempt_cap=1,
        total_attempt_cap=1,
    )
    result = optimize_schedule(snapshot, scenario, memory_model=memory_model)
    scheduled = [
        action.card_id for day in result.daily_plan for action in day.planned_actions
    ]
    assert scheduled == [high_id]


def test_schedule_discloses_fuzz_and_exam_time_conventions(
    memory_model: FsrsMemoryModel,
) -> None:
    result = optimize_schedule(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(),
        memory_model=memory_model,
    )
    assert any(warning.startswith("fuzz_convention") for warning in result.warnings)
    assert any(
        warning.startswith("exam_time_resolution") for warning in result.warnings
    )


def test_learning_episode_consumes_its_follow_up_attempts(
    memory_model: FsrsMemoryModel,
) -> None:
    card = make_learning_card(SUBJECT_ID)  # step 0, two learning steps
    snapshot = make_snapshot((card,))
    result = optimize_schedule(
        snapshot,
        make_scenario(daily_attempt_cap=2, total_attempt_cap=2),
        memory_model=memory_model,
    )
    actions = [
        action for day in result.daily_plan for action in day.planned_actions
    ]
    assert [action.card_id for action in actions] == [SUBJECT_ID, SUBJECT_ID]
    assert len(result.daily_plan) == 1
    assert result.daily_plan[0].expected_attempts == 2
    assert result.daily_plan[0].remaining_budget == 0
    assert result.diagnostics["planned_attempts"] == 2
    assert result.diagnostics["episodes_with_followups"] == 1
    assert actions[0].estimated_marginal_gain == actions[1].estimated_marginal_gain


def test_learning_episode_is_blocked_by_a_one_attempt_budget(
    memory_model: FsrsMemoryModel,
) -> None:
    card = make_learning_card(SUBJECT_ID)
    snapshot = make_snapshot((card,))
    result = optimize_schedule(
        snapshot,
        make_scenario(daily_attempt_cap=1, total_attempt_cap=1),
        memory_model=memory_model,
    )
    assert result.daily_plan == ()
    assert result.diagnostics["planned_attempts"] == 0


def test_learning_card_at_its_last_step_completes_in_one_attempt(
    memory_model: FsrsMemoryModel,
) -> None:
    card = make_learning_card(SUBJECT_ID, step=1)
    result = optimize_schedule(
        make_snapshot((card,)),
        make_scenario(daily_attempt_cap=1, total_attempt_cap=1),
        memory_model=memory_model,
    )
    actions = [action for day in result.daily_plan for action in day.planned_actions]
    assert len(actions) == 1
    assert actions[0].card_id == SUBJECT_ID


def test_episode_can_cross_into_the_next_study_day(
    memory_model: FsrsMemoryModel,
) -> None:
    card = make_learning_card(SUBJECT_ID)
    snapshot = make_snapshot((card,), preset=make_preset(learning_steps_seconds=(60, 90000)))
    scenario = make_scenario(
        allowed_study_dates=(ALLOWED_DATES[0], ALLOWED_DATES[1]),
        blackout_dates=(),
        daily_attempt_cap=1,
        total_attempt_cap=2,
    )
    result = optimize_schedule(
        snapshot,
        scenario,
        memory_model=memory_model,
        grade_model=FixedGradeModel(Rating.GOOD),
    )
    assert len(result.daily_plan) == 2
    assert [day.expected_attempts for day in result.daily_plan] == [1, 1]
    assert result.diagnostics["planned_attempts"] == 2


def test_episode_stops_at_a_blackout(
    memory_model: FsrsMemoryModel,
) -> None:
    from tests.support import ALLOWED_DATES

    card = make_learning_card(SUBJECT_ID)
    snapshot = make_snapshot((card,), preset=make_preset(learning_steps_seconds=(60, 90000)))
    scenario = make_scenario(
        blackout_dates=ALLOWED_DATES[1:],
        daily_attempt_cap=5,
        total_attempt_cap=5,
    )
    result = optimize_schedule(
        snapshot,
        scenario,
        memory_model=memory_model,
        grade_model=FixedGradeModel(Rating.GOOD),
    )
    assert [day.study_date for day in result.daily_plan] == [ALLOWED_DATES[0]]
    assert result.daily_plan[0].expected_attempts == 1
    assert result.diagnostics["planned_attempts"] == 1


def test_episode_final_recall_drives_the_prediction(
    memory_model: FsrsMemoryModel,
) -> None:
    from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar
    from fsrs_exam_optimizer.domain import review_instant, terminal_recall

    card = make_learning_card(SUBJECT_ID)
    preset = make_preset()
    snapshot = make_snapshot((card,), preset=preset)
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=2)
    result = optimize_schedule(
        snapshot,
        scenario,
        memory_model=memory_model,
        grade_model=FixedGradeModel(Rating.GOOD),
    )
    day = result.daily_plan[0].study_date
    calendar = FsrsCalendar(scenario.time_zone, scenario.day_start_hour)
    at = review_instant(scenario, calendar, day)
    current = card
    for _ in range(2):
        transition = memory_model.review(current, Rating.GOOD, at, preset)
        current = _card_after_for_test(current, at, transition)
        at = transition.due_at
    expected = terminal_recall(current, scenario.exam_at, preset, memory_model)
    assert result.predictions.optimized_weighted_recall == pytest.approx(expected)


def test_output_is_deterministic(memory_model: FsrsMemoryModel) -> None:
    snapshot = _mixed_snapshot()
    scenario = make_scenario(daily_attempt_cap=2)
    first = optimize_schedule(snapshot, scenario, memory_model=memory_model)
    second = optimize_schedule(snapshot, scenario, memory_model=memory_model)
    assert first.to_dict() == second.to_dict()
    assert first.run_id == second.run_id
    json.dumps(first.to_dict())


def test_run_id_changes_with_the_scenario(memory_model: FsrsMemoryModel) -> None:
    snapshot = _mixed_snapshot()
    first = optimize_schedule(snapshot, make_scenario(), memory_model=memory_model)
    second = optimize_schedule(
        snapshot,
        make_scenario(daily_attempt_cap=1),
        memory_model=memory_model,
    )
    assert first.run_id != second.run_id


def test_empty_capacity_yields_an_empty_feasible_plan(
    memory_model: FsrsMemoryModel,
) -> None:
    result = optimize_schedule(
        _mixed_snapshot(),
        make_scenario(daily_attempt_cap=0),
        memory_model=memory_model,
    )
    assert result.daily_plan == ()
    assert result.status.value == "feasible"
    assert result.predictions.delta_weighted_recall == 0.0


def test_zero_total_cap_yields_an_empty_plan(memory_model: FsrsMemoryModel) -> None:
    result = optimize_schedule(
        _mixed_snapshot(),
        make_scenario(total_attempt_cap=0),
        memory_model=memory_model,
    )
    assert result.daily_plan == ()


def test_baseline_matches_the_evaluator(memory_model: FsrsMemoryModel) -> None:
    snapshot = _mixed_snapshot()
    scenario = make_scenario()
    result = optimize_schedule(snapshot, scenario, memory_model=memory_model)
    forecast = evaluate_no_extra_reviews(snapshot, scenario, memory_model)
    assert result.predictions.no_extra_review_weighted_recall == pytest.approx(
        forecast.weighted_recall
    )
    assert result.predictions.eligible_cards == forecast.eligible_cards


def test_plan_does_not_mutate_the_snapshot(memory_model: FsrsMemoryModel) -> None:
    snapshot = _mixed_snapshot()
    before = snapshot.fingerprint()
    optimize_schedule(snapshot, make_scenario(), memory_model=memory_model)
    assert snapshot.fingerprint() == before


def test_scope_limits_the_plan(memory_model: FsrsMemoryModel) -> None:
    cards = (
        make_review_card(SUBJECT_ID, deck_id="deck-a"),
        make_review_card("44444444-4444-4444-8444-444444444444", deck_id="deck-b"),
    )
    snapshot = make_snapshot(cards)
    scenario = make_scenario(scope=Scope(include_decks=("deck-a",)))
    result = optimize_schedule(snapshot, scenario, memory_model=memory_model)
    scheduled = {action.card_id for day in result.daily_plan for action in day.planned_actions}
    assert scheduled <= {SUBJECT_ID}


def test_provenance_is_present(memory_model: FsrsMemoryModel) -> None:
    result = optimize_schedule(_mixed_snapshot(), make_scenario(), memory_model=memory_model)
    assert result.engine_id == "greedy_v2"
    assert result.engine_version
    assert result.memory_model_id == "fsrs_core"
    assert result.memory_model_version == "0.4.1"
    assert result.snapshot_fingerprint
    assert result.diagnostics["preset_parameter_hashes"]
    assert result.predictions.estimate_kind == "expected_gain_proxy"
    assert result.quality["grading_model"] == "fsrs_profile_defaults"


class _PerCardGradeModel:
    model_id = "per_card"
    model_version = "1"

    def __init__(self, again_by_card: dict[str, float]) -> None:
        self._again = again_by_card

    def probabilities(self, card, at, preset, memory_model, previous_rating=None):
        again = self._again.get(card.card_id, 0.1)
        return {
            Rating.AGAIN: again,
            Rating.HARD: 0.02,
            Rating.GOOD: 1.0 - again - 0.04,
            Rating.EASY: 0.02,
        }


def test_expected_ranking_can_reverse_the_good_only_order(
    memory_model: FsrsMemoryModel,
) -> None:
    # The first card has the larger Good-branch gain but a high Again
    # probability; the second wins once the grade distribution is integrated.
    first_id = "017e121f-ef67-577e-9ed6-98c163d76c98"
    second_id = "bec19518-6dfe-54ee-8443-34dbc27bc305"
    first = make_review_card(
        first_id,
        stability=1.0,
        difficulty=3.0,
        last_review_at=PLAN_START - timedelta(days=3),
    )
    second = make_review_card(
        second_id,
        stability=2.0,
        difficulty=3.0,
        last_review_at=PLAN_START - timedelta(days=6),
    )
    result = optimize_schedule(
        make_snapshot((first, second)),
        make_scenario(daily_attempt_cap=1, total_attempt_cap=1),
        memory_model=memory_model,
        grade_model=_PerCardGradeModel({first_id: 0.55, second_id: 0.02}),
    )
    scheduled = [
        action.card_id for day in result.daily_plan for action in day.planned_actions
    ]
    assert scheduled == [second_id]


def test_grade_model_changes_the_plan_and_run_id(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = make_snapshot((make_review_card(SUBJECT_ID),))
    scenario = make_scenario()
    profile = optimize_schedule(
        snapshot,
        scenario,
        memory_model=memory_model,
        grade_model=ProfileGradeModel(),
    )
    good = optimize_schedule(
        snapshot,
        scenario,
        memory_model=memory_model,
        grade_model=FixedGradeModel(Rating.GOOD),
    )
    assert profile.run_id != good.run_id
    assert (
        profile.predictions.optimized_weighted_recall
        != good.predictions.optimized_weighted_recall
    )


def test_missing_last_rating_is_disclosed(memory_model: FsrsMemoryModel) -> None:
    result = optimize_schedule(
        make_snapshot((make_learning_card(SUBJECT_ID),)),
        make_scenario(),
        memory_model=memory_model,
    )
    assert result.diagnostics["cards_missing_last_rating"] == 1
    assert any(
        warning.startswith("prior_rating_missing") for warning in result.warnings
    )


def test_expected_attempts_are_reported_separately(
    memory_model: FsrsMemoryModel,
) -> None:
    result = optimize_schedule(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(daily_attempt_cap=1, total_attempt_cap=1),
        memory_model=memory_model,
    )
    assert result.diagnostics["planned_attempts"] == 1
    assert result.diagnostics["expected_attempts"] >= 1.0
    assert any(
        warning.startswith("expected_cost_ranking") for warning in result.warnings
    )


def test_new_card_policy_is_refused(memory_model: FsrsMemoryModel) -> None:
    scenario = make_scenario(new_card_policy=NewCardPolicy(mode="capped", maximum_per_day=5))
    with pytest.raises(UnsupportedCapability):
        optimize_schedule(_mixed_snapshot(), scenario, memory_model=memory_model)


def test_time_cap_is_refused(memory_model: FsrsMemoryModel) -> None:
    with pytest.raises(UnsupportedCapability):
        optimize_schedule(
            _mixed_snapshot(),
            make_scenario(daily_time_cap_seconds=3600),
            memory_model=memory_model,
        )


def test_non_no_review_baseline_is_refused(memory_model: FsrsMemoryModel) -> None:
    with pytest.raises(UnsupportedCapability):
        optimize_schedule(
            _mixed_snapshot(),
            make_scenario(baseline="continue_standard_policy"),
            memory_model=memory_model,
        )


def test_unknown_optimizer_is_refused(memory_model: FsrsMemoryModel) -> None:
    with pytest.raises(UnsupportedCapability):
        optimize_schedule(
            _mixed_snapshot(),
            make_scenario(),
            optimizer="monte_carlo_v1",
            memory_model=memory_model,
        )


def test_actions_have_positive_estimated_gain(memory_model: FsrsMemoryModel) -> None:
    result = optimize_schedule(_mixed_snapshot(), make_scenario(), memory_model=memory_model)
    for day in result.daily_plan:
        gains = [action.estimated_marginal_gain for action in day.planned_actions]
        assert all(gain is not None and gain > 0.0 for gain in gains)


def test_greedy_engine_is_usable_directly(memory_model: FsrsMemoryModel) -> None:
    from fsrs_exam_optimizer.optimizers import GreedyOptimizer
    from fsrs_exam_optimizer.ports import OptimizationContext

    calendar = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
    snapshot = _mixed_snapshot()
    scenario = make_scenario()
    direct = GreedyOptimizer(
        memory_model, calendar, grade_model=ProfileGradeModel()
    ).optimize(OptimizationContext(snapshot=snapshot, scenario=scenario))
    via_facade = optimize_schedule(snapshot, scenario, memory_model=memory_model)
    assert direct.to_dict() == via_facade.to_dict()


def test_mixed_episodes_never_exceed_caps(memory_model: FsrsMemoryModel) -> None:
    preset = make_preset(
        learning_steps_seconds=(60, 600),
        relearning_steps_seconds=(300, 900),
    )
    cards = (
        make_review_card(SUBJECT_ID),
        make_learning_card("44444444-4444-4444-8444-444444444444"),
        make_learning_card("55555555-5555-4555-8555-555555555555", state=CardState.RELEARNING),
        make_review_card("66666666-6666-4666-8666-666666666666"),
    )
    snapshot = make_snapshot(cards, preset=preset)
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=5)
    result = optimize_schedule(snapshot, scenario, memory_model=memory_model)

    total_attempts = 0
    for day in result.daily_plan:
        assert day.study_date in ALLOWED_DATES
        assert day.study_date not in BLACKOUT_DATES
        assert day.expected_attempts == len(day.planned_actions)
        assert day.expected_attempts <= 2
        assert day.remaining_budget is not None and day.remaining_budget >= 0
        total_attempts += day.expected_attempts
    assert total_attempts <= 5
    assert result.diagnostics["planned_attempts"] == total_attempts


def test_action_type_is_review(memory_model: FsrsMemoryModel) -> None:
    result = optimize_schedule(_mixed_snapshot(), make_scenario(), memory_model=memory_model)
    actions = [action for day in result.daily_plan for action in day.planned_actions]
    assert isinstance(actions[0], PlannedAction)
    assert all(action.action_type == "review" for action in actions)


def test_learning_state_count_is_not_dropped(memory_model: FsrsMemoryModel) -> None:
    card = make_learning_card(SUBJECT_ID)
    result = optimize_schedule(
        make_snapshot((card,)), make_scenario(), memory_model=memory_model
    )
    assert result.predictions.eligible_cards == 1
    assert result.predictions.unlearned_cards == 0
    assert card.state is CardState.LEARNING
