"""Builders for parity tests: the engine's own types plus neutral equivalents."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fsrs_core.adapters.fsrs.engine import PyFsrsEngine
from fsrs_core.application.elapsed import elapsed_days
from fsrs_core.domain.card import Card
from fsrs_core.domain.config import SchedulerConfig
from fsrs_core.domain.dto import ReviewOutcome
from fsrs_core.kernel.enums import Rating as FsrsRating
from fsrs_core.kernel.enums import State as FsrsState
from fsrs_core.kernel.ids import CardId, PresetId, UserId
from fsrs_core.kernel.study_calendar import StudyCalendar

from fsrs_exam_optimizer import (
    CardMemoryState,
    CardState,
    PresetConfig,
    Rating,
    Transition,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from tests.support import DAY_START_HOUR, PRESET_ID, SUBJECT_ID, TIME_ZONE

AT = datetime(2026, 3, 1, 8, 30, tzinfo=UTC)
CARD_ID = "00000000-0000-4000-8000-0000000000aa"
ENGINE = PyFsrsEngine()


def make_model(
    *,
    time_zone: str = TIME_ZONE,
    day_start_hour: int = DAY_START_HOUR,
) -> FsrsMemoryModel:
    return FsrsMemoryModel(FsrsCalendar(time_zone, day_start_hour), SUBJECT_ID)


def make_calendar(
    *,
    time_zone: str = TIME_ZONE,
    day_start_hour: int = DAY_START_HOUR,
) -> StudyCalendar:
    return StudyCalendar.from_timezone(time_zone, day_start_hour)


def neutral_card(
    state: CardState,
    *,
    step: int | None = None,
    stability: float | None = None,
    difficulty: float | None = None,
    last_review_at: datetime | None = None,
    reps: int = 3,
    card_id: str = CARD_ID,
    preset_id: str = PRESET_ID,
) -> CardMemoryState:
    if state is CardState.NEW:
        return CardMemoryState(
            card_id=card_id,
            preset_id=preset_id,
            state=state,
            step=0,
            stability=None,
            difficulty=None,
            last_review_at=None,
            reps=0,
            created_at=AT - timedelta(days=60),
            due_at=AT,
        )
    return CardMemoryState(
        card_id=card_id,
        preset_id=preset_id,
        state=state,
        step=step,
        stability=stability if stability is not None else 10.0,
        difficulty=difficulty if difficulty is not None else 5.0,
        last_review_at=(
            last_review_at if last_review_at is not None else AT - timedelta(days=1)
        ),
        reps=reps,
        created_at=AT - timedelta(days=60),
        due_at=AT,
    )


def engine_card(card: CardMemoryState) -> Card:
    return Card(
        id=CardId(UUID(card.card_id)),
        user_id=UserId(UUID(SUBJECT_ID)),
        preset_id=PresetId(UUID(card.preset_id)),
        state=FsrsState(int(card.state)),
        step=card.step,
        stability=card.stability,
        difficulty=card.difficulty,
        due=card.due_at if card.due_at is not None else card.created_at,
        last_review=card.last_review_at,
        created_at=card.created_at,
        updated_at=card.created_at,
        reps=card.reps,
        lapses=card.lapses,
        retention_override=card.retention_override,
    )


def scheduler_config(preset: PresetConfig) -> SchedulerConfig:
    return SchedulerConfig(
        parameters=preset.parameters,
        desired_retention=preset.desired_retention,
        learning_steps=tuple(
            timedelta(seconds=step) for step in preset.learning_steps_seconds
        ),
        relearning_steps=tuple(
            timedelta(seconds=step) for step in preset.relearning_steps_seconds
        ),
        maximum_interval=preset.maximum_interval_days,
        enable_fuzzing=preset.enable_fuzzing,
    )


def assert_same_transition(adapted: Transition, direct: ReviewOutcome, context: str) -> None:
    assert adapted.state_before is CardState(int(direct.state_before)), context
    assert adapted.state_after is CardState(int(direct.state_after)), context
    assert adapted.step_before == direct.step_before, context
    assert adapted.step_after == direct.step_after, context
    assert adapted.stability_before == direct.stability_before, context
    assert adapted.stability_after == direct.stability_after, context
    assert adapted.difficulty_before == direct.difficulty_before, context
    assert adapted.difficulty_after == direct.difficulty_after, context
    assert adapted.due_at == direct.due_raw, context
    assert adapted.interval_days == direct.interval_days, context
    assert adapted.interval_seconds == direct.interval_seconds, context
    assert adapted.elapsed_study_days == direct.elapsed_study_days, context
    assert adapted.elapsed_engine_days == direct.elapsed_engine_days, context


def compare_review(
    card: CardMemoryState,
    rating: Rating,
    at: datetime,
    preset: PresetConfig,
    *,
    model: FsrsMemoryModel | None = None,
    calendar: StudyCalendar | None = None,
    context: str = "",
) -> Transition:
    resolved_model = model if model is not None else make_model()
    resolved_calendar = calendar if calendar is not None else make_calendar()
    fsrs_card = engine_card(card)
    study_days, engine_days = elapsed_days(fsrs_card, at, resolved_calendar)
    direct = ENGINE.review(
        fsrs_card,
        FsrsRating(int(rating)),
        at,
        study_days,
        engine_days,
        scheduler_config(preset),
        fuzzing=False,
    )
    adapted = resolved_model.review(card, rating, at, preset)
    assert_same_transition(adapted, direct, context or f"{card.state.name} rating={rating}")
    return adapted
