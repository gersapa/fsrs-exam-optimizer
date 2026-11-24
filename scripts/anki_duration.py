"""Summarize exploratory review durations from the external Anki corpus (ANKI-03).

Primary: the FSRS-era window (default 2025-01-01 onward).
Sensitivity: all usable history, reported separately with an era-mixing warning.

This is a descriptive duration model. It does **not** enable review-time caps
(ADR-0015 keeps them unsupported) and does not change scheduling, selection, or
attempt accounting. The output is aggregate-only: no card IDs, timestamps, note
text, tags, or deck names are printed or written.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from anki_observations_lib import extract_observations

from fsrs_exam_optimizer import (
    DurationModelLabel,
    DurationModelReport,
    ReviewObservation,
    fit_duration_model,
)

_NOTE = (
    "Exploratory duration distribution from the same-user external Anki corpus. "
    "Not a calibrated study-time budget, not personalized to fsrs_cards, and not "
    "an admission rule (ADR-0015). Aggregate-only output."
)


def _summary(report: DurationModelReport) -> dict[str, object]:
    payload = report.to_dict()
    payload["fallback_cell_count"] = sum(
        1 for cell in report.cells if cell.uses_global_fallback
    )
    return payload


def _fit(
    observations: tuple[ReviewObservation, ...], minimum_samples: int
) -> DurationModelReport:
    _, report = fit_duration_model(
        observations,
        minimum_samples=minimum_samples,
        label=DurationModelLabel.EXPLORATORY,
        source="external",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True, type=Path)
    parser.add_argument("--timezone", default="UTC")
    parser.add_argument("--day-start-hour", type=int, default=4)
    parser.add_argument("--primary-since", default="2025-01-01")
    parser.add_argument("--minimum-samples", type=int, default=30)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    primary = extract_observations(
        args.collection,
        since=args.primary_since,
        timezone=args.timezone,
        day_start_hour=args.day_start_hour,
    )
    primary_report = _fit(primary, args.minimum_samples)

    full = extract_observations(
        args.collection,
        since=None,
        timezone=args.timezone,
        day_start_hour=args.day_start_hour,
    )
    full_report = _fit(full, args.minimum_samples)

    payload = {
        "exploratory": True,
        "primary_window": args.primary_since,
        "primary": _summary(primary_report),
        "sensitivity_full_history": _summary(full_report),
        "note": _NOTE,
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
