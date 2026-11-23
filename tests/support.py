"""Shared test builders. Synthetic values only; never real user data."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from fsrs_core.kernel.defaults import DEFAULT_FSRS6_PARAMETERS

from fsrs_exam_optimizer import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    PresetConfig,
)

SUBJECT_ID = "11111111-1111-4111-8111-111111111111"
PRESET_ID = "22222222-2222-4222-8222-222222222222"
PLAN_START = datetime(2026, 11, 22, 16, 0, tzinfo=UTC)
EXAM_AT = datetime(2026, 12, 4, 16, 0, tzinfo=UTC)
TIME_ZONE = "America/Denver"
DAY_START_HOUR = 4
ALLOWED_DATES = tuple(date(2026, 11, 22) + timedelta(days=offset) for offset in range(10))
BLACKOUT_DATES = (date(2026, 12, 2), date(2026, 12, 3))


def make_preset(**overrides: object) -> PresetConfig:
    values: dict[str, object] = {
        "preset_id": PRESET_ID,
        "parameters": DEFAULT_FSRS6_PARAMETERS,
        "desired_retention": 0.9,
        "learning_steps_seconds": (60, 600),
        "relearning_steps_seconds": (600,),
        "maximum_interval_days": 36500,
        "enable_fuzzing": True,
        "version": 0,
    }
    values.update(overrides)
    return PresetConfig(**values)  # type: ignore[arg-type]


def make_new_card(card_id: str, **overrides: object) -> CardMemoryState:
    values: dict[str, object] = {
        "card_id": card_id,
        "preset_id": PRESET_ID,
        "state": CardState.NEW,
        "step": 0,
        "stability": None,
        "difficulty": None,
        "last_review_at": None,
        "reps": 0,
        "lapses": 0,
        "created_at": PLAN_START - timedelta(days=1),
        "due_at": None,
    }
    values.update(overrides)
    return CardMemoryState(**values)  # type: ignore[arg-type]


def make_review_card(card_id: str, **overrides: object) -> CardMemoryState:
    values: dict[str, object] = {
        "card_id": card_id,
        "preset_id": PRESET_ID,
        "state": CardState.REVIEW,
        "step": None,
        "stability": 10.0,
        "difficulty": 5.0,
        "last_review_at": PLAN_START - timedelta(days=5),
        "reps": 3,
        "lapses": 0,
        "created_at": PLAN_START - timedelta(days=30),
        "due_at": PLAN_START + timedelta(days=5),
    }
    values.update(overrides)
    return CardMemoryState(**values)  # type: ignore[arg-type]


def make_learning_card(
    card_id: str,
    *,
    state: CardState = CardState.LEARNING,
    **overrides: object,
) -> CardMemoryState:
    values: dict[str, object] = {
        "card_id": card_id,
        "preset_id": PRESET_ID,
        "state": state,
        "step": 0,
        "stability": 2.0,
        "difficulty": 5.0,
        "last_review_at": PLAN_START - timedelta(hours=2),
        "reps": 1,
        "lapses": 0,
        "created_at": PLAN_START - timedelta(days=1),
        "due_at": PLAN_START,
    }
    values.update(overrides)
    return CardMemoryState(**values)  # type: ignore[arg-type]


def make_snapshot(
    cards: tuple[CardMemoryState, ...],
    *,
    preset: PresetConfig | None = None,
    snapshot_id: str = "snapshot-1",
    source_fingerprint: str = "source-1",
) -> MemorySnapshot:
    resolved = preset if preset is not None else make_preset()
    return MemorySnapshot(
        snapshot_id=snapshot_id,
        subject_id=SUBJECT_ID,
        created_at=PLAN_START,
        cards=cards,
        presets={resolved.preset_id: resolved},
        source_fingerprint=source_fingerprint,
    )


def make_scenario(**overrides: object) -> ExamScenario:
    values: dict[str, object] = {
        "scenario_id": "scenario-1",
        "exam_at": EXAM_AT,
        "plan_start_at": PLAN_START,
        "time_zone": TIME_ZONE,
        "day_start_hour": DAY_START_HOUR,
        "allowed_study_dates": ALLOWED_DATES,
        "blackout_dates": BLACKOUT_DATES,
        "daily_attempt_cap": 500,
        "total_attempt_cap": 5000,
    }
    values.update(overrides)
    return ExamScenario(**values)  # type: ignore[arg-type]
