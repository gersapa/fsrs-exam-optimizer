"""Policy-aware scenario comparison."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from ..contracts.errors import InvalidScenario
from ..contracts.models import ExamScenario, MemorySnapshot
from ..contracts.orchestration import ScenarioComparison
from ..contracts.policy import PolicyComparisonOptions
from ..contracts.policy_ids import PolicyId, normalize_policies
from ..evaluation.policy_comparison import PolicyEvaluator, run_comparison


def compare_scenario_set(
    snapshot: MemorySnapshot,
    scenarios: Sequence[ExamScenario],
    *,
    evaluators: Mapping[PolicyId, PolicyEvaluator],
    policies: Sequence[str | PolicyId],
    options: PolicyComparisonOptions,
) -> ScenarioComparison:
    """Evaluate the same policies for every scenario on one snapshot."""
    if not scenarios:
        raise InvalidScenario("at least one scenario is required")
    ids = [scenario.scenario_id for scenario in scenarios]
    if len(ids) != len(set(ids)):
        raise InvalidScenario("scenario_ids must be unique")
    first = scenarios[0]
    for scenario in scenarios[1:]:
        if (
            scenario.time_zone != first.time_zone
            or scenario.day_start_hour != first.day_start_hour
        ):
            raise InvalidScenario(
                "scenario comparison requires one timezone and day-start hour"
            )
    selected = normalize_policies(policies)
    results = tuple(
        run_comparison(
            snapshot,
            scenario,
            selected,
            evaluators=evaluators,
            options=options,
        )
        for scenario in scenarios
    )
    return ScenarioComparison(
        snapshot_fingerprint=snapshot.fingerprint(),
        scenario_results=results,
        warnings=(
            "scenario_comparison: all scenarios share one snapshot, model, and "
            "evaluation seed policy; only the scenario constraints differ.",
        ),
    )


__all__ = ["compare_scenario_set"]
