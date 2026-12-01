"""Run a forward forecast, compare policies, and test daily workloads."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

from revision_planner import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    NewCardPolicy,
    Options,
    Rating,
    RevisionPlanner,
    compare_strategies,
    find_daily_workload,
)
from revision_planner.fsrs_adapter import default_fsrs6_preset


def build_planner() -> RevisionPlanner:
    start = datetime(2026, 12, 1, 11, tzinfo=UTC)
    preset = default_fsrs6_preset(
        str(UUID(int=90)),
        desired_retention=0.80,
        learning_steps_seconds=(600, 7200),
    )
    cards = tuple(
        CardMemoryState(
            card_id=str(UUID(int=index)),
            preset_id=preset.preset_id,
            state=CardState.REVIEW,
            created_at=start - timedelta(days=60),
            stability=8,
            difficulty=5,
            last_review_at=start - timedelta(days=6),
            due_at=start,
            reps=3,
            user_priority=(index - 1) // 4 + 1,
        )
        for index in range(1, 13)
    )
    snapshot = MemorySnapshot(
        "example", str(UUID(int=91)), start, cards, {preset.preset_id: preset}
    )
    scenario = ExamScenario(
        "example",
        exam_at=start + timedelta(days=5),
        plan_start_at=start,
        time_zone="America/Denver",
        daily_attempt_cap=6,
        daily_time_cap_seconds=1800,
        blackout_dates=((start + timedelta(days=4)).date(),),
        new_card_policy=NewCardPolicy("none", 0),
    )
    options = Options(
        mode="protect_ab_maximize_c",
        a_floor=0.90,
        b_floor=0.85,
        pattern="none",
        search_rollouts=2,
        validation_rollouts=3,
        seed=193,
    )
    return RevisionPlanner(snapshot, scenario, options)


def run_example() -> dict:
    planner = build_planner()
    plan = planner.plan()
    comparison = compare_strategies(planner, optimized_policy=plan.adaptive.policy)
    search = find_daily_workload(planner, (0, 2, 4, 6))
    session = planner.session(plan.eligible_days[0], plan.adaptive.policy)
    attempt = session.next()
    if attempt is not None:
        session.rate(attempt, Rating.GOOD)
    forecast = plan.adaptive.forecasts[0]
    return {
        "memory_engine": plan.memory_version,
        "eligible_days": [day.isoformat() for day in plan.eligible_days],
        "tier_sizes": plan.tier_sizes,
        "forecast_passed": plan.adaptive.passed_validation,
        "expected_recalls_by_tier": forecast.recalls,
        "expected_attempts": forecast.attempts,
        "policy_attempts": {
            strategy: result.forecasts[0].attempts for strategy, result in comparison.results
        },
        "tested_daily_caps": [point.value for point in search.points],
        "passing_daily_cap": search.best.value if search.best else None,
        "rated_card": attempt.card_id if attempt else None,
        "attempts_after_rating": session.used,
    }


if __name__ == "__main__":
    print(json.dumps(run_example(), indent=2))
