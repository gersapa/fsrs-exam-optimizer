"""Exploratory per-attempt review-duration model (ANKI-03).

This module summarizes observed ``ReviewObservation.duration_ms`` values into
state/rating cells with a global fallback. It is **descriptive only**:

- It does not enable the review-time caps that ADR-0015 keeps unsupported.
- It does not change scheduling, selection, attempt accounting, or any
  ``UnsupportedCapability`` refusal; duration is recorded, never admitted.
- ``duration_ms`` is a self-timed review value. It is not a calibrated
  study-time budget, and it omits reading/encoding, interruptions, and time
  spent outside a rated attempt.

Cells with fewer than ``minimum_samples`` positive durations fall back to the
global summary, so a sparse or missing cell never produces a fabricated
per-cell estimate.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from hashlib import sha256
from types import MappingProxyType
from typing import Literal

from ..contracts.behavior import (
    DURATION_SCHEMA_VERSION,
    DurationCell,
    DurationModelLabel,
    DurationModelReport,
    DurationSummary,
    ReviewObservation,
)
from ..contracts.errors import (
    InsufficientBehaviorData,
    InvalidScenario,
    UnsupportedCapability,
)
from ..contracts.models import CardState, Rating

DURATION_MODEL_ID = "duration_state_rating_v1"
DURATION_MODEL_VERSION = "0.1.0"

# Fixed, deterministic cell order for serialization and reports.
RATINGS = (Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY)
CELL_KEYS = tuple(
    (state, rating) for state in CardState for rating in RATINGS
)

_P90 = 0.9


def _nearest_rank(sorted_values: Sequence[int], quantile: float) -> int:
    rank = max(0, math.ceil(quantile * len(sorted_values)) - 1)
    return sorted_values[rank]


def _median(sorted_values: Sequence[int]) -> float:
    count = len(sorted_values)
    middle = count // 2
    if count % 2:
        return float(sorted_values[middle])
    return (sorted_values[middle - 1] + sorted_values[middle]) / 2.0


def _summarize(values: Sequence[int]) -> DurationSummary:
    """Summarize positive durations in milliseconds."""
    if not values:
        raise InsufficientBehaviorData("a duration summary needs samples")
    ordered = sorted(values)
    count = len(ordered)
    mean_ms = sum(ordered) / count
    positive = [value for value in ordered if value > 0]
    mu_log: float | None = None
    sigma_log: float | None = None
    if len(positive) >= 2:
        logs = [math.log(value) for value in positive]
        mu_log = sum(logs) / len(logs)
        variance = sum((value - mu_log) ** 2 for value in logs) / len(logs)
        sigma_log = math.sqrt(variance)
    return DurationSummary(
        count=count,
        mean_ms=mean_ms,
        median_ms=_median(ordered),
        p90_ms=float(_nearest_rank(ordered, _P90)),
        mu_log=mu_log,
        sigma_log=sigma_log,
    )


class DurationModel:
    """A state/rating duration lookup with a global fallback.

    The model is a descriptive artifact. ``time_budget_supported`` is always
    false: ADR-0015 keeps time admission deferred and no caller may treat these
    summaries as an admission rule.
    """

    model_id = DURATION_MODEL_ID
    model_version = DURATION_MODEL_VERSION
    time_budget_supported = False

    def __init__(
        self,
        *,
        cells: Mapping[tuple[CardState, Rating], DurationSummary],
        global_summary: DurationSummary,
        sample_counts: Mapping[tuple[CardState, Rating], int],
        label: DurationModelLabel,
        source: Literal["synthetic", "external"],
        minimum_samples: int,
        observation_count: int,
        duration_count: int,
        missing_duration_count: int,
        nonpositive_duration_count: int,
    ) -> None:
        self._cells = MappingProxyType(dict(cells))
        self._global = global_summary
        self._sample_counts = MappingProxyType(dict(sample_counts))
        self.label = label
        self.source = source
        self.minimum_samples = minimum_samples
        self.observation_count = observation_count
        self.duration_count = duration_count
        self.missing_duration_count = missing_duration_count
        self.nonpositive_duration_count = nonpositive_duration_count

    def summary_for(self, state: CardState, rating: Rating) -> DurationSummary:
        """Return the cell summary, or the global fallback when sparse/missing."""
        return self._cells.get((state, rating), self._global)

    def is_fallback(self, state: CardState, rating: Rating) -> bool:
        """True when this cell uses the global fallback."""
        return (state, rating) not in self._cells

    def sample_count(self, state: CardState, rating: Rating) -> int:
        """Positive durations observed in this cell (0 when absent)."""
        return self._sample_counts.get((state, rating), 0)

    @property
    def global_summary(self) -> DurationSummary:
        return self._global

    @property
    def cells(self) -> Mapping[tuple[CardState, Rating], DurationSummary]:
        return self._cells

    @property
    def artifact_hash(self) -> str:
        payload = json.dumps(
            self.to_dict(),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return sha256(payload.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, object]:
        return {
            "model_id": self.model_id,
            "model_version": self.model_version,
            "label": self.label.value,
            "source": self.source,
            "minimum_samples": self.minimum_samples,
            "observation_count": self.observation_count,
            "duration_count": self.duration_count,
            "missing_duration_count": self.missing_duration_count,
            "nonpositive_duration_count": self.nonpositive_duration_count,
            "global_summary": self._global.to_dict(),
            "cells": [
                {
                    "state_before": state.name,
                    "rating": rating.name,
                    "summary": summary.to_dict(),
                }
                for (state, rating), summary in sorted(
                    self._cells.items(), key=lambda item: CELL_KEYS.index(item[0])
                )
            ],
        }


def fit_duration_model(
    observations: Sequence[ReviewObservation],
    *,
    minimum_samples: int = 30,
    label: DurationModelLabel = DurationModelLabel.EXPLORATORY,
    source: Literal["synthetic", "external", "real"] = "synthetic",
) -> tuple[DurationModel, DurationModelReport]:
    """Fit an exploratory state/rating duration model and report.

    Missing (``None``) durations are counted and ignored. Non-positive
    durations are counted in ``nonpositive_duration_count`` and ignored: a
    zero-millisecond review is treated as an unrecorded value, not a cost.

    A ``(state_before, rating)`` cell is emitted only when it has at least
    ``minimum_samples`` positive durations; otherwise lookups and the report
    use the global summary. At least ``minimum_samples`` positive durations
    must exist overall.

    This is a descriptive duration model. It is **not** a calibrated
    time-budget or admission rule; ADR-0015 keeps review-time caps unsupported.
    """
    if source == "real":
        raise UnsupportedCapability(
            "real-history duration fitting is not enabled; ANKI-03 fits the "
            "external corpus only, and ADR-0015 keeps time admission deferred"
        )
    if source not in ("synthetic", "external"):
        raise InvalidScenario("source must be synthetic, external, or real")
    if not isinstance(label, DurationModelLabel):
        raise InvalidScenario("label must be a DurationModelLabel")
    if minimum_samples < 1:
        raise InvalidScenario("minimum_samples must be at least 1")

    grouped: dict[tuple[CardState, Rating], list[int]] = {}
    global_values: list[int] = []
    missing = 0
    nonpositive = 0
    for observation in observations:
        duration = observation.duration_ms
        if duration is None:
            missing += 1
            continue
        if duration <= 0:
            nonpositive += 1
            continue
        grouped.setdefault(
            (observation.state_before, observation.rating), []
        ).append(duration)
        global_values.append(duration)

    observation_count = len(observations)
    duration_count = len(global_values)
    if duration_count < minimum_samples:
        raise InsufficientBehaviorData(
            f"at least {minimum_samples} positive durations are required"
        )

    global_summary = _summarize(global_values)
    sample_counts = {
        key: len(values) for key, values in grouped.items()
    }
    cells = {
        key: _summarize(values)
        for key, values in grouped.items()
        if len(values) >= minimum_samples
    }

    model = DurationModel(
        cells=cells,
        global_summary=global_summary,
        sample_counts=sample_counts,
        label=label,
        source=source,
        minimum_samples=minimum_samples,
        observation_count=observation_count,
        duration_count=duration_count,
        missing_duration_count=missing,
        nonpositive_duration_count=nonpositive,
    )

    cell_rows: list[DurationCell] = []
    fallback_count = 0
    for key in CELL_KEYS:
        state, rating = key
        qualified = key in cells
        if not qualified:
            fallback_count += 1
        cell_rows.append(
            DurationCell(
                state_before=state,
                rating=rating,
                sample_count=sample_counts.get(key, 0),
                qualified=qualified,
                uses_global_fallback=not qualified,
                summary=cells.get(key, global_summary),
            )
        )

    warnings = [
        "exploratory_duration_model: observed per-attempt durations are "
        "descriptive, not a calibrated study-time budget.",
        "time_budget_unsupported: ADR-0015 keeps review-time caps unsupported; "
        "this model does not enable time admission or change scheduling or "
        "selection.",
        "duration_is_self_timed: duration_ms is a self-timed review value and "
        "may exclude reading, encoding, interruptions, and abandoned attempts.",
        "duration_quality: ignored "
        f"{missing} missing and {nonpositive} non-positive duration value(s); "
        f"{duration_count} positive duration(s) used.",
        "label_declared: source and label are caller-declared; the library does "
        "not verify data provenance.",
    ]
    if fallback_count:
        warnings.append(
            f"sparse_cells: {fallback_count} of {len(CELL_KEYS)} state/rating "
            f"cells use the global fallback (minimum_samples={minimum_samples})."
        )

    report = DurationModelReport(
        label=label,
        source=source,
        personalized=False,
        model_id=model.model_id,
        model_version=model.model_version,
        artifact_hash=model.artifact_hash,
        observation_count=observation_count,
        duration_count=duration_count,
        missing_duration_count=missing,
        nonpositive_duration_count=nonpositive,
        minimum_samples=minimum_samples,
        global_summary=global_summary,
        cells=tuple(cell_rows),
        warnings=tuple(warnings),
        schema_version=DURATION_SCHEMA_VERSION,
    )
    return model, report


__all__ = [
    "CELL_KEYS",
    "DURATION_MODEL_ID",
    "DURATION_MODEL_VERSION",
    "DurationModel",
    "RATINGS",
    "fit_duration_model",
]
