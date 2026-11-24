"""Bounded Monte Carlo Policy D behavior and contract."""

from __future__ import annotations

from datetime import timedelta

import pytest

from fsrs_exam_optimizer import (
    NewCardPolicy,
    OptimizerOptions,
    PolicyComparisonOptions,
    PolicyId,
    UnsupportedCapability,
    compare_policies,
    optimize_schedule,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.adapters.grade_model import ProfileGradeModel
from fsrs_exam_optimizer.optimizers.monte_carlo import (
    RANK_MODES,
    MonteCarloPolicyEvaluator,
)
from tests.support import (
    DAY_START_HOUR,
    PLAN_START,
    SUBJECT_ID,
    TIME_ZONE,
    make_review_card,
    make_scenario,
    make_snapshot,
)


def _snapshot():  # type: ignore[no-untyped-def]
    return make_snapshot(
        (
            make_review_card(SUBJECT_ID, stability=2.0),
            make_review_card(
                "44444444-4444-4444-8444-444444444444",
                stability=1.0,
                last_review_at=PLAN_START - timedelta(days=40),
                due_at=PLAN_START + timedelta(days=20),
            ),
        )
    )


def _options() -> OptimizerOptions:
    return OptimizerOptions(
        seed=11,
        search_rollouts=1,
        evaluation_rollouts=2,
        search_seed=101,
        evaluation_seed=202,
    )


def test_monte_carlo_optimize_returns_a_schedule(memory_model: FsrsMemoryModel) -> None:
    scenario = make_scenario(
        daily_attempt_cap=5,
        total_attempt_cap=5,
        optimizer=_options(),
    )
    result = optimize_schedule(
        _snapshot(),
        scenario,
        optimizer="monte_carlo",
        memory_model=memory_model,
    )
    assert result.engine_id == "monte_carlo_v1"
    assert result.status.value == "feasible"
    assert result.predictions.estimate_kind == "monte_carlo"
    assert result.seed == 202
    assert result.run_id.startswith("mc-")
    assert result.quality["best_found"] is True
    assert result.quality["simulation_count"] == 2
    assert result.diagnostics["chosen_rank_mode"] in RANK_MODES
    assert set(result.diagnostics["candidate_recalls"]) == set(RANK_MODES)
    assert result.diagnostics["search_seed"] == 101
    assert result.diagnostics["evaluation_seed"] == 202
    assert "expected_gain" in RANK_MODES
    assert result.quality["grading_model"] == "fsrs_profile_defaults"
    assert result.diagnostics["grade_model_id"] == "fsrs_profile_defaults"


def test_monte_carlo_is_reproducible(memory_model: FsrsMemoryModel) -> None:
    scenario = make_scenario(optimizer=_options())
    first = optimize_schedule(
        _snapshot(), scenario, optimizer="monte_carlo", memory_model=memory_model
    )
    second = optimize_schedule(
        _snapshot(), scenario, optimizer="monte_carlo", memory_model=memory_model
    )
    assert first.to_dict() == second.to_dict()


def test_monte_carlo_evaluator_reports_search_candidates(
    memory_model: FsrsMemoryModel,
) -> None:
    scenario = make_scenario(optimizer=_options())
    evaluator = MonteCarloPolicyEvaluator(
        memory_model,
        ProfileGradeModel(),
        FsrsCalendar(TIME_ZONE, DAY_START_HOUR),
    )
    detailed = evaluator.evaluate_detailed(
        _snapshot(),
        scenario,
        PolicyId.FULLY_OPTIMIZED,
        PolicyComparisonOptions(
            evaluation_rollouts=2,
            search_rollouts=1,
            search_seed=7,
            evaluation_seed=8,
        ),
    )
    assert detailed.chosen_rank_mode in RANK_MODES
    assert set(detailed.candidate_recalls) == set(RANK_MODES)
    assert detailed.result.provenance.engine_id == "monte_carlo_v1"
    assert any("best_found" in warning for warning in detailed.result.warnings)


def test_monte_carlo_refuses_time_and_new_cards(memory_model: FsrsMemoryModel) -> None:
    with pytest.raises(UnsupportedCapability):
        optimize_schedule(
            _snapshot(),
            make_scenario(daily_time_cap_seconds=60),
            optimizer="monte_carlo",
            memory_model=memory_model,
        )
    with pytest.raises(UnsupportedCapability):
        optimize_schedule(
            _snapshot(),
            make_scenario(new_card_policy=NewCardPolicy(mode="capped", maximum_per_day=1)),
            optimizer="monte_carlo",
            memory_model=memory_model,
        )


def test_monte_carlo_appears_in_four_policy_comparison(
    memory_model: FsrsMemoryModel,
) -> None:
    comparison = compare_policies(
        _snapshot(),
        make_scenario(daily_attempt_cap=5, total_attempt_cap=5),
        options=PolicyComparisonOptions(
            evaluation_rollouts=2,
            search_rollouts=1,
            search_seed=7,
            evaluation_seed=8,
        ),
        memory_model=memory_model,
    )
    optimized = comparison.result_for(PolicyId.FULLY_OPTIMIZED)
    assert optimized is not None
    assert optimized.provenance.engine_id == "monte_carlo_v1"
    assert optimized.uncertainty.sample_count == 2
    assert comparison.search_rollouts == 1
    assert comparison.evaluation_rollouts == 2
