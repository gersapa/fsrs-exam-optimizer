"""Run the external Anki behavior calibration comparison (ANKI-02).

Primary: the FSRS-era window (default 2025-01-01 onward).
Sensitivity: all usable history, reported separately with an era-mixing warning.

The output is aggregate-only: no card IDs, timestamps, note text, tags, or deck
names are printed or written.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from anki_observations_lib import extract_observations

from fsrs_exam_optimizer import calibrate_grade_model


def _summary(observations, report) -> dict:  # type: ignore[no-untyped-def]
    return {
        "observations": len(observations),
        "label": report.label.value,
        "source": report.source,
        "personalized": report.personalized,
        "train": report.train_count,
        "validation": report.validation_count,
        "test": report.test_count,
        "validation_log_loss": report.validation_log_loss,
        "validation_brier": report.validation_brier,
        "test_log_loss": report.test_log_loss,
        "test_brier": report.test_brier,
        "warnings": list(report.warnings),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True, type=Path)
    parser.add_argument("--timezone", default="UTC")
    parser.add_argument("--day-start-hour", type=int, default=4)
    parser.add_argument("--primary-since", default="2025-01-01")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    primary = extract_observations(
        args.collection,
        since=args.primary_since,
        timezone=args.timezone,
        day_start_hour=args.day_start_hour,
    )
    _, primary_report = calibrate_grade_model(
        primary, source="external", minimum_observations=50
    )
    full = extract_observations(
        args.collection,
        since=None,
        timezone=args.timezone,
        day_start_hour=args.day_start_hour,
    )
    _, full_report = calibrate_grade_model(
        full, source="external", minimum_observations=50
    )

    payload = {
        "primary_window": args.primary_since,
        "primary": _summary(primary, primary_report),
        "sensitivity_full_history": _summary(full, full_report),
        "note": (
            "External same-user Anki corpus; not personalized to fsrs_cards and "
            "not an FSRS transition calibration."
        ),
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
