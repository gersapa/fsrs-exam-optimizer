"""Pure event simulator: sampled grades over the authoritative memory model.

The simulator owns no storage and mutates only cloned DTO state. It drives one
policy forward through allowed study days, executes sampled ratings, carries
learning/relearning obligations (deferring them across blackouts or exhausted
caps), and reports terminal recall plus realized attempt usage.
"""

from __future__ import annotations

import heapq
import json
import random
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
from typing import Literal, cast

from ..contracts.errors import InvalidScenario, UnsupportedCapability
from ..contracts.models import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    Rating,
    ScheduleStatus,
    SimulationResult,
)
from ..domain import (
    EXAM_TIME_DISCLOSURE,
    FUZZ_DISCLOSURE,
    card_after,
    card_weight,
    daily_cap,
    effective_study_days,
    eligible_cards,
    terminal_recall,
)
from ..ports.calendar import CalendarPort
from ..ports.grades import GradeModel
from ..ports.memory import FuzzCapableMemoryModel, MemoryModel, supports_fuzz_draw
from ..ports.policy import Policy, PolicyContext
from ..version import __version__
from .index import CandidateIndex

ENGINE_ID = "event_simulator_v1"
RATING_ORDER = (Rating.AGAIN, Rating.HARD, Rating.GOOD, Rating.EASY)


def _sample(probabilities: Mapping[Rating, float], rng: random.Random) -> Rating:
    try:
        values = [float(probabilities[rating]) for rating in RATING_ORDER]
    except KeyError as exc:
        raise InvalidScenario("grade model omitted a rating probability") from exc
    if any(value < 0 for value in values):
        raise InvalidScenario("grade model returned a negative probability")
    total = sum(values)
    if total <= 0.0:
        raise InvalidScenario("grade model returned zero total probability")
    cutoff = rng.random() * total
    cumulative = 0.0
    for rating, value in zip(RATING_ORDER, values, strict=True):
        cumulative += value
        if cutoff < cumulative:
            return rating
    return RATING_ORDER[-1]


def _require_supported(scenario: ExamScenario) -> None:
    if scenario.new_card_policy.mode != "none":
        raise UnsupportedCapability(
            "the simulator does not implement new-card introduction; no candidate "
            "pool or first-learning model is available"
        )
    if scenario.daily_time_cap_seconds is not None or scenario.total_time_cap_seconds is not None:
        raise UnsupportedCapability(
            "time caps require a review-duration model; the simulator does not "
            "implement one"
        )


@dataclass(frozen=True, slots=True)
class _Obligation:
    due: datetime
    card_id: str

    def __lt__(self, other: _Obligation) -> bool:  # heap tie-break without UUIDs
        return (self.due, self.card_id) < (other.due, other.card_id)


class _BudgetStop(Exception):
    """Internal control flow: stop the rollout at a declared budget."""

    def __init__(self, reason: Literal["work_unit_budget", "deadline"]) -> None:
        super().__init__(reason)
        self.reason = reason


class EventSimulator:
    """One-policy, one-path stochastic simulation."""

    engine_id = ENGINE_ID
    engine_version = __version__

    def __init__(
        self,
        memory_model: MemoryModel,
        grade_model: GradeModel,
        calendar: CalendarPort,
    ) -> None:
        self._memory = memory_model
        self._grades = grade_model
        self._calendar = calendar

    def simulate(
        self,
        snapshot: MemorySnapshot,
        scenario: ExamScenario,
        policy: Policy,
        *,
        seed: int,
        work_unit_budget: int | None = None,
        deadline_at: float | None = None,
        fuzz_seed: int | None = None,
    ) -> SimulationResult:
        _require_supported(scenario)
        if fuzz_seed is not None and not supports_fuzz_draw(self._memory):
            raise UnsupportedCapability(
                "the injected memory model does not accept a seedable fuzz draw; "
                "the fuzz sensitivity preview requires fsrs-full >= 0.4.1"
            )
        if fuzz_seed is not None and fuzz_seed < 0:
            raise InvalidScenario("fuzz_seed must be non-negative")
        fuzz_rng = random.Random(fuzz_seed) if fuzz_seed is not None else None
        days = effective_study_days(scenario, self._calendar)
        cards = eligible_cards(snapshot, scenario)
        presets = snapshot.presets
        states: dict[str, CardMemoryState] = {card.card_id: card for card in cards}
        # Zero weight means outside the objective even if the card is selectable:
        # no policy may spend an attempt on such a card (02_CONTRACTS §Temporal).
        objective_ids = {
            card.card_id
            for card in cards
            if card_weight(card, scenario) > 0.0
        }
        out_of_objective = len(cards) - len(objective_ids)
        index = CandidateIndex(states, self._calendar)
        previous: dict[str, Rating] = {
            card.card_id: card.last_rating
            for card in cards
            if card.last_rating is not None
        }
        grade_counts: dict[str, int] = {rating.name: 0 for rating in RATING_ORDER}
        attempts_by_day: dict[date, int] = {}
        actions_by_day: dict[date, list[str]] = {}
        obligations: list[_Obligation] = []
        rng = random.Random(seed)
        total_remaining = scenario.total_attempt_cap
        work_units = 0
        termination_reason: Literal["completed", "work_unit_budget", "deadline"] = (
            "completed"
        )
        truncated = False
        used_today = 0
        current_day: date | None = None

        def has_capacity(remaining_today: int | None) -> bool:
            if total_remaining is not None and total_remaining <= 0:
                return False
            return remaining_today is None or remaining_today > 0

        def check_budget() -> None:
            if work_unit_budget is not None and work_units >= work_unit_budget:
                raise _BudgetStop("work_unit_budget")
            if deadline_at is not None and time.monotonic() >= deadline_at:
                raise _BudgetStop("deadline")

        try:
            for day in days:
                current_day = day
                day_start = self._calendar.day_start(day)
                if day_start < scenario.plan_start_at:
                    day_start = scenario.plan_start_at
                remaining_today = daily_cap(scenario, day)
                used_today = 0
                index.begin_day(
                    day,
                    day_start,
                    {obligation.card_id for obligation in obligations},
                )

                def attempt(card_id: str, at: datetime, day: date) -> None:
                    nonlocal used_today, total_remaining, remaining_today, work_units
                    check_budget()
                    card = states[card_id]
                    preset = presets[card.preset_id]
                    probabilities = self._grades.probabilities(
                        card,
                        at,
                        preset,
                        self._memory,
                        previous.get(card_id),
                    )
                    rating = _sample(probabilities, rng)
                    if fuzz_rng is None:
                        transition = self._memory.review(card, rating, at, preset)
                    else:
                        draw = fuzz_rng.random()
                        transition = cast(
                            FuzzCapableMemoryModel, self._memory
                        ).review(
                            card,
                            rating,
                            at,
                            preset,
                            fuzz_draw=draw,
                        )
                    states[card_id] = card_after(card, at, transition)
                    previous[card_id] = rating
                    grade_counts[rating.name] += 1
                    used_today += 1
                    work_units += 1
                    index.remove(card_id)
                    actions_by_day.setdefault(day, []).append(card_id)
                    if remaining_today is not None:
                        remaining_today -= 1
                    if total_remaining is not None:
                        total_remaining -= 1
                    if transition.state_after in (
                        CardState.LEARNING,
                        CardState.RELEARNING,
                    ):
                        if (
                            card_id in objective_ids
                            and transition.due_at < scenario.exam_at
                        ):
                            heapq.heappush(
                                obligations,
                                _Obligation(due=transition.due_at, card_id=card_id),
                            )

                # 1. Overdue learning/relearning obligations, submitted at day start.
                while has_capacity(remaining_today) and obligations:
                    obligation = obligations[0]
                    if obligation.due > day_start:
                        break
                    heapq.heappop(obligations)
                    if obligation.due >= scenario.exam_at:
                        continue
                    attempt(obligation.card_id, day_start, day)

                # 2. Policy-selected extra reviews, all at the day-start instant.
                refused: set[str] = set()
                while has_capacity(remaining_today):
                    available = index.available & objective_ids
                    if not available:
                        break
                    context = PolicyContext(
                        now=day_start,
                        study_day=day,
                        eligible_card_ids=available,
                        remaining_today=remaining_today,
                        remaining_total=total_remaining,
                        view=index.view(day_start, day),
                    )
                    chosen = policy.choose(context)
                    if chosen is None:
                        break
                    if chosen not in states:
                        raise InvalidScenario(
                            f"policy selected unknown card {chosen!r}"
                        )
                    if chosen not in available:
                        if chosen in refused:
                            break
                        refused.add(chosen)
                        continue
                    attempt(chosen, day_start, day)

                # 3. Obligations that fall later on this same study day.
                while has_capacity(remaining_today) and obligations:
                    obligation = obligations[0]
                    due_day = self._calendar.study_day(obligation.due)
                    if due_day > day:
                        break
                    heapq.heappop(obligations)
                    at = obligation.due if due_day == day else day_start
                    if at >= scenario.exam_at:
                        continue
                    attempt(obligation.card_id, at, day)

                if used_today:
                    attempts_by_day[day] = used_today
                if total_remaining is not None and total_remaining <= 0:
                    break
        except _BudgetStop as stop:
            termination_reason = stop.reason
            truncated = True
            if used_today and current_day is not None:
                attempts_by_day[current_day] = (
                    attempts_by_day.get(current_day, 0) + used_today
                )

        per_card: dict[str, float] = {}
        weighted = 0.0
        unweighted = 0.0
        unlearned = 0
        incomplete = 0
        for card in cards:
            final = states[card.card_id]
            preset = presets[card.preset_id]
            value = terminal_recall(final, scenario.exam_at, preset, self._memory)
            per_card[card.card_id] = value
            unweighted += value
            weighted += value * card_weight(card, scenario)
            if final.state is CardState.NEW:
                unlearned += 1
            elif final.state in (CardState.LEARNING, CardState.RELEARNING):
                incomplete += 1
        eligible = len(cards)

        warnings = [
            "uncalibrated_grade_model: probabilities come from the generic fsrs "
            "6.6.2 simulation profile, not from this user's history (SLICE-07).",
            "single_path: one sampled outcome path; this is not an expected value "
            "or a confidence interval.",
            "new_cards: NEW cards are never introduced and contribute 0.0.",
            FUZZ_DISCLOSURE,
            EXAM_TIME_DISCLOSURE,
        ]
        if incomplete:
            warnings.append(
                f"incomplete_learning: {incomplete} card(s) remain in "
                "LEARNING/RELEARNING at the exam."
            )
        if out_of_objective:
            warnings.append(
                f"out_of_objective: {out_of_objective} card(s) have zero objective "
                "weight and are never reviewed."
            )
        if not days:
            warnings.append("no_allowed_study_days: no usable study day before the exam.")
        if fuzz_rng is not None:
            warnings.append(
                "fuzz_sensitivity_preview: seeded fuzz draws perturb due dates; "
                "this is a sensitivity check, not the primary comparison."
            )
        if termination_reason == "work_unit_budget":
            warnings.append(
                f"work_unit_budget: rollout stopped after {work_units} simulated "
                f"attempt(s) at the per-rollout cap of {work_unit_budget}; the result "
                "is truncated and is not a full search."
            )
        elif termination_reason == "deadline":
            warnings.append(
                "deadline: rollout stopped at the wall-clock guard; this result is "
                "machine-dependent and not reproducible across machines."
            )

        snapshot_fingerprint = snapshot.fingerprint()
        run_id = _run_id(
            snapshot_fingerprint=snapshot_fingerprint,
            scenario=scenario,
            seed=seed,
            grade_model=self._grades,
            memory_version=self._memory.engine_version,
            policy_id=policy.policy_id,
            fuzz_seed=fuzz_seed,
        )
        return SimulationResult(
            run_id=run_id,
            scenario_id=scenario.scenario_id,
            snapshot_fingerprint=snapshot_fingerprint,
            seed=seed,
            status=(
                ScheduleStatus.PARTIAL if truncated else ScheduleStatus.FEASIBLE
            ),
            engine_id=self.engine_id,
            engine_version=self.engine_version,
            memory_model_id=self._memory.engine_id,
            memory_model_version=self._memory.engine_version,
            grade_model_id=self._grades.model_id,
            grade_model_version=self._grades.model_version,
            policy_id=policy.policy_id,
            weighted_recall=weighted,
            unweighted_recall=unweighted,
            mean_terminal_recall=(unweighted / eligible if eligible else 0.0),
            eligible_cards=eligible,
            unlearned_cards=unlearned,
            incomplete_learning_cards=incomplete,
            total_attempts=sum(attempts_by_day.values()),
            attempts_by_day=attempts_by_day,
            grade_counts=grade_counts,
            per_card_recall=per_card,
            warnings=tuple(warnings),
            termination_reason=termination_reason,
            truncated=truncated,
            work_units_used=work_units,
            fuzz_preview=fuzz_rng is not None,
            fuzz_seed=fuzz_seed,
            actions_by_day={
                day: tuple(card_ids) for day, card_ids in actions_by_day.items()
            },
        )


def _run_id(
    *,
    snapshot_fingerprint: str,
    scenario: ExamScenario,
    seed: int,
    grade_model: GradeModel,
    memory_version: str,
    policy_id: str,
    fuzz_seed: int | None,
) -> str:
    payload: dict[str, object] = {
        "snapshot": snapshot_fingerprint,
        "scenario": scenario.to_dict(),
        "seed": seed,
        "engine": [ENGINE_ID, __version__],
        "memory": ["fsrs_core", memory_version],
        "grade_model": [grade_model.model_id, grade_model.model_version],
        "policy": policy_id,
    }
    if fuzz_seed is not None:
        payload["fuzz_seed"] = fuzz_seed
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return "sim-" + sha256(encoded.encode("utf-8")).hexdigest()[:16]
