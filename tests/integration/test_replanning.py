"""Integration: future-only rolling replanning from a progress ledger."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from uuid import NAMESPACE_DNS, uuid5

import pytest

from fsrs_exam_optimizer import (
    InvalidScenario,
    PolicyComparisonOptions,
    PolicyId,
    ProgressLedger,
    StaleSnapshot,
    UnsupportedCapability,
    rolling_replan,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.orchestration.replanning import reconcile_scenario
from tests.support import (
    ALLOWED_DATES,
    DAY_START_HOUR,
    PLAN_START,
    TIME_ZONE,
    make_review_card,
    make_scenario,
    make_snapshot,
)


def _options() -> PolicyComparisonOptions:
    return PolicyComparisonOptions(
        evaluation_rollouts=1,
        search_rollouts=1,
        search_seed=3,
        evaluation_seed=4,
    )


def _calendar() -> FsrsCalendar:
    return FsrsCalendar(TIME_ZONE, DAY_START_HOUR)


def _ledger(snapshot_fingerprint: str, **overrides: object) -> ProgressLedger:
    values: dict[str, object] = {
        "current_snapshot_fingerprint": snapshot_fingerprint,
        "completed_review_ids": ("review-b", "review-a"),
        "attempts_used_by_study_day": {
            date(2026, 11, 22): 2,
            date(2026, 11, 23): 1,
        },
        "last_real_review_at": datetime(2026, 11, 23, 18, 0, tzinfo=UTC),
        "existing_plan_id": "plan-before-reviews",
    }
    values.update(overrides)
    return ProgressLedger(**values)  # type: ignore[arg-type]


def _due_cards(count: int):  # type: ignore[no-untyped-def]
    return tuple(
        make_review_card(
            str(uuid5(NAMESPACE_DNS, f"replan-card-{index}")),
            due_at=PLAN_START,
            last_review_at=PLAN_START.replace(day=21),
        )
        for index in range(count)
    )


def test_reconcile_advances_start_and_subtracts_consumed_capacity() -> None:
    snapshot = make_snapshot(_due_cards(1))
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=10)
    adjusted, warnings = reconcile_scenario(
        snapshot,
        scenario,
        _ledger(snapshot.fingerprint()),
        calendar=_calendar(),
    )
    assert adjusted.plan_start_at == datetime(2026, 11, 23, 18, 0, tzinfo=UTC)
    assert adjusted.daily_attempt_cap is None
    assert adjusted.daily_attempt_caps is not None
    assert adjusted.daily_attempt_caps[date(2026, 11, 23)] == 1
    assert adjusted.daily_attempt_caps[date(2026, 11, 24)] == 2
    assert adjusted.total_attempt_cap == 7
    assert len(adjusted.daily_attempt_caps) == 9
    assert date(2026, 11, 22) not in adjusted.daily_attempt_caps
    assert any("remaining horizon" in warning for warning in warnings)


def test_reconcile_preserves_an_explicit_daily_cap_map() -> None:
    snapshot = make_snapshot(_due_cards(1))
    caps = {day: 2 for day in ALLOWED_DATES}
    scenario = make_scenario(
        daily_attempt_cap=None, daily_attempt_caps=caps, total_attempt_cap=10
    )
    adjusted, _ = reconcile_scenario(
        snapshot,
        scenario,
        _ledger(snapshot.fingerprint()),
        calendar=_calendar(),
    )
    assert adjusted.daily_attempt_caps is not None
    assert adjusted.daily_attempt_caps[date(2026, 11, 23)] == 1
    assert adjusted.daily_attempt_caps[date(2026, 11, 25)] == 2
    assert adjusted.total_attempt_cap == 7


def test_reconcile_advances_to_the_explicit_replan_instant() -> None:
    snapshot = make_snapshot(_due_cards(1))
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=10)
    replan_at = datetime(2026, 11, 24, 20, 0, tzinfo=UTC)
    adjusted, warnings = reconcile_scenario(
        snapshot,
        scenario,
        _ledger(snapshot.fingerprint()),
        calendar=_calendar(),
        replan_at=replan_at,
    )
    assert adjusted.plan_start_at == replan_at
    assert adjusted.daily_attempt_caps is not None
    assert date(2026, 11, 23) not in adjusted.daily_attempt_caps
    assert adjusted.daily_attempt_caps[date(2026, 11, 24)] == 2
    assert any("replan instant" in warning for warning in warnings)


def test_reconcile_rejects_invalid_replan_instants() -> None:
    snapshot = make_snapshot(_due_cards(1))
    with pytest.raises(InvalidScenario):
        reconcile_scenario(
            snapshot,
            make_scenario(),
            _ledger(snapshot.fingerprint()),
            calendar=_calendar(),
            replan_at=datetime(2026, 11, 24, 20, 0),
        )
    with pytest.raises(InvalidScenario):
        reconcile_scenario(
            snapshot,
            make_scenario(),
            _ledger(snapshot.fingerprint()),
            calendar=_calendar(),
            replan_at=datetime(2026, 12, 5, tzinfo=UTC),
        )


def test_rolling_replan_with_an_explicit_instant_is_future_only(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = make_snapshot(_due_cards(5))
    replan_at = datetime(2026, 11, 24, 20, 0, tzinfo=UTC)
    result = rolling_replan(
        snapshot,
        make_scenario(daily_attempt_cap=2, total_attempt_cap=10),
        _ledger(snapshot.fingerprint()),
        policies=(PolicyId.REGULAR_FSRS,),
        options=_options(),
        replan_at=replan_at,
        memory_model=memory_model,
    )
    regular = result.result_for(PolicyId.REGULAR_FSRS)
    assert regular is not None
    assert regular.attempts_by_day
    assert all(day >= date(2026, 11, 24) for day in regular.attempts_by_day)


def test_reconcile_rejects_stale_snapshot() -> None:
    snapshot = make_snapshot(_due_cards(1))
    with pytest.raises(StaleSnapshot):
        reconcile_scenario(
            snapshot,
            make_scenario(),
            _ledger("not-the-current-fingerprint"),
            calendar=_calendar(),
        )


def test_reconcile_rejects_usage_on_a_blackout_day() -> None:
    snapshot = make_snapshot(_due_cards(1))
    with pytest.raises(InvalidScenario):
        reconcile_scenario(
            snapshot,
            make_scenario(),
            _ledger(
                snapshot.fingerprint(),
                attempts_used_by_study_day={date(2026, 12, 2): 1},
            ),
            calendar=_calendar(),
        )


def test_reconcile_rejects_a_review_after_the_exam() -> None:
    snapshot = make_snapshot(_due_cards(1))
    with pytest.raises(InvalidScenario):
        reconcile_scenario(
            snapshot,
            make_scenario(),
            _ledger(
                snapshot.fingerprint(),
                last_real_review_at=datetime(2026, 12, 5, tzinfo=UTC),
            ),
            calendar=_calendar(),
        )


def test_reconcile_reports_committed_new_cards_and_ignored_seconds() -> None:
    snapshot = make_snapshot(_due_cards(1))
    _, warnings = reconcile_scenario(
        snapshot,
        make_scenario(),
        _ledger(
            snapshot.fingerprint(),
            committed_new_cards_by_day={date(2026, 11, 23): 3},
            seconds_used_by_study_day={date(2026, 11, 23): 90.0},
        ),
        calendar=_calendar(),
    )
    assert any("committed_new_cards_unsupported" in warning for warning in warnings)
    assert any("seconds_usage_ignored" in warning for warning in warnings)


def test_reconcile_rejects_time_budgets() -> None:
    snapshot = make_snapshot(_due_cards(1))
    with pytest.raises(UnsupportedCapability):
        reconcile_scenario(
            snapshot,
            make_scenario(daily_time_cap_seconds=60),
            _ledger(snapshot.fingerprint()),
            calendar=_calendar(),
        )


def test_rolling_replan_is_policy_aware_future_only_and_idempotent(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = make_snapshot(_due_cards(5))
    fingerprint = snapshot.fingerprint()
    scenario = make_scenario(daily_attempt_cap=2, total_attempt_cap=10)
    progress = _ledger(fingerprint)
    first = rolling_replan(
        snapshot,
        scenario,
        progress,
        options=_options(),
        memory_model=memory_model,
    )
    second = rolling_replan(
        snapshot,
        scenario,
        progress,
        options=_options(),
        memory_model=memory_model,
    )
    assert first.to_dict() == second.to_dict()
    assert first.run_id.startswith("replan-")
    assert first.policies == (
        PolicyId.NO_REVIEWS,
        PolicyId.REGULAR_FSRS,
        PolicyId.FSRS_PLUS_OPTIMIZED,
        PolicyId.FULLY_OPTIMIZED,
    )
    assert all(value is not None for value in first.comparisons.values())
    assert any("remaining horizon" in warning for warning in first.warnings)
    assert any(progress.fingerprint() in warning for warning in first.warnings)
    for result in first.policy_results:
        assert result.attempts_used <= 7
        for day, used in result.attempts_by_day.items():
            assert day >= date(2026, 11, 23)
            if result.policy is not PolicyId.FULLY_OPTIMIZED:
                assert used <= 2
        if result.policy is PolicyId.REGULAR_FSRS:
            assert result.attempts_by_day.get(date(2026, 11, 23), 0) <= 1
    assert snapshot.fingerprint() == fingerprint
    json.dumps(first.to_dict())


def test_rolling_replan_ledger_changes_the_run_id(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = make_snapshot(_due_cards(1))
    scenario = make_scenario()
    first = rolling_replan(
        snapshot,
        scenario,
        _ledger(snapshot.fingerprint(), completed_review_ids=("a",)),
        policies=(PolicyId.NO_REVIEWS,),
        options=_options(),
        memory_model=memory_model,
    )
    second = rolling_replan(
        snapshot,
        scenario,
        _ledger(snapshot.fingerprint(), completed_review_ids=("b",)),
        policies=(PolicyId.NO_REVIEWS,),
        options=_options(),
        memory_model=memory_model,
    )
    assert first.run_id != second.run_id
    assert first.shared_conditions_fingerprint != second.shared_conditions_fingerprint


def test_rolling_replan_rejects_a_stale_snapshot(
    memory_model: FsrsMemoryModel,
) -> None:
    snapshot = make_snapshot(_due_cards(1))
    with pytest.raises(StaleSnapshot):
        rolling_replan(
            snapshot,
            make_scenario(),
            _ledger("stale"),
            options=_options(),
            memory_model=memory_model,
        )
