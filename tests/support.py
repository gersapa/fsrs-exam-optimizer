"""Shared test builders. Synthetic values only; never real user data."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta

from fsrs_core.kernel.defaults import DEFAULT_FSRS6_PARAMETERS

from fsrs_exam_optimizer import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    PresetConfig,
    Rating,
)
from fsrs_exam_optimizer.contracts.models import NewCardPolicy
from fsrs_exam_optimizer.ports import MemoryModel, PolicyContext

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
    values.setdefault("new_card_policy", NewCardPolicy("none", 0))
    return ExamScenario(**values)  # type: ignore[arg-type]


class FixedGradeModel:
    """Test grade model that always returns one rating with probability 1."""

    model_id = "fixed"
    model_version = "1"

    def __init__(self, rating: Rating) -> None:
        self._rating = rating

    def probabilities(
        self,
        card: CardMemoryState,
        at: datetime,
        preset: PresetConfig,
        memory_model: MemoryModel,
        previous_rating: Rating | None = None,
    ) -> Mapping[Rating, float]:
        return {rating: (1.0 if rating is self._rating else 0.0) for rating in Rating}


class SequencePolicy:
    """Choose the next card from a fixed order; one selection per card."""

    policy_id = "sequence"

    def __init__(self, card_ids: list[str]) -> None:
        self._queue = list(card_ids)

    def choose(self, context: PolicyContext) -> str | None:
        while self._queue:
            card_id = self._queue.pop(0)
            if card_id in context.eligible_card_ids:
                return card_id
        return None


class OneShotPolicy:
    """Return one card id exactly once, then stop."""

    policy_id = "one-shot"

    def __init__(self, card_id: str) -> None:
        self._card_id: str | None = card_id

    def choose(self, context: PolicyContext) -> str | None:
        card_id = self._card_id
        self._card_id = None
        return card_id


def make_revision_tier(
    studied: int,
    *,
    unseen: int = 0,
    stability_days: float = 120.0,
    difficulty: float = 5.0,
    importance_weight: float = 1.0,
    recall_target: float | None = None,
    new_recall_goal: float = 0.0,
    coverage_goal: float = 0.0,
    allow_extra_new: bool = False,
) -> object:
    """A revision tier whose every field is explicit, for tests."""
    from fsrs_exam_optimizer.contracts.revision import RevisionTierSpec

    return RevisionTierSpec(
        studied=studied,
        unseen=unseen,
        stability_days=stability_days,
        difficulty=difficulty,
        importance_weight=importance_weight,
        recall_target=recall_target,
        new_recall_goal=new_recall_goal,
        coverage_goal=coverage_goal,
        allow_extra_new=allow_extra_new,
    )


def make_revision_options(**overrides: object) -> object:
    """Revision options with every required value supplied by the test."""
    from fsrs_exam_optimizer.contracts.revision import RevisionOptions

    values: dict[str, object] = {
        "mode": "protect_ab_maximize_c",
        "missed_fraction": 0.0,
        "pattern": "both",
        "minimum_joint_success": 1.0,
        "attempt_seconds": 12,
        "search_rollouts": 2,
        "validation_rollouts": 8,
        "seed": 193,
        "regular_new_per_day": 0,
        "additional_new_tiers": (),
        "new_minimum_recalls": (0.0, 0.0, 0.0),
        "coverage_minimum_recalls": (0.0, 0.0, 0.0),
        "allowed_new_tiers": None,
        "fixed_protection_quota": None,
        "timing_search": "soo",
    }
    values.update(overrides)
    return RevisionOptions(**values)  # type: ignore[arg-type]
