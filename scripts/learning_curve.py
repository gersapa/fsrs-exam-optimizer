"""Empirical learning curve from the app's read-only ``fsrs_cards`` history.

Fits the state/step grade model on growing chronological prefixes and scores each
fit on the contiguous block immediately after it, so the caller can see when
held-out log loss / Brier stop improving.

Reads ``review_logs`` read-only through ``app_observations_lib``. Output is
aggregate-only: counts and metrics. It never prints or writes card IDs,
per-review timestamps, note text, tags, or deck names. The baseline is the
transparent ``empirical_prior`` state/rating table, not ``ProfileGradeModel``.
This is descriptive evidence for a single user, not a statistical proof.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from app_observations_lib import read_observations

from fsrs_exam_optimizer import ExamOptimizerError, ReviewObservation
from fsrs_exam_optimizer.behavior.learning_curve import (
    DEFAULT_MINIMUM_EVALUATION,
    DEFAULT_MINIMUM_TRAIN,
    DEFAULT_PLATEAU_WINDOW,
    DEFAULT_TOLERANCE,
    LearningCurve,
    evaluate_learning_curve,
)

SCHEMA = "learning_curve/1"
_NOTE = (
    "Descriptive single-user learning curve over reset-safe app history. Each "
    "point is one held-out estimate without an interval. The baseline is an "
    "empirical state/rating prior, not ProfileGradeModel. Not a statistical "
    "proof or a policy result. Aggregate-only output."
)
_DEFAULT_FRACTIONS = (0.3, 0.5, 0.7, 0.9)


def _parse_floats(value: str) -> tuple[float, ...]:
    return tuple(float(item) for item in value.split(",") if item.strip())


def _parse_ints(value: str) -> tuple[int, ...]:
    return tuple(int(item) for item in value.split(",") if item.strip())


def _since_cutoff(since: str | None) -> datetime | None:
    if since is None:
        return None
    moment = datetime.fromisoformat(since)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment


def _filter_since(
    observations: tuple[ReviewObservation, ...], cutoff: datetime | None
) -> tuple[ReviewObservation, ...]:
    if cutoff is None:
        return observations
    return tuple(item for item in observations if item.review_time >= cutoff)


def _payload(
    observations: tuple[ReviewObservation, ...],
    curve: LearningCurve,
    *,
    since: str | None,
) -> dict[str, object]:
    return {
        "schema": SCHEMA,
        "source": "real",
        "since": since,
        "observations_read": len(observations),
        "curve": curve.to_dict(),
        "note": _NOTE,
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
        "--since",
        default=None,
        help="Optional ISO timestamp; ignore reviews before it",
    )
    sizes = parser.add_mutually_exclusive_group()
    sizes.add_argument(
        "--fractions",
        type=_parse_floats,
        default=None,
        help="Comma-separated training fractions in (0, 1), e.g. 0.3,0.5,0.7,0.9",
    )
    sizes.add_argument(
        "--train-sizes",
        type=_parse_ints,
        default=None,
        help="Comma-separated absolute training-prefix sizes",
    )
    parser.add_argument(
        "--minimum-train", type=int, default=DEFAULT_MINIMUM_TRAIN
    )
    parser.add_argument(
        "--minimum-evaluation", type=int, default=DEFAULT_MINIMUM_EVALUATION
    )
    parser.add_argument("--evaluation-block", type=int, default=None)
    parser.add_argument("--prior-strength", type=float, default=5.0)
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE)
    parser.add_argument(
        "--plateau-window", type=int, default=DEFAULT_PLATEAU_WINDOW
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    fractions = args.fractions
    if fractions is None and args.train_sizes is None:
        fractions = _DEFAULT_FRACTIONS

    observations = _filter_since(
        read_observations(args.database, user_id=args.user_id),
        _since_cutoff(args.since),
    )
    try:
        curve = evaluate_learning_curve(
            observations,
            train_sizes=args.train_sizes,
            fractions=fractions,
            minimum_train=args.minimum_train,
            minimum_evaluation=args.minimum_evaluation,
            evaluation_block=args.evaluation_block,
            prior_strength=args.prior_strength,
            tolerance=args.tolerance,
            plateau_window=args.plateau_window,
        )
    except ExamOptimizerError as exc:
        failure = {
            "schema": SCHEMA,
            "status": "unavailable",
            "source": "real",
            "since": args.since,
            "observations_read": len(observations),
            "error": f"{type(exc).__name__}: {exc}",
        }
        print(json.dumps(failure, indent=2, ensure_ascii=False))
        return 1

    payload = _payload(observations, curve, since=args.since)
    payload["status"] = "ok"
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
