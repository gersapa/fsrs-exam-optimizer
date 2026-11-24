"""Print an aggregate, read-only Anki collection coverage report.

Usage:
    uv run python scripts/anki_coverage.py --collection path/to/collection.anki2

The report contains no note text, card content, tags, or deck names.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from anki_coverage_lib import collect_coverage


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    report = collect_coverage(args.collection)
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
