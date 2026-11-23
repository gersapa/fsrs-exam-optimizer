"""Integration: two-policy comparison through the simulator and facade."""

from __future__ import annotations

from datetime import timedelta

import pytest

from fsrs_exam_optimizer import (
    NewCardPolicy,
    PolicyComparisonOptions,
    PolicyId,
    ScheduleStatus,
    UnsupportedCapability,
    compare_policies,
    compare_policies_fuzz_preview,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsMemoryModel
from tests.support import (
    PLAN_START,
    SUBJECT_ID,
    make_learning_card,
    make_review_card,
    make_scenario,
    make_snapshot,
)


def _snapshot():  # type: ignore[no-untyped-def]
    return make_snapshot(
        (
            make_review_card(SUBJECT_ID, stability=6.0),
            make_review_card("44444444-4444-4444-8444-444444444444", stability=12.0),
            make_learning_card("55555555-5555-4555-8555-555555555555"),
        )
    )


def test_compare_policies_refuses_time_caps(
    memory_model: FsrsMemoryModel,
) -> None:
    scenario = make_scenario(daily_time_cap_seconds=3600)
    with pytest.raises(UnsupportedCapability):
        compare_policies(_snapshot(), scenario, memory_model=memory_model)


def test_compare_policies_refuses_new_card_introduction(
    memory_model: FsrsMemoryModel,
) -> None:
    scenario = make_scenario(
        new_card_policy=NewCardPolicy(mode="capped", maximum_per_day=5)
    )
    with pytest.raises(UnsupportedCapability):
        compare_policies(_snapshot(), scenario, memory_model=memory_model)


def test_work_unit_budget_marks_policy_results_partial(
    memory_model: FsrsMemoryModel,
) -> None:
    options = PolicyComparisonOptions(evaluation_rollouts=2, work_unit_budget=1)
    comparison = compare_policies(
        _snapshot(), make_scenario(), options=options, memory_model=memory_model
    )
    assert any(
        "work_unit_budget" in warning for warning in comparison.warnings
    )
    for result in comparison.policy_results:
        if result.policy is PolicyId.NO_REVIEWS:
            assert result.status is ScheduleStatus.FEASIBLE
            continue
        assert result.status is ScheduleStatus.PARTIAL
        assert result.work_units_allowed == 2
        assert result.work_units_used is not None
        assert result.work_units_used <= result.work_units_allowed
        assert any(
            "truncated_result" in warning for warning in result.warnings
        )


def test_deadline_marks_policy_results_partial(
    memory_model: FsrsMemoryModel,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Make the wall-clock guard deterministic: the comparison starts at t=0
    # with a 1 ms guard, while the simulator sees t=10 s and stops immediately.
    class _Clock:
        def __init__(self, value: float) -> None:
            self.value = value

        def monotonic(self) -> float:
            return self.value

    monkeypatch.setattr(
        "fsrs_exam_optimizer.evaluation.policy_comparison.time", _Clock(0.0)
    )
    monkeypatch.setattr(
        "fsrs_exam_optimizer.evaluation.policy_runners.time", _Clock(10.0)
    )
    monkeypatch.setattr(
        "fsrs_exam_optimizer.simulation.events.time", _Clock(10.0)
    )
    options = PolicyComparisonOptions(evaluation_rollouts=2, deadline_seconds=0.001)
    comparison = compare_policies(
        _snapshot(), make_scenario(), options=options, memory_model=memory_model
    )
    assert any("deadline_seconds" in warning for warning in comparison.warnings)
    for result in comparison.policy_results:
        if result.policy is PolicyId.NO_REVIEWS:
            continue
        assert result.status is ScheduleStatus.PARTIAL
        assert result.work_units_used == 0


def test_fuzz_preview_is_labeled_reproducible_and_separate(
    memory_model: FsrsMemoryModel,
) -> None:
    options = PolicyComparisonOptions(evaluation_rollouts=2, search_rollouts=1)
    first = compare_policies_fuzz_preview(
        _snapshot(),
        make_scenario(),
        fuzz_seed=7,
        options=options,
        memory_model=memory_model,
    )
    second = compare_policies_fuzz_preview(
        _snapshot(),
        make_scenario(),
        fuzz_seed=7,
        options=options,
        memory_model=memory_model,
    )
    assert first.fuzz_preview is True
    assert first.fuzz_seed == 7
    assert first.run_id == second.run_id
    assert first.to_dict() == second.to_dict()
    assert any(
        "fuzz_sensitivity_preview" in warning for warning in first.warnings
    )

    primary = compare_policies(
        _snapshot(), make_scenario(), options=options, memory_model=memory_model
    )
    assert primary.fuzz_preview is False
    assert primary.fuzz_seed is None
    assert primary.run_id != first.run_id
    assert not any(
        "fuzz_sensitivity_preview" in warning for warning in primary.warnings
    )


def test_compare_no_reviews_and_regular_fsrs(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = _snapshot()
    fingerprint = snapshot.fingerprint()
    scenario = make_scenario(daily_attempt_cap=10, total_attempt_cap=20)
    options = PolicyComparisonOptions(evaluation_rollouts=3, evaluation_seed=11)
    comparison = compare_policies(
        snapshot,
        scenario,
        policies=(PolicyId.NO_REVIEWS, PolicyId.REGULAR_FSRS),
        options=options,
        memory_model=memory_model,
    )

    assert comparison.policies == (PolicyId.NO_REVIEWS, PolicyId.REGULAR_FSRS)
    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    assert regular is not None
    assert regular.attempts_used > 0
    assert regular.daily_schedule
    assert regular.uncertainty.sample_count == 3
    assert regular.rollout_recalls is not None
    assert len(regular.rollout_recalls) == 3
    value = comparison.comparisons["regular_vs_none"]
    assert value is not None
    assert value.denominator is PolicyId.NO_REVIEWS
    assert value.difference == (
        regular.weighted_recall
        - comparison.result_for(PolicyId.NO_REVIEWS).weighted_recall  # type: ignore[union-attr]
    )
    assert snapshot.fingerprint() == fingerprint

    replay = compare_policies(
        snapshot,
        scenario,
        policies=(PolicyId.NO_REVIEWS, PolicyId.REGULAR_FSRS),
        options=options,
        memory_model=memory_model,
    )
    assert replay.to_dict() == comparison.to_dict()


def test_regular_fsrs_attempts_stay_within_caps(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = _snapshot()
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=3)
    comparison = compare_policies(
        snapshot,
        scenario,
        policies=(PolicyId.REGULAR_FSRS,),
        options=PolicyComparisonOptions(evaluation_rollouts=2),
        memory_model=memory_model,
    )
    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    assert regular is not None
    assert regular.attempts_used <= 3
    assert all(count <= 2 for count in regular.attempts_by_day.values())


def test_supplemental_policy_uses_residual_capacity_only(
    memory_model: FsrsMemoryModel,
) -> None:
    extra = make_review_card(
        "66666666-6666-4666-8666-666666666666",
        stability=2.0,
        difficulty=5.0,
        last_review_at=PLAN_START - timedelta(days=20),
        due_at=PLAN_START + timedelta(days=30),
    )
    snapshot = make_snapshot(
        (
            make_review_card(SUBJECT_ID, stability=6.0),
            make_learning_card("55555555-5555-4555-8555-555555555555"),
            extra,
        )
    )
    scenario = make_scenario(daily_attempt_cap=10, total_attempt_cap=20)
    comparison = compare_policies(
        snapshot,
        scenario,
        policies=(
            PolicyId.NO_REVIEWS,
            PolicyId.REGULAR_FSRS,
            PolicyId.FSRS_PLUS_OPTIMIZED,
        ),
        options=PolicyComparisonOptions(evaluation_rollouts=2),
        memory_model=memory_model,
    )
    regular = comparison.result_for(PolicyId.REGULAR_FSRS)
    supplemental = comparison.result_for(PolicyId.FSRS_PLUS_OPTIMIZED)
    assert regular is not None and supplemental is not None
    assert supplemental.attempts_used >= regular.attempts_used
    assert supplemental.daily_schedule
    assert supplemental.attempts_used <= 20
    assert all(count <= 10 for count in supplemental.attempts_by_day.values())
    assert comparison.comparisons["supplemental_vs_regular"] is not None
