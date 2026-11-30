"""Deterministic synthetic collections for revision simulation.

The simulator runs without application data: it derives every card from the tier
specs, the FSRS preset, and one seed. The sampling order is part of the contract
because it fixes the numbers every published experiment reproduces.
"""

from __future__ import annotations

import json
import math
from datetime import timedelta
from hashlib import sha256
from random import Random
from uuid import UUID

from ..contracts.models import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
)
from ..contracts.revision import SyntheticRevisionCollection

SYNTHETIC_SNAPSHOT_ID = "synthetic-revision"
_STUDIED_REPS = 3
_CREATED_BEFORE_START_DAYS = 500


def interval_ratio(target: float, decay: float) -> float:
    """The ratio of stability to interval at ``target`` retention (FSRS-6)."""

    exponent = -1 / decay
    factor = math.pow(0.9, exponent) - 1
    try:
        return (math.pow(target, exponent) - 1) / factor
    except OverflowError:
        return math.inf


def synthetic_source_fingerprint(collection: SyntheticRevisionCollection) -> str:
    payload = json.dumps(collection.to_dict(), sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode("utf-8")).hexdigest()


def build_synthetic_snapshot(
    collection: SyntheticRevisionCollection,
    scenario: ExamScenario,
    *,
    seed: int,
) -> MemorySnapshot:
    """Build the starting snapshot: studied cards sampled, unseen cards ``NEW``."""

    preset = collection.preset
    start = scenario.plan_start_at
    created_at = start - timedelta(days=_CREATED_BEFORE_START_DAYS)
    prior_ratio = interval_ratio(preset.desired_retention, preset.parameters[20])
    rng = Random(seed)
    cards: list[CardMemoryState] = []

    for tier_index, tier in enumerate(collection.tiers, 1):
        for _ in range(tier.studied):
            stability = tier.stability_days * rng.uniform(0.55, 1.45)
            difficulty = max(1.0, min(10.0, tier.difficulty + rng.uniform(-1, 1)))
            interval = max(1, round(min(preset.maximum_interval_days, stability * prior_ratio)))
            last_review = start - timedelta(days=rng.randrange(interval))
            cards.append(
                CardMemoryState(
                    card_id=str(UUID(int=len(cards) + 1000)),
                    preset_id=preset.preset_id,
                    state=CardState.REVIEW,
                    created_at=min(created_at, last_review - timedelta(days=1)),
                    deck_id=collection.deck_ids[len(cards) % 2],
                    stability=stability,
                    difficulty=difficulty,
                    last_review_at=last_review,
                    due_at=last_review + timedelta(days=interval),
                    reps=_STUDIED_REPS,
                    user_priority=tier_index,
                )
            )

    for tier_index, tier in enumerate(collection.tiers, 1):
        for _ in range(tier.unseen):
            cards.append(
                CardMemoryState(
                    card_id=str(UUID(int=len(cards) + 1000)),
                    preset_id=preset.preset_id,
                    state=CardState.NEW,
                    created_at=created_at,
                    deck_id=collection.deck_ids[len(cards) % 2],
                    step=0,
                    stability=None,
                    difficulty=None,
                    due_at=None,
                    last_review_at=None,
                    reps=0,
                    user_priority=tier_index,
                )
            )

    return MemorySnapshot(
        snapshot_id=SYNTHETIC_SNAPSHOT_ID,
        subject_id=collection.subject_id,
        created_at=start,
        cards=tuple(cards),
        presets={preset.preset_id: preset},
        source_fingerprint=synthetic_source_fingerprint(collection),
    )
