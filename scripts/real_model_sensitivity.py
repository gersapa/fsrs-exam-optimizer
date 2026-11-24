"""Compare four policies under the fallback and real per-user grade models.

This is a **personalized-model sensitivity check**, never the primary policy
comparison. It reads the app database read-only, fits the real per-user grade
model (ADR-0037), loads a snapshot and scenario exported from the app, and runs
``compare_policies`` twice with identical seeds, rollouts, and pairing:

- ``baseline_fallback``: the generic ``ProfileGradeModel``;
- ``real_fitted``: the ``personalized_calibration`` model.

The output is aggregate-only and explicitly labelled. It must not be reported
as a policy-superiority claim or as the primary ``E_D - E_B`` result. The
real fit is single-user and sample-size limited.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from app_observations_lib import read_observations

from fsrs_exam_optimizer import (
    ExamScenario,
    MemorySnapshot,
    PolicyComparison,
    PolicyComparisonOptions,
    calibrate_grade_model,
    compare_policies,
)
from fsrs_exam_optimizer.adapters.grade_model import ProfileGradeModel

ANALYSIS = "personalized_model_sensitivity"
SCHEMA = "personalized_model_sensitivity/1"
DISCLAIMER = (
    "Sensitivity check only. The real grade model is a single-user, "
    "sample-size-limited behavior fit; this is not a population model, not FSRS "
    "transition calibration, and not a policy-superiority claim."
)


def _comparison_summary(comparison: PolicyComparison) -> dict[str, object]:
    """Keep aggregate results; omit schedules, cards, and per-card recall."""

    policies = [
        {
            "policy": result.policy.value,
            "status": result.status.value,
            "weighted_recall": result.weighted_recall,
            "unweighted_recall": result.unweighted_recall,
            "mean_terminal_recall": result.mean_terminal_recall,
            "attempts_used": result.attempts_used,
            "attempts_allowed": result.attempts_allowed,
            "uncertainty": result.uncertainty.to_dict(),
            "provenance": result.provenance.to_dict(),
            "warnings": list(result.warnings),
        }
        for result in comparison.policy_results
    ]
    comparisons = {
        name: (value.to_dict() if value is not None else None)
        for name, value in comparison.comparisons.items()
    }
    return {
        "run_id": comparison.run_id,
        "scenario_id": comparison.scenario_id,
        "snapshot_fingerprint": comparison.snapshot_fingerprint,
        "shared_conditions_fingerprint": comparison.shared_conditions_fingerprint,
        "search_seed": comparison.search_seed,
        "evaluation_seed": comparison.evaluation_seed,
        "evaluation_rollouts": comparison.evaluation_rollouts,
        "search_rollouts": comparison.search_rollouts,
        "pairing": comparison.pairing,
        "policies": policies,
        "comparisons": comparisons,
        "primary_comparison": comparison.primary_comparison,
        "warnings": list(comparison.warnings),
    }


def _load_json(path: Path) -> Mapping[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise ValueError(f"{path} must contain a JSON object")
    return payload


def _options(args: argparse.Namespace) -> PolicyComparisonOptions:
    return PolicyComparisonOptions(
        evaluation_rollouts=args.evaluation_rollouts,
        search_rollouts=args.search_rollouts,
        search_seed=args.search_seed,
        evaluation_seed=args.evaluation_seed,
        pairing=args.pairing,
        work_unit_budget=args.work_unit_budget,
        deadline_seconds=args.deadline_seconds,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--scenario", required=True, type=Path)
    parser.add_argument("--user-id", default=None)
    parser.add_argument("--minimum-observations", type=int, default=50)
    parser.add_argument("--evaluation-rollouts", type=int, default=20)
    parser.add_argument("--search-rollouts", type=int, default=1)
    parser.add_argument("--search-seed", type=int, default=0)
    parser.add_argument("--evaluation-seed", type=int, default=0)
    parser.add_argument("--pairing", default="paired_index")
    parser.add_argument("--work-unit-budget", type=int, default=None)
    parser.add_argument("--deadline-seconds", type=float, default=None)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    snapshot = MemorySnapshot.from_dict(_load_json(args.snapshot))
    scenario = ExamScenario.from_dict(_load_json(args.scenario))
    observations = read_observations(args.database, user_id=args.user_id)
    model, report = calibrate_grade_model(
        observations,
        source="real",
        minimum_observations=args.minimum_observations,
    )
    options = _options(args)

    baseline = compare_policies(
        snapshot,
        scenario,
        options=options,
        grade_model=ProfileGradeModel(),
    )
    fitted = compare_policies(
        snapshot,
        scenario,
        options=options,
        grade_model=model,
    )
    if baseline.run_id == fitted.run_id:
        raise SystemExit(
            "fallback and fitted comparisons share a run_id; refusing to "
            "publish an ambiguous sensitivity result"
        )

    payload = {
        "schema": SCHEMA,
        "analysis": ANALYSIS,
        "generated_at": datetime.now(UTC).isoformat(),
        "disclaimer": DISCLAIMER,
        "model": {
            "label": report.label.value,
            "source": report.source,
            "personalized": report.personalized,
            "model_id": report.model_id,
            "model_version": report.model_version,
            "artifact_hash": model.artifact_hash,
            "train_count": report.train_count,
            "validation_count": report.validation_count,
            "test_count": report.test_count,
            "warnings": list(report.warnings),
        },
        "inputs": {
            "snapshot_id": snapshot.snapshot_id,
            "scenario_id": scenario.scenario_id,
            "snapshot_fingerprint": snapshot.fingerprint(),
            "options": options.to_dict(),
        },
        "baseline_fallback": _comparison_summary(baseline),
        "real_fitted": _comparison_summary(fitted),
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
