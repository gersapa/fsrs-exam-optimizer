"""Future-only rolling replanning reconciled against an application ledger."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime
from hashlib import sha256

from ..contracts.errors import InvalidScenario, StaleSnapshot, UnsupportedCapability
from ..contracts.models import ExamScenario, MemorySnapshot
from ..contracts.orchestration import ProgressLedger
from ..contracts.policy import PolicyComparison, PolicyComparisonOptions
from ..contracts.policy_ids import PolicyId, normalize_policies
from ..domain import effective_study_days
from ..evaluation.policy_comparison import PolicyEvaluator, run_comparison
from ..ports.calendar import CalendarPort


def reconcile_scenario(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    progress: ProgressLedger,
    *,
    calendar: CalendarPort,
    replan_at: datetime | None = None,
) -> tuple[ExamScenario, tuple[str, ...]]:
    """Return the remaining-horizon scenario and reconciliation warnings.

    The ledger is authoritative for consumed capacity only. Memory state comes
    from the freshly supplied snapshot, so completed reviews are never replayed
    or double-charged. ``replan_at`` is the wall-clock instant of this replan;
    when supplied it prevents actions from being placed before the caller's
    present time. Anything that cannot be applied is rejected rather than
    silently ignored.
    """
    if progress.current_snapshot_fingerprint != snapshot.fingerprint():
        raise StaleSnapshot(
            "progress ledger was produced for snapshot "
            f"{progress.current_snapshot_fingerprint!r}, but the supplied snapshot is "
            f"{snapshot.fingerprint()!r}; discard the old plan and rebuild the ledger"
        )
    if scenario.daily_time_cap_seconds is not None or (
        scenario.total_time_cap_seconds is not None
    ):
        raise UnsupportedCapability(
            "rolling_replan: time budgets are not supported by the current policies"
        )

    original_days = set(effective_study_days(scenario, calendar))
    _validate_usage_days(
        progress.attempts_used_by_study_day, original_days, "attempts_used_by_study_day"
    )
    _validate_usage_days(
        progress.seconds_used_by_study_day, original_days, "seconds_used_by_study_day"
    )
    _validate_usage_days(
        progress.committed_new_cards_by_day, original_days, "committed_new_cards_by_day"
    )

    plan_start = scenario.plan_start_at
    last_review = progress.last_real_review_at
    if last_review is not None:
        if last_review >= scenario.exam_at:
            raise InvalidScenario(
                "last_real_review_at must be before the exam instant"
            )
        if last_review > plan_start:
            plan_start = last_review
    if replan_at is not None:
        if replan_at.tzinfo is None or replan_at.utcoffset() is None:
            raise InvalidScenario("replan_at must be timezone-aware")
        if replan_at >= scenario.exam_at:
            raise InvalidScenario("replan_at must be before the exam instant")
        if replan_at > plan_start:
            plan_start = replan_at

    provisional = replace(scenario, plan_start_at=plan_start)
    remaining_days = effective_study_days(provisional, calendar)
    cap_map = _remaining_daily_caps(scenario, remaining_days, progress)
    total_cap = _remaining_total_cap(scenario, progress)
    adjusted = replace(
        scenario,
        plan_start_at=plan_start,
        daily_attempt_cap=None if cap_map is not None else scenario.daily_attempt_cap,
        daily_attempt_caps=cap_map,
        total_attempt_cap=total_cap,
    )

    warnings = [
        "rolling_replan: memory comes from the supplied snapshot; the ledger is "
        "used only to reconcile remaining attempts, never to replay reviews.",
        "rolling_replan: changes apply only to the remaining horizon; completed "
        "reviews and consumed capacity are locked.",
    ]
    if plan_start != scenario.plan_start_at:
        warnings.append(
            "rolling_replan: plan_start_at advanced to the latest real review or "
            f"replan instant at {plan_start.isoformat()}."
        )
    if progress.completed_review_ids:
        warnings.append(
            "rolling_replan: "
            f"{len(progress.completed_review_ids)} completed review id(s) were "
            "accepted as unique; they are not re-simulated."
        )
    if progress.committed_new_cards_by_day:
        warnings.append(
            "committed_new_cards_unsupported: committed new cards are recorded but "
            "new-card allocation and first-learning behavior remain unsupported."
        )
    if progress.seconds_used_by_study_day:
        warnings.append(
            "seconds_usage_ignored: no policy supports time budgets; recorded "
            "seconds do not constrain the remaining plan."
        )
    if progress.existing_plan_id is not None:
        warnings.append(
            f"rolling_replan: replaces existing plan {progress.existing_plan_id!r}."
        )
    warnings.append(f"progress_ledger_fingerprint: {progress.fingerprint()}.")
    return adjusted, tuple(warnings)


def run_rolling_replan(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    progress: ProgressLedger,
    *,
    evaluators: Mapping[PolicyId, PolicyEvaluator],
    policies: Sequence[str | PolicyId],
    options: PolicyComparisonOptions,
    calendar: CalendarPort,
    replan_at: datetime | None = None,
) -> PolicyComparison:
    """Reconcile, evaluate the remaining horizon, and stamp ledger provenance."""
    adjusted, reconciliation_warnings = reconcile_scenario(
        snapshot,
        scenario,
        progress,
        calendar=calendar,
        replan_at=replan_at,
    )
    selected = normalize_policies(policies)
    base = run_comparison(
        snapshot,
        adjusted,
        selected,
        evaluators=evaluators,
        options=options,
    )
    ledger_fingerprint = progress.fingerprint()
    shared = _fingerprint(
        {
            "base": base.shared_conditions_fingerprint,
            "ledger": ledger_fingerprint,
        }
    )
    run_id = "replan-" + _fingerprint(
        {
            "base": base.run_id,
            "ledger": ledger_fingerprint,
            "adjusted_scenario": adjusted.to_dict(),
        }
    )
    return replace(
        base,
        run_id=run_id,
        shared_conditions_fingerprint=shared,
        warnings=base.warnings + reconciliation_warnings,
    )


def _validate_usage_days(
    usage: Mapping[date, object],
    allowed_days: set[date],
    label: str,
) -> None:
    for day in usage:
        if day not in allowed_days:
            raise InvalidScenario(
                f"{label} contains {day.isoformat()}, which is not an effective "
                "study day for this scenario"
            )


def _remaining_daily_caps(
    scenario: ExamScenario,
    remaining_days: tuple[date, ...],
    progress: ProgressLedger,
) -> dict[date, int | None] | None:
    used = progress.attempts_used_by_study_day
    if scenario.daily_attempt_caps is not None:
        caps: dict[date, int | None] = {}
        for day in remaining_days:
            if day not in scenario.daily_attempt_caps:
                raise InvalidScenario(
                    "daily_attempt_caps has no entry for effective study day "
                    f"{day.isoformat()}"
                )
            cap = scenario.daily_attempt_caps[day]
            caps[day] = None if cap is None else max(0, cap - used.get(day, 0))
        return caps
    if scenario.daily_attempt_cap is None:
        return None
    return {
        day: max(0, scenario.daily_attempt_cap - used.get(day, 0))
        for day in remaining_days
    }


def _remaining_total_cap(
    scenario: ExamScenario,
    progress: ProgressLedger,
) -> int | None:
    if scenario.total_attempt_cap is None:
        return None
    consumed = sum(progress.attempts_used_by_study_day.values())
    return max(0, scenario.total_attempt_cap - consumed)


def _fingerprint(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return sha256(encoded.encode("utf-8")).hexdigest()[:16]


__all__ = ["reconcile_scenario", "run_rolling_replan"]
