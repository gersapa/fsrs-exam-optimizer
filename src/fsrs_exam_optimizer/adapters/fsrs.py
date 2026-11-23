"""``fsrs_core`` implementations of the memory and calendar ports.

This is the only package inside the library allowed to import ``fsrs_core``.
Every FSRS-6 formula and the card state machine stay in the authoritative
engine; the adapter only converts neutral DTOs into engine primitives.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from uuid import UUID

from fsrs_core import __version__ as fsrs_core_version
from fsrs_core.adapters.fsrs.engine import PyFsrsEngine
from fsrs_core.application.elapsed import elapsed_days
from fsrs_core.domain.card import Card
from fsrs_core.domain.config import SchedulerConfig
from fsrs_core.domain.dto import ReviewOutcome
from fsrs_core.kernel.enums import Rating as FsrsRating
from fsrs_core.kernel.enums import State as FsrsState
from fsrs_core.kernel.errors import FsrsCoreError
from fsrs_core.kernel.ids import CardId, PresetId, UserId
from fsrs_core.kernel.study_calendar import StudyCalendar
from fsrs_core.kernel.study_day import StudyDay

from ..contracts.errors import (
    InvalidMemorySnapshot,
    InvalidScenario,
    UnsupportedCapability,
)
from ..contracts.models import (
    CardMemoryState,
    CardState,
    PresetConfig,
    Rating,
    Transition,
)
from ..ports.memory import Elapsed, supports_fuzz_draw


def _neutral_state(value: FsrsState) -> CardState:
    return CardState(int(value))


class FsrsCalendar:
    """``StudyCalendar`` adapter with neutral ``date``/``datetime`` values."""

    def __init__(self, time_zone: str, day_start_hour: int = 4) -> None:
        try:
            self._calendar = StudyCalendar.from_timezone(time_zone, day_start_hour)
        except FsrsCoreError as exc:
            raise InvalidScenario(str(exc)) from exc

    @property
    def raw(self) -> StudyCalendar:
        """The bound ``fsrs_core`` calendar; used only by the FSRS adapter."""
        return self._calendar

    def study_day(self, at: datetime) -> date:
        try:
            return self._calendar.study_day(at).value
        except FsrsCoreError as exc:
            raise InvalidScenario(str(exc)) from exc

    def day_start(self, day: date) -> datetime:
        return self._calendar.day_start(StudyDay.from_date(day))

    def elapsed_study_days(self, start: datetime, end: datetime) -> int:
        try:
            return self._calendar.elapsed_study_days(start, end)
        except FsrsCoreError as exc:
            raise InvalidScenario(str(exc)) from exc


class FsrsMemoryModel:
    """Neutral memory port over the authoritative Rust engine."""

    engine_id = "fsrs_core"
    engine_version = fsrs_core_version

    def __init__(
        self,
        calendar: FsrsCalendar,
        subject_id: str,
        engine: PyFsrsEngine | None = None,
    ) -> None:
        try:
            self._user_id = UserId(UUID(subject_id))
        except (AttributeError, TypeError, ValueError) as exc:
            raise InvalidMemorySnapshot("subject_id must be a UUID string") from exc
        self._calendar = calendar
        self._engine = engine if engine is not None else PyFsrsEngine()

    def _card(self, card: CardMemoryState) -> Card:
        try:
            return Card(
                id=CardId(UUID(card.card_id)),
                user_id=self._user_id,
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
        except FsrsCoreError as exc:
            raise InvalidMemorySnapshot(str(exc)) from exc

    @staticmethod
    def _config(preset: PresetConfig) -> SchedulerConfig:
        try:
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
        except FsrsCoreError as exc:
            raise InvalidMemorySnapshot(str(exc)) from exc

    def _effective_config(
        self,
        card: CardMemoryState,
        preset: PresetConfig,
    ) -> SchedulerConfig:
        config = self._config(preset)
        if card.retention_override is not None:
            return config.with_retention(card.retention_override)
        return config

    def _elapsed(self, fsrs_card: Card, at: datetime) -> Elapsed:
        study_days, engine_days = elapsed_days(fsrs_card, at, self._calendar.raw)
        return Elapsed(study_days, engine_days)

    @staticmethod
    def _transition(outcome: ReviewOutcome) -> Transition:
        return Transition(
            rating=Rating(int(outcome.rating)),
            state_before=_neutral_state(outcome.state_before),
            step_before=outcome.step_before,
            stability_before=outcome.stability_before,
            difficulty_before=outcome.difficulty_before,
            state_after=_neutral_state(outcome.state_after),
            step_after=outcome.step_after,
            stability_after=outcome.stability_after,
            difficulty_after=outcome.difficulty_after,
            due_at=outcome.due_raw,
            interval_days=outcome.interval_days,
            interval_seconds=outcome.interval_seconds,
            elapsed_study_days=outcome.elapsed_study_days,
            elapsed_engine_days=outcome.elapsed_engine_days,
        )

    def review(
        self,
        card: CardMemoryState,
        rating: Rating,
        at: datetime,
        preset: PresetConfig,
        *,
        fuzz_draw: float | None = None,
    ) -> Transition:
        fsrs_card = self._card(card)
        elapsed = self._elapsed(fsrs_card, at)
        if fuzz_draw is not None and not supports_fuzz_draw(self._engine):
            raise UnsupportedCapability(
                "the injected fsrs engine does not accept a seedable fuzz draw; "
                "fsrs-full >= 0.4.1 is required for the fuzz sensitivity preview"
            )
        try:
            outcome = self._engine.review(
                fsrs_card,
                FsrsRating(int(rating)),
                at,
                elapsed.study_days,
                elapsed.engine_days,
                self._effective_config(card, preset),
                fuzzing=fuzz_draw is not None,
                fuzz_draw=fuzz_draw,
            )
        except FsrsCoreError as exc:
            raise InvalidMemorySnapshot(str(exc)) from exc
        return self._transition(outcome)

    def preview(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
    ) -> Mapping[Rating, Transition]:
        fsrs_card = self._card(card)
        elapsed = self._elapsed(fsrs_card, at)
        try:
            outcomes = self._engine.preview(
                fsrs_card,
                at,
                elapsed.study_days,
                elapsed.engine_days,
                self._effective_config(card, preset),
            )
        except FsrsCoreError as exc:
            raise InvalidMemorySnapshot(str(exc)) from exc
        return {
            Rating(int(rating)): self._transition(outcome)
            for rating, outcome in outcomes.items()
        }

    def retrievability(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
    ) -> float:
        fsrs_card = self._card(card)
        elapsed = self._elapsed(fsrs_card, at)
        try:
            return self._engine.retrievability(
                fsrs_card,
                at,
                elapsed.engine_days,
                self._effective_config(card, preset),
            )
        except FsrsCoreError as exc:
            raise InvalidMemorySnapshot(str(exc)) from exc

    def retrievability_at(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
    ) -> float:
        if card.stability is None or card.last_review_at is None:
            raise InvalidMemorySnapshot(
                "RSD requires stability and a last review; NEW cards have neither"
            )
        elapsed = self._calendar.elapsed_study_days(card.last_review_at, at)
        try:
            return self._engine.retrievability_at(
                card.stability,
                elapsed,
                preset.decay,
            )
        except FsrsCoreError as exc:
            raise InvalidMemorySnapshot(str(exc)) from exc

    def elapsed(self, card: CardMemoryState, at: datetime) -> Elapsed:
        return self._elapsed(self._card(card), at)

    def validate_preset(self, preset: PresetConfig) -> None:
        try:
            self._engine.validate_config(self._config(preset))
        except FsrsCoreError as exc:
            raise InvalidMemorySnapshot(str(exc)) from exc
