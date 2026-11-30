"""End-to-end revision simulations on small synthetic collections."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from fsrs_exam_optimizer import (
    DEFAULT_REVISION_STRATEGIES,
    ExamScenario,
    PolicyId,
    RevisionRequest,
    RevisionSearchRequest,
    SyntheticRevisionCollection,
    run_revision_simulation,
)
from fsrs_exam_optimizer.adapters.fsrs import default_fsrs6_preset
from fsrs_exam_optimizer.contracts.models import NewCardPolicy
from tests.support import make_revision_options, make_revision_tier

START = datetime(2026, 10, 1, 4, tzinfo=UTC)


def make_request(**overrides: object) -> RevisionRequest:
    preset = default_fsrs6_preset(str(UUID(int=90)), desired_retention=0.9, enable_fuzzing=False)
    scenario = ExamScenario(
        "sim-1",
        START + timedelta(days=7),
        START,
        "UTC",
        daily_attempt_cap=20,
        blackout_dates=((START + timedelta(days=6)).date(),),
        new_card_policy=NewCardPolicy("none", 0),
    )
    collection = SyntheticRevisionCollection(
        tiers=(
            make_revision_tier(8, unseen=0, recall_target=0.95),
            make_revision_tier(8, unseen=0, recall_target=0.85),
            make_revision_tier(8, unseen=0),
        ),
        preset=preset,
        subject_id=str(UUID(int=91)),
        deck_ids=(str(UUID(int=200)), str(UUID(int=201))),
        deck_weights=(5.0, 5.0),
    )
    values: dict[str, object] = {
        "scenario": scenario,
        "collection": collection,
        "options": make_revision_options(
            seed=194, search_rollouts=1, validation_rollouts=2
        ),
        "strategies": DEFAULT_REVISION_STRATEGIES,
        "recall_at": None,
        "card_sample_per_tier": 20,
    }
    values.update(overrides)
    return RevisionRequest(**values)  # type: ignore[arg-type]


def test_forward_simulation_reports_four_strategies_and_a_plan() -> None:
    result = run_revision_simulation(make_request(), workers=1)

    assert [policy for policy, _ in result.strategies] == [
        PolicyId.NO_REVIEWS,
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    ]
    assert result.plan is not None
    assert result.plan.adaptive.passed_validation
    assert result.engine_id == "revision_planner"
    assert result.snapshot_fingerprint
    assert result.run_id.startswith("revision-")
    assert result.seed == 194
    assert result.warnings


def test_optimizer_never_forecasts_fewer_recalls_than_no_reviews() -> None:
    result = run_revision_simulation(make_request(), workers=1)

    baseline = result.alternative_for(PolicyId.NO_REVIEWS)
    optimized = result.alternative_for(PolicyId.FULLY_OPTIMIZED)

    assert baseline is not None and optimized is not None
    for base, best in zip(
        baseline.forecasts[0].recalls, optimized.forecasts[0].recalls, strict=True
    ):
        assert best >= base


def test_same_request_reproduces_the_same_result() -> None:
    first = run_revision_simulation(make_request(), workers=1)
    second = run_revision_simulation(make_request(), workers=1)

    assert first.to_dict() == second.to_dict()


@pytest.mark.parametrize("goal", ["start", "frontier"])
def test_backward_start_can_precede_synthetic_scenario_window(goal: str) -> None:
    base = make_request()
    exam = base.scenario.exam_at
    scenario = replace(base.scenario, plan_start_at=exam - timedelta(days=31),
                       daily_attempt_cap=0, blackout_dates=())
    reverse = RevisionSearchRequest(goal, (0,), (31, 365), (0,), "no_study")
    request = replace(base, scenario=scenario, reverse=reverse)
    result = run_revision_simulation(request, workers=1)
    assert result.reverse is not None
    search = result.reverse.search if goal == "start" else result.reverse.frontier[0][1]
    assert search is not None
    assert [point.calendar_days_before_exam for point in search.points] == [31, 365]
    assert all(point.plan is not None for point in search.points)
    assert request.scenario.plan_start_at == exam - timedelta(days=31)


def test_card_comparison_samples_existing_cards_with_timelines() -> None:
    result = run_revision_simulation(make_request(), workers=1)

    comparison = result.card_comparison
    assert comparison is not None
    assert comparison.sample_seed == 194
    assert len(comparison.cards) == 24
    assert len(comparison.tiers) == 3
    for card in comparison.cards:
        policies = [policy for policy, _ in card.strategies]
        assert policies == [PolicyId.REGULAR_FSRS, PolicyId.FULLY_OPTIMIZED]
        for _, trace in card.strategies:
            assert trace.timeline.points
            assert trace.timeline.points[-1][0] == comparison.exam


def test_reverse_workload_search_returns_every_test_point() -> None:
    result = run_revision_simulation(
        make_request(
            strategies=(),
            reverse=RevisionSearchRequest(
                goal="workload",
                daily_caps=(10, 20, 30),
                days_before_exam=(2, 4, 6),
                new_caps=(0, 25, 50),
                pre_revision="no_study",
            ),
        ),
        workers=1,
    )

    assert result.reverse is not None
    assert result.reverse.goal == "workload"
    search = result.reverse.search
    assert search is not None
    assert search.status == "feasible"
    assert [point.value for point in search.points] == [10, 20, 30]
    assert search.best is not None
    assert search.best.passed


def test_reverse_start_search_can_report_no_passing_candidate() -> None:
    result = run_revision_simulation(
        make_request(
            strategies=(),
            reverse=RevisionSearchRequest(
                goal="start",
                days_before_exam=(1, 2),
                daily_caps=(10,),
                new_caps=(0,),
                pre_revision="no_study",
            ),
            options=make_revision_options(
                seed=194, search_rollouts=1, validation_rollouts=1
            ),
        ),
        workers=1,
    )

    assert result.reverse is not None
    search = result.reverse.search
    assert search is not None
    assert search.status in ("feasible", "no_passing_candidate", "partial")
    assert all(point.usable_days >= 0 for point in search.points)


def test_workers_must_be_a_positive_integer() -> None:
    with pytest.raises(ValueError):
        run_revision_simulation(make_request(), workers=0)


def test_uncapped_revision_uses_available_time_and_accepts_more_unseen_in_each_tier() -> None:
    from dataclasses import replace

    request = make_request()
    tiers = tuple(replace(tier, unseen=9) for tier in request.collection.tiers)
    collection = replace(request.collection, tiers=tiers)
    scenario = replace(request.scenario, daily_attempt_cap=None, daily_time_cap_seconds=60)
    options = replace(request.options, mode="protect_a", vital_relearning_after=0)
    tiers = (tiers[0], replace(tiers[1], recall_target=None), tiers[2])
    request = replace(request, scenario=scenario, collection=replace(collection, tiers=tiers), options=options)
    assert not options.relearning_thresholds
    assert replace(options, vital_relearning_after=20).relearning_thresholds == {1: 20}
    assert replace(options, reassess_vital_relearning=True).relearning_thresholds == {1: 0}

    result = run_revision_simulation(request, workers=1)
    optimized = result.alternative_for(PolicyId.FULLY_OPTIMIZED)
    assert optimized is not None
    assert 0 < optimized.forecasts[0].attempts <= len(result.study_days) * (60 // options.attempt_seconds)

    capped = replace(request, scenario=replace(scenario, daily_attempt_cap=0))
    result = run_revision_simulation(capped, workers=1)
    optimized = result.alternative_for(PolicyId.FULLY_OPTIMIZED)
    assert optimized is not None
    assert optimized.forecasts[0].attempts == 0
