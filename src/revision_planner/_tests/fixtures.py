"""Seed state and deterministic ratings for synthetic simulations."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fsrs_core.kernel.defaults import DEFAULT_FSRS6_PARAMETERS

from revision_planner import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    NewCardPolicy,
    PresetConfig,
    Rating,
)


class GoodGrades:
    model_id = "fixture-good"
    model_version = "1"

    def probabilities(self, card, at, preset, memory_model, previous_rating=None):
        return {rating: float(rating == Rating.GOOD) for rating in Rating}


def fixture():
    start = datetime(2026, 10, 1, 4, tzinfo=UTC)
    preset = PresetConfig(str(UUID(int=90)), DEFAULT_FSRS6_PARAMETERS, desired_retention=0.9)
    cards = tuple(
        CardMemoryState(
            str(UUID(int=i)), preset.preset_id, CardState.REVIEW,
            start-timedelta(days=100), stability=8, difficulty=5,
            last_review_at=start-timedelta(days=6), due_at=start,
            user_priority=(i-1)//8+1, reps=3,
        ) for i in range(1, 25)
    )
    snapshot = MemorySnapshot("test", str(UUID(int=91)), start, cards,
                              {preset.preset_id: preset})
    scenario = ExamScenario("test", start+timedelta(days=7), start, "UTC",
                            new_card_policy=NewCardPolicy("none", 0),
                            blackout_dates=((start+timedelta(days=6)).date(),),
                            daily_attempt_cap=8, daily_time_cap_seconds=1800)
    return snapshot, scenario
