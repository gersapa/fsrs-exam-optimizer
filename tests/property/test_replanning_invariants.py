"""Property tests for the remaining-horizon budget reconciliation."""

from __future__ import annotations

from datetime import UTC, date, datetime

from hypothesis import given, settings
from hypothesis import strategies as st

from fsrs_exam_optimizer import ProgressLedger
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar
from fsrs_exam_optimizer.orchestration.replanning import reconcile_scenario
from tests.support import (
    ALLOWED_DATES,
    DAY_START_HOUR,
    TIME_ZONE,
    make_review_card,
    make_scenario,
    make_snapshot,
)

_DAILY_CAP = 3
_TOTAL_CAP = 20
_REPLAN_AT = datetime(2026, 11, 23, 18, 0, tzinfo=UTC)


@settings(max_examples=40, deadline=None)
@given(
    used=st.lists(
        st.integers(min_value=0, max_value=6),
        min_size=len(ALLOWED_DATES),
        max_size=len(ALLOWED_DATES),
    )
)
def test_remaining_caps_never_turn_consumed_capacity_into_extra_work(
    used: list[int],
) -> None:
    calendar = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
    snapshot = make_snapshot(
        (
            make_review_card(
                "33333333-3333-4333-8333-333333333333",
                due_at=_REPLAN_AT,
            ),
        )
    )
    scenario = make_scenario(
        daily_attempt_cap=_DAILY_CAP, total_attempt_cap=_TOTAL_CAP
    )
    usage = dict(zip(ALLOWED_DATES, used, strict=True))
    adjusted, _ = reconcile_scenario(
        snapshot,
        scenario,
        ProgressLedger(
            current_snapshot_fingerprint=snapshot.fingerprint(),
            attempts_used_by_study_day=usage,
            last_real_review_at=_REPLAN_AT,
        ),
        calendar=calendar,
    )
    caps = adjusted.daily_attempt_caps
    assert caps is not None
    for day, cap in caps.items():
        assert cap == max(0, _DAILY_CAP - usage.get(day, 0))
        assert cap <= _DAILY_CAP
    assert adjusted.total_attempt_cap == max(0, _TOTAL_CAP - sum(used))
    assert adjusted.plan_start_at == _REPLAN_AT
    assert all(day >= date(2026, 11, 23) for day in caps)
