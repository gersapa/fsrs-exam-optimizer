"""Online greedy gain-per-attempt selector for residual capacity.

``gain`` modes score a single deterministic Good outcome at the current
decision instant; ``expected_gain`` integrates the supplied grade model over
the four ratings. Neither claims a full-horizon value. The simulator still
counts every attempt and downstream learning/relearning obligation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from ..contracts.errors import UnsupportedCapability
from ..contracts.models import (
    ExamScenario,
    MemorySnapshot,
    Rating,
)
from ..domain import (
    card_after,
    card_weight,
    one_step_expected_gain,
    terminal_recall,
)
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from ..ports.policy import PolicyContext

RankMode = Literal[
    "gain", "expected_gain", "lowest_recall", "lowest_stability"
]
RANK_MODES: tuple[RankMode, ...] = (
    "gain",
    "expected_gain",
    "lowest_recall",
    "lowest_stability",
)


@dataclass(frozen=True, slots=True)
class GreedyGainConfig:
    """Scoring bounds and candidate ordering.

    ``require_positive_gain`` keeps a cap as a maximum, not a quota.
    ``rank_mode`` lets Monte Carlo policy search compare finite D variants.
    """

    require_positive_gain: bool = True
    rank_mode: RankMode = "gain"

    def __post_init__(self) -> None:
        if self.rank_mode not in RANK_MODES:
            raise ValueError(f"unknown rank mode: {self.rank_mode!r}")


class GreedyGainPolicy:
    """Select positive-gain cards by Good or expected-outcome gain."""

    policy_id = "greedy_gain_v1"

    def __init__(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        memory_model: MemoryModel,
        config: GreedyGainConfig | None = None,
        *,
        grade_model: GradeModel | None = None,
    ) -> None:
        self._snapshot = snapshot
        self._scenario = scenario
        self._memory = memory_model
        self._config = config if config is not None else GreedyGainConfig()
        if self._config.rank_mode == "expected_gain" and grade_model is None:
            raise UnsupportedCapability(
                "the expected_gain rank mode requires a grade model"
            )
        self._grades = grade_model
        self._study_day: date | None = None
        self._shortlist: tuple[tuple[float, str], ...] = ()
        self._position = 0

    def choose(self, context: PolicyContext) -> str | None:
        if context.study_day != self._study_day:
            self._study_day = context.study_day
            self._shortlist = self._build_shortlist(context)
            self._position = 0
        while self._position < len(self._shortlist):
            _, card_id = self._shortlist[self._position]
            self._position += 1
            if card_id in context.eligible_card_ids:
                return card_id
        return None

    def _build_shortlist(self, context: PolicyContext) -> tuple[tuple[float, str], ...]:
        scored: list[tuple[float, float, float, str]] = []
        for candidate in context.view.all_candidates:
            if candidate.card_id not in context.eligible_card_ids:
                continue
            card = candidate.card
            if card is None:
                continue
            weight = card_weight(card, self._scenario)
            if weight <= 0.0:
                # Selectable but outside the objective: never spend an attempt.
                continue
            preset = self._snapshot.presets[card.preset_id]
            before = terminal_recall(
                card, self._scenario.exam_at, preset, self._memory
            )
            if self._config.rank_mode == "expected_gain":
                assert self._grades is not None
                gain = one_step_expected_gain(
                    card,
                    context.now,
                    scenario=self._scenario,
                    preset=preset,
                    memory_model=self._memory,
                    grade_model=self._grades,
                    weight=weight,
                    base_recall=before,
                )
            else:
                transition = self._memory.review(
                    card, Rating.GOOD, context.now, preset
                )
                after = terminal_recall(
                    card_after(card, context.now, transition),
                    self._scenario.exam_at,
                    preset,
                    self._memory,
                )
                gain = (after - before) * weight
            if gain > 0.0 or not self._config.require_positive_gain:
                stability = card.stability if card.stability is not None else 0.0
                scored.append((gain, before, stability, card.card_id))
        if self._config.rank_mode == "lowest_recall":
            scored.sort(key=lambda item: (item[1], -item[0], item[3]))
        elif self._config.rank_mode == "lowest_stability":
            scored.sort(key=lambda item: (item[2], -item[0], item[3]))
        else:
            scored.sort(key=lambda item: (-item[0], item[3]))
        return tuple((gain, card_id) for gain, _before, _stability, card_id in scored)
