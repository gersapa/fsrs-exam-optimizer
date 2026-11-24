"""Run the real per-user ``fsrs_cards`` behavior calibration (SLICE-07B).

Reads ``review_logs`` from the application's SQLite database read-only, fits
``calibrate_grade_model(..., source="real")``, and prints or writes aggregate
metrics only: counts, split sizes, log loss, Brier score, label, source,
personalization flag, and warnings. No observation rows, card IDs, note text,
tags, deck names, or personal fields are printed or persisted.

A real fit is single-user and sample-size limited (ADR-0037). It is not a
population model and not FSRS transition calibration.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from app_observations_lib import read_observations

from fsrs_exam_optimizer import (
    CalibrationReport,
    ExamOptimizerError,
    ReviewObservation,
    calibrate_grade_model,
)


def _distribution(observations: Sequence[ReviewObservation], attribute: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for observation in observations:
        value = getattr(observation, attribute)
        name = value.name
        counts[name] = counts.get(name, 0) + 1
    return dict(sorted(counts.items()))


def _payload(
    observations: Sequence[ReviewObservation],
    *,
    report: CalibrationReport,
    minimum_observations: int,
) -> dict[str, object]:
    # ``report`` is a CalibrationReport; keep the mapping explicit so only
    # aggregate fields reach the output.
    return {
        "schema": "real_profile_calibration/1",
        "source": report.source,
        "label": report.label.value,
        "personalized": report.personalized,
        "observations": len(observations),
        "minimum_observations": minimum_observations,
        "rating_distribution": _distribution(observations, "rating"),
        "state_distribution": _distribution(observations, "state_before"),
        "train": report.train_count,
        "validation": report.validation_count,
        "test": report.test_count,
        "validation_log_loss": report.validation_log_loss,
        "validation_brier": report.validation_brier,
        "test_log_loss": report.test_log_loss,
        "test_brier": report.test_brier,
        "model_id": report.model_id,
        "model_version": report.model_version,
        "artifact_hash": report.artifact_hash,
        "coverage_by_state": dict(report.coverage_by_state),
        "warnings": list(report.warnings),
        "note": (
            "Single-user, reset-safe fsrs_cards behavior calibration; "
            "not a population model and not FSRS transition calibration."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        required=True,
        type=Path,
        help="Path to the app SQLite database (opened read-only)",
    )
    parser.add_argument(
        "--user-id",
        default=None,
        help="Optional user UUID; the local profile has one user",
    )
    parser.add_argument(
        "--minimum-observations",
        type=int,
        default=50,
        help="Minimum eligible observations required before fitting",
    )
    parser.add_argument("--prior-strength", type=float, default=5.0)
    parser.add_argument("--train-fraction", type=float, default=0.6)
    parser.add_argument("--validation-fraction", type=float, default=0.2)
    parser.add_argument(
        "--output",
        type=Path,
        help="Write the aggregate JSON here instead of stdout",
    )
    args = parser.parse_args()

    observations = read_observations(args.database, user_id=args.user_id)
    try:
        _model, report = calibrate_grade_model(
            observations,
            source="real",
            train_fraction=args.train_fraction,
            validation_fraction=args.validation_fraction,
            prior_strength=args.prior_strength,
            minimum_observations=args.minimum_observations,
        )
    except ExamOptimizerError as exc:
        failure = {
            "schema": "real_profile_calibration/1",
            "status": "unavailable",
            "source": "real",
            "observations": len(observations),
            "error": f"{type(exc).__name__}: {exc}",
        }
        print(json.dumps(failure, indent=2, ensure_ascii=False))
        return 1

    payload = _payload(
        observations,
        report=report,
        minimum_observations=args.minimum_observations,
    )
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
