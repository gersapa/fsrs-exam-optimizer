"""Reproducible greedy marginal-gain baseline with episode-aware budgets.

The policy simulates a deterministic ``Good`` episode for every planned review:

- a REVIEW card completes in one attempt;
- a LEARNING/RELEARNING card continues through its remaining preset steps, each
  follow-up attempt placed at the engine's own next due instant, until it
  graduates or the horizon/calendar forbids another attempt;
- every simulated attempt counts against the daily and total caps (ADR-0006);
- candidates are ranked by weighted gain per attempt (objective units);
  zero-weight cards are outside the objective and are never scheduled.

The episode is a deterministic proxy, not a calibrated forecast. Unexpected
failures can require further attempts and may displace later planned actions.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256

from ..contracts.errors import UnsupportedCapability
from ..contracts.models import (
    NO_EXTRA_REVIEWS,
    CardMemoryState,
    CardState,
    DailyPlan,
    ExamScenario,
    PlannedAction,
    Predictions,
    PresetConfig,
    Rating,
    ScheduleResult,
    ScheduleStatus,
    Transition,
)
from ..domain import (
    EXAM_TIME_DISCLOSURE,
    FUZZ_DISCLOSURE,
    card_after,
    card_weight,
    daily_cap,
    effective_study_days,
    eligible_cards,
    review_instant,
    terminal_recall,
)
from ..ports.calendar import CalendarPort
from ..ports.memory import MemoryModel
from ..ports.optimizer import OptimizationContext
from ..version import __version__

ENGINE_ID = "greedy_v1"
MAX_EPISODE_ATTEMPTS = 64

_PROXY_WARNING = (
    "deterministic_good_episode: every planned attempt assumes a Good outcome; "
    "future grades are uncertain modeled probabilities, not truth."
)
_BUDGET_WARNING = (
    "budget_accounting: daily and total caps count every planned attempt, "
    "including deterministic Good-path learning and relearning steps. "
    "Unexpected failures may require further attempts and are not reserved."
)
_NEW_CARD_WARNING = (
    "new_cards: cards in NEW state contribute 0.0 to the objective and are not "
    "scheduled; new-card allocation requires a candidate pool and first-learning "
    "model."
)
_ADVISORY_WARNING = (
    "advisory_plan: planned actions are conditional intentions; replan after "
    "actual reviews and discard stale actions."
)


@dataclass(frozen=True, slots=True)
class _Attempt:
    at: datetime
    study_day: date


@dataclass(frozen=True, slots=True)
class _Episode:
    attempts: tuple[_Attempt, ...]
    final_recall: float
    gain: float

    @property
    def cost(self) -> int:
        return len(self.attempts)

    @property
    def start_day(self) -> date:
        return self.attempts[0].study_day


@dataclass(frozen=True, slots=True)
class _Candidate:
    card: CardMemoryState
    options: tuple[_Episode, ...]
    best_gain: float
    best_cost: int


def _require_supported(scenario: ExamScenario) -> None:
    if scenario.baseline != NO_EXTRA_REVIEWS:
        raise UnsupportedCapability(
            "the greedy engine compares only against the no_extra_reviews baseline"
        )
    if scenario.new_card_policy.mode != "none":
        raise UnsupportedCapability(
            "new-card allocation requires a candidate pool and a first-learning "
            "model; the greedy engine does not implement it"
        )
    if scenario.daily_time_cap_seconds is not None or scenario.total_time_cap_seconds is not None:
        raise UnsupportedCapability(
            "time caps require a review-duration model; the greedy engine does not "
            "implement one"
        )


def _card_after(
    card: CardMemoryState,
    at: datetime,
    transition: Transition,
) -> CardMemoryState:
    return card_after(card, at, transition)


def _episode(
    card: CardMemoryState,
    start_at: datetime,
    *,
    scenario: ExamScenario,
    preset: PresetConfig,
    memory_model: MemoryModel,
    calendar: CalendarPort,
    allowed_days: set[date],
) -> _Episode | None:
    """Simulate the deterministic Good path from ``start_at``.

    Returns ``None`` when the start instant is not a legal review instant.
    Attempts stop at the exam, a disallowed study day, or when the card
    graduates to REVIEW.
    """
    if start_at >= scenario.exam_at or calendar.study_day(start_at) not in allowed_days:
        return None
    if card.last_review_at is not None and start_at <= card.last_review_at:
        return None

    attempts: list[_Attempt] = []
    current = card
    at = start_at
    while len(attempts) < MAX_EPISODE_ATTEMPTS:
        if at >= scenario.exam_at:
            break
        day = calendar.study_day(at)
        if day not in allowed_days:
            break
        if current.last_review_at is not None and at <= current.last_review_at:
            break
        transition = memory_model.review(current, Rating.GOOD, at, preset)
        attempts.append(_Attempt(at=at, study_day=day))
        current = _card_after(current, at, transition)
        if transition.state_after is CardState.REVIEW:
            break
        next_at = transition.due_at
        if next_at >= scenario.exam_at or next_at <= at:
            break
        at = next_at

    if not attempts:
        return None
    final_recall = terminal_recall(current, scenario.exam_at, preset, memory_model)
    return _Episode(
        attempts=tuple(attempts),
        final_recall=final_recall,
        gain=0.0,
    )


def _with_gain(episode: _Episode, base_recall: float, weight: float) -> _Episode:
    """Scale the episode gain into objective units.

    A card's objective contribution is ``weight * R``, so its marginal gain is
    ``weight * (R_after - R_before)``. Zero-weight cards are excluded before
    this point; they remain in the snapshot but outside the objective.
    """
    return _Episode(
        attempts=episode.attempts,
        final_recall=episode.final_recall,
        gain=(episode.final_recall - base_recall) * weight,
    )


class GreedyOptimizer:
    """Deterministic gain-per-attempt baseline behind ``ScheduleOptimizer``."""

    engine_id = ENGINE_ID
    engine_version = __version__

    def __init__(self, memory_model: MemoryModel, calendar: CalendarPort) -> None:
        self._memory = memory_model
        self._calendar = calendar

    def optimize(self, context: OptimizationContext) -> ScheduleResult:
        scenario = context.scenario
        snapshot = context.snapshot
        _require_supported(scenario)

        days = effective_study_days(scenario, self._calendar)
        allowed_days = set(days)
        cards = eligible_cards(snapshot, scenario)
        presets = snapshot.presets

        base: dict[str, float] = {}
        weights: dict[str, float] = {}
        for card in cards:
            base[card.card_id] = terminal_recall(
                card, scenario.exam_at, presets[card.preset_id], self._memory
            )
            weights[card.card_id] = card_weight(card, scenario)

        candidates: list[_Candidate] = []
        out_of_objective = 0
        for card in cards:
            weight = weights[card.card_id]
            if weight <= 0.0:
                # Selectable but outside the objective: never spend an attempt.
                out_of_objective += 1
                continue
            if card.state is CardState.NEW:
                continue
            preset = presets[card.preset_id]
            options: list[_Episode] = []
            for day in days:
                at = review_instant(scenario, self._calendar, day)
                episode = _episode(
                    card,
                    at,
                    scenario=scenario,
                    preset=preset,
                    memory_model=self._memory,
                    calendar=self._calendar,
                    allowed_days=allowed_days,
                )
                if episode is None:
                    continue
                scored = _with_gain(episode, base[card.card_id], weight)
                if scored.gain > 0.0:
                    options.append(scored)
            if not options:
                continue
            options.sort(key=lambda item: (-item.gain, item.cost, item.start_day))
            candidates.append(
                _Candidate(
                    card=card,
                    options=tuple(options),
                    best_gain=options[0].gain,
                    best_cost=options[0].cost,
                )
            )
        candidates.sort(
            key=lambda item: (
                -(item.best_gain / item.best_cost),
                -item.best_gain,
                item.card.card_id,
            )
        )

        remaining_daily: dict[date, int | None] = {
            day: daily_cap(scenario, day) for day in days
        }
        total_remaining = scenario.total_attempt_cap
        selected: dict[str, _Episode] = {}

        for candidate in candidates:
            for episode in candidate.options:
                counts: dict[date, int] = {}
                for attempt in episode.attempts:
                    counts[attempt.study_day] = counts.get(attempt.study_day, 0) + 1
                if total_remaining is not None and episode.cost > total_remaining:
                    continue
                fits = True
                for day, count in counts.items():
                    cap = remaining_daily[day]
                    if cap is not None and count > cap:
                        fits = False
                        break
                if not fits:
                    continue
                for day, count in counts.items():
                    cap = remaining_daily[day]
                    if cap is not None:
                        remaining_daily[day] = cap - count
                if total_remaining is not None:
                    total_remaining -= episode.cost
                selected[candidate.card.card_id] = episode
                break

        scheduled: dict[date, list[tuple[datetime, str, float]]] = {day: [] for day in days}
        for card_id, episode in selected.items():
            per_attempt_gain = episode.gain / episode.cost
            for attempt in episode.attempts:
                scheduled[attempt.study_day].append(
                    (attempt.at, card_id, per_attempt_gain)
                )

        daily_plan: list[DailyPlan] = []
        for day in days:
            entries = scheduled[day]
            if not entries:
                continue
            entries.sort(key=lambda entry: (entry[0], entry[1]))
            actions = tuple(
                PlannedAction(
                    card_id=card_id,
                    priority=index + 1,
                    estimated_marginal_gain=gain,
                )
                for index, (_, card_id, gain) in enumerate(entries)
            )
            cap = daily_cap(scenario, day)
            daily_plan.append(
                DailyPlan(
                    study_date=day,
                    planned_actions=actions,
                    expected_attempts=len(actions),
                    attempt_cap=cap,
                    remaining_budget=None if cap is None else cap - len(actions),
                )
            )

        weighted_before = 0.0
        unweighted_before = 0.0
        weighted_after = 0.0
        unweighted_after = 0.0
        unlearned = 0
        for card in cards:
            before = base[card.card_id]
            episode = selected.get(card.card_id)
            after = before if episode is None else episode.final_recall
            weight = weights[card.card_id]
            weighted_before += before * weight
            unweighted_before += before
            weighted_after += after * weight
            unweighted_after += after
            if card.state is CardState.NEW:
                unlearned += 1
        eligible = len(cards)
        delta = weighted_after - weighted_before

        warnings = [
            _PROXY_WARNING,
            _BUDGET_WARNING,
            _NEW_CARD_WARNING,
            _ADVISORY_WARNING,
            FUZZ_DISCLOSURE,
            EXAM_TIME_DISCLOSURE,
        ]
        if (
            scenario.optimizer.work_unit_budget is not None
            or scenario.optimizer.deadline_seconds is not None
        ):
            warnings.append(
                "budget_not_applicable: the deterministic greedy engine has no "
                "stochastic search; work_unit_budget and deadline_seconds are ignored."
            )
        if not days:
            warnings.append(
                "no_allowed_study_days: the scenario leaves no usable study day before "
                "the exam; the plan is empty."
            )

        planned_attempts = sum(episode.cost for episode in selected.values())
        predictions = Predictions(
            estimate_kind="deterministic_good_proxy",
            baseline="no_extra_reviews",
            denominator="all_eligible_cards",
            no_extra_review_weighted_recall=weighted_before,
            no_extra_review_unweighted_recall=unweighted_before,
            optimized_weighted_recall=weighted_after,
            optimized_unweighted_recall=unweighted_after,
            delta_weighted_recall=delta,
            delta_fraction_of_baseline=(
                delta / weighted_before if weighted_before > 0.0 else None
            ),
            mean_terminal_recall=(unweighted_after / eligible if eligible else 0.0),
            eligible_cards=eligible,
            unlearned_cards=unlearned,
            cards_not_selected=eligible - len(selected),
        )

        used_presets = sorted({card.preset_id for card in cards})
        snapshot_fingerprint = snapshot.fingerprint()
        run_id = _run_id(
            snapshot_fingerprint=snapshot_fingerprint,
            scenario=scenario,
            memory_model_version=self._memory.engine_version,
        )
        diagnostics: dict[str, object] = {
            "allowed_study_days": [day.isoformat() for day in days],
            "candidate_cards": len(candidates),
            "out_of_objective_cards": out_of_objective,
            "eligible_cards": eligible,
            "selected_cards": len(selected),
            "planned_attempts": planned_attempts,
            "episodes_with_followups": sum(
                1 for episode in selected.values() if episode.cost > 1
            ),
            "preset_parameter_hashes": {
                preset_id: presets[preset_id].parameter_hash for preset_id in used_presets
            },
            "estimate_kind": "deterministic_good_proxy",
            "simulation_count": 0,
        }

        return ScheduleResult(
            run_id=run_id,
            scenario_id=scenario.scenario_id,
            snapshot_fingerprint=snapshot_fingerprint,
            status=ScheduleStatus.FEASIBLE,
            engine_id=self.engine_id,
            engine_version=self.engine_version,
            memory_model_id=self._memory.engine_id,
            memory_model_version=self._memory.engine_version,
            seed=scenario.optimizer.seed,
            exam_at=scenario.exam_at,
            daily_plan=tuple(daily_plan),
            predictions=predictions,
            warnings=tuple(warnings),
            diagnostics=diagnostics,
            quality={
                "simulation_count": 0,
                "deterministic_estimate": True,
                "termination_reason": "completed",
                "grading_model": "deterministic_good_proxy",
                "budget_model": "good_episode_attempts",
            },
        )


def _run_id(
    *,
    snapshot_fingerprint: str,
    scenario: ExamScenario,
    memory_model_version: str,
) -> str:
    payload = json.dumps(
        {
            "snapshot": snapshot_fingerprint,
            "scenario": scenario.to_dict(),
            "engine": [ENGINE_ID, __version__],
            "memory": ["fsrs_core", memory_model_version],
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return "run-" + sha256(payload.encode("utf-8")).hexdigest()[:16]
