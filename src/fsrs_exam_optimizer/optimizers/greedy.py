"""Reproducible expected-value greedy baseline with episode-aware budgets.

The policy integrates the grade model over Again/Hard/Good/Easy for every
planned review episode:

- the candidate's value and ranking use expected terminal recall and expected
  attempts, including modeled failure and relearning follow-ups;
- the published day plan is the deterministic ``Good`` expansion, so every
  planned action is an integer attempt and daily/total caps reserve exactly the
  planned Good-path attempts (ADR-0006);
- expected attempts are reported separately because failures can require more
  attempts than the plan reserves;
- candidates are ranked by expected weighted gain per expected attempt;
  zero-weight cards are outside the objective and are never scheduled.

The expectation is exact for the retained grade branches; negligible branches
and pathological depth/node budgets are collapsed and disclosed. No sampling or
seed is used.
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
    ScheduleResult,
    ScheduleStatus,
)
from ..domain import (
    EXAM_TIME_DISCLOSURE,
    FUZZ_DISCLOSURE,
    EpisodeExpectation,
    card_weight,
    daily_cap,
    effective_study_days,
    eligible_cards,
    expected_episode,
    review_instant,
    terminal_recall,
)
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import MemoryModel
from ..ports.optimizer import OptimizationContext
from ..version import __version__

ENGINE_ID = "greedy_v2"

_PROXY_WARNING = (
    "expected_gain_valuation: ranking and predicted exam recall integrate the "
    "grade model over Again/Hard/Good/Easy; they are modeled expectations, not "
    "truth and not a guarantee."
)
_BUDGET_WARNING = (
    "budget_accounting: daily and total caps count every planned Good-path "
    "attempt, including learning and relearning steps. Expected attempts may "
    "exceed the reserved plan because failures can add follow-ups."
)
_EXPECTED_COST_WARNING = (
    "expected_cost_ranking: candidates are ranked by expected gain per expected "
    "attempt; capacity reservation still uses the integer Good-path plan."
)
_EXPECTATION_WARNING = (
    "expectation_approximation: negligible grade branches were collapsed; the "
    "reported expected values are exact for the retained probability mass."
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
class _Option:
    plan: _Episode
    expectation: EpisodeExpectation

    @property
    def gain(self) -> float:
        return self.expectation.expected_gain

    @property
    def expected_attempts(self) -> float:
        return self.expectation.expected_attempts

    @property
    def ratio(self) -> float:
        if self.expected_attempts <= 0.0:
            return 0.0
        return self.gain / self.expected_attempts


@dataclass(frozen=True, slots=True)
class _Candidate:
    card: CardMemoryState
    options: tuple[_Option, ...]
    best: _Option

    @property
    def ratio(self) -> float:
        return self.best.ratio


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


def _with_gain(episode: _Episode, base_recall: float, weight: float) -> _Episode:
    """Scale the deterministic episode gain into objective units.

    Retained for diagnostics and fixed-Good equivalence checks; ranking uses the
    expected-value gain instead.
    """
    return _Episode(
        attempts=episode.attempts,
        final_recall=episode.final_recall,
        gain=(episode.final_recall - base_recall) * weight,
    )


class GreedyOptimizer:
    """Expected-value gain-per-expected-attempt baseline."""

    engine_id = ENGINE_ID
    engine_version = __version__

    def __init__(
        self,
        memory_model: MemoryModel,
        calendar: CalendarPort,
        *,
        grade_model: GradeModel,
    ) -> None:
        self._memory = memory_model
        self._calendar = calendar
        self._grades = grade_model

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
        missing_prior_rating = 0
        for card in cards:
            base[card.card_id] = terminal_recall(
                card, scenario.exam_at, presets[card.preset_id], self._memory
            )
            weights[card.card_id] = card_weight(card, scenario)
            if (
                card.state in (CardState.LEARNING, CardState.RELEARNING)
                and card.last_rating is None
            ):
                missing_prior_rating += 1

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
            options: list[_Option] = []
            for day in days:
                at = review_instant(scenario, self._calendar, day)
                expectation = expected_episode(
                    card,
                    at,
                    scenario=scenario,
                    preset=preset,
                    memory_model=self._memory,
                    grade_model=self._grades,
                    calendar=self._calendar,
                    allowed_days=allowed_days,
                    base_recall=base[card.card_id],
                    weight=weight,
                )
                if expectation is None or expectation.expected_gain <= 0.0:
                    continue
                plan = _Episode(
                    attempts=tuple(
                        _Attempt(at=attempt_at, study_day=study_day)
                        for attempt_at, study_day in expectation.plan_attempts
                    ),
                    final_recall=expectation.plan_final_recall,
                    gain=0.0,
                )
                options.append(
                    _Option(
                        plan=_with_gain(plan, base[card.card_id], weight),
                        expectation=expectation,
                    )
                )
            if not options:
                continue
            options.sort(
                key=lambda item: (
                    -item.gain,
                    item.plan.cost,
                    item.plan.start_day,
                )
            )
            candidates.append(
                _Candidate(card=card, options=tuple(options), best=options[0])
            )
        candidates.sort(
            key=lambda item: (
                -item.ratio,
                -item.best.gain,
                item.card.card_id,
            )
        )

        remaining_daily: dict[date, int | None] = {
            day: daily_cap(scenario, day) for day in days
        }
        total_remaining = scenario.total_attempt_cap
        selected: dict[str, _Option] = {}

        for candidate in candidates:
            for option in candidate.options:
                counts: dict[date, int] = {}
                for attempt in option.plan.attempts:
                    counts[attempt.study_day] = counts.get(attempt.study_day, 0) + 1
                if total_remaining is not None and option.plan.cost > total_remaining:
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
                    total_remaining -= option.plan.cost
                selected[candidate.card.card_id] = option
                break

        scheduled: dict[date, list[tuple[datetime, str, float]]] = {day: [] for day in days}
        for card_id, option in selected.items():
            per_attempt_gain = (
                option.gain / option.expected_attempts
                if option.expected_attempts > 0.0
                else 0.0
            )
            for attempt in option.plan.attempts:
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
            selection = selected.get(card.card_id)
            after = (
                before
                if selection is None
                else selection.expectation.expected_final_recall
            )
            weight = weights[card.card_id]
            weighted_before += before * weight
            unweighted_before += before
            weighted_after += after * weight
            unweighted_after += after
            if card.state is CardState.NEW:
                unlearned += 1
        eligible = len(cards)
        delta = weighted_after - weighted_before

        planned_attempts = sum(
            option.plan.cost for option in selected.values()
        )
        expected_attempts = sum(
            option.expected_attempts for option in selected.values()
        )
        expected_by_day: dict[str, float] = {}
        for option in selected.values():
            for day, value in option.expectation.expected_attempts_by_day:
                key = day.isoformat()
                expected_by_day[key] = expected_by_day.get(key, 0.0) + value
        expected_by_day = dict(sorted(expected_by_day.items()))
        expectation_nodes = sum(
            option.expectation.node_count for option in selected.values()
        )
        pruned_mass = sum(
            option.expectation.pruned_mass for option in selected.values()
        )
        truncated_cards = sum(
            1 for option in selected.values() if option.expectation.truncated
        )

        warnings = [
            _PROXY_WARNING,
            _BUDGET_WARNING,
            _EXPECTED_COST_WARNING,
            _NEW_CARD_WARNING,
            _ADVISORY_WARNING,
            FUZZ_DISCLOSURE,
            EXAM_TIME_DISCLOSURE,
        ]
        if missing_prior_rating:
            warnings.append(
                "prior_rating_missing: "
                f"{missing_prior_rating} learning card(s) carry no last_rating; "
                "the grade model used its unknown/Again-conditioned row."
            )
        if truncated_cards or pruned_mass > 1e-6:
            warnings.append(
                f"{_EXPECTATION_WARNING} Cards affected: {truncated_cards}; "
                f"collapsed probability mass: {pruned_mass:.3g}."
            )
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

        predictions = Predictions(
            estimate_kind="expected_gain_proxy",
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
            grade_model_id=self._grades.model_id,
            grade_model_version=self._grades.model_version,
        )
        diagnostics: dict[str, object] = {
            "allowed_study_days": [day.isoformat() for day in days],
            "candidate_cards": len(candidates),
            "out_of_objective_cards": out_of_objective,
            "eligible_cards": eligible,
            "selected_cards": len(selected),
            "planned_attempts": planned_attempts,
            "expected_attempts": expected_attempts,
            "expected_extra_attempts": max(0.0, expected_attempts - planned_attempts),
            "expected_attempts_by_day": expected_by_day,
            "expectation_nodes": expectation_nodes,
            "expectation_pruned_mass": pruned_mass,
            "expectation_truncated_cards": truncated_cards,
            "cards_missing_last_rating": missing_prior_rating,
            "episodes_with_followups": sum(
                1 for option in selected.values() if option.plan.cost > 1
            ),
            "preset_parameter_hashes": {
                preset_id: presets[preset_id].parameter_hash for preset_id in used_presets
            },
            "estimate_kind": "expected_gain_proxy",
            "valuation_method": "enumerated_grade_tree",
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
                "grading_model": self._grades.model_id,
                "grading_model_version": self._grades.model_version,
                "valuation_method": "enumerated_grade_tree",
                "budget_model": "planned_good_episode_attempts",
            },
        )


def _run_id(
    *,
    snapshot_fingerprint: str,
    scenario: ExamScenario,
    memory_model_version: str,
    grade_model_id: str,
    grade_model_version: str,
) -> str:
    payload = json.dumps(
        {
            "snapshot": snapshot_fingerprint,
            "scenario": scenario.to_dict(),
            "engine": [ENGINE_ID, __version__],
            "memory": ["fsrs_core", memory_model_version],
            "grade_model": [grade_model_id, grade_model_version],
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return "run-" + sha256(payload.encode("utf-8")).hexdigest()[:16]
