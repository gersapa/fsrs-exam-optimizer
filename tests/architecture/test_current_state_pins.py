"""Current-state documentation pins must match docs/current-state.json."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fsrs_exam_optimizer import __version__

_ROOT = Path(__file__).resolve().parents[2]
_STATE = json.loads((_ROOT / "docs" / "current-state.json").read_text(encoding="utf-8"))

_CURRENT_DOCS = (
    "CLAUDE.md",
    "README.md",
    "docs/tasks/slice-roadmap.md",
    "docs/tasks/APP-CONSUMPTION-HANDOFF.md",
    "docs/testing.md",
    "docs/architecture/00_INVARIANTS.md",
    "docs/architecture/03_DATA_MAPPING.md",
    "docs/architecture/11_DEPENDENCY_MAP.md",
)


def _text(relative: str) -> str:
    return (_ROOT / relative).read_text(encoding="utf-8")


def test_library_version_matches_the_current_state_file() -> None:
    assert _STATE["library"]["version"] == __version__


def test_current_pins_appear_in_every_current_state_document() -> None:
    app = _STATE["app"]
    for relative in _CURRENT_DOCS:
        text = _text(relative)
        assert app["master"] in text, f"{relative} is missing app master {app['master']}"
        assert app["optimizer_ref"] in text, (
            f"{relative} is missing optimizer ref {app['optimizer_ref']}"
        )


def test_schema_pin_appears_where_the_schema_is_described() -> None:
    app = _STATE["app"]
    for relative in (
        "CLAUDE.md",
        "docs/testing.md",
        "docs/architecture/00_INVARIANTS.md",
        "docs/architecture/03_DATA_MAPPING.md",
        "docs/architecture/11_DEPENDENCY_MAP.md",
    ):
        text = _text(relative)
        assert f"schema {app['schema_version']}" in text or (
            f"schema {app['schema_version']}," in text
        ), f"{relative} is missing schema {app['schema_version']}"
        assert app["alembic_revision"] in text, (
            f"{relative} is missing Alembic {app['alembic_revision']}"
        )


def test_stale_pins_are_not_present_outside_historical_notes() -> None:
    stale = tuple(_STATE["stale_pins"])
    failures: list[str] = []
    for relative in _CURRENT_DOCS:
        for number, line in enumerate(_text(relative).splitlines(), start=1):
            lowered = line.lower()
            if "historical" in lowered or "superseded" in lowered:
                continue
            for pin in stale:
                if pin in line:
                    failures.append(f"{relative}:{number}: stale pin {pin}")
    assert failures == []


def test_last_truth_pass_is_recent() -> None:
    last = date.fromisoformat(_STATE["last_truth_pass"])
    age = (date.today() - last).days
    assert age <= 60, (
        "docs truth pass is older than 60 days; run docs/tasks/docs-truth-pass.md "
        "and update docs/current-state.json"
    )


def test_next_truth_pass_is_scheduled() -> None:
    next_pass = date.fromisoformat(_STATE["next_scheduled"])
    assert next_pass > date.fromisoformat(_STATE["last_truth_pass"])


def test_scheduled_truth_pass_is_not_overdue() -> None:
    next_pass = date.fromisoformat(_STATE["next_scheduled"])
    assert next_pass >= date.today(), (
        "the scheduled docs truth pass is overdue; run docs/tasks/docs-truth-pass.md"
    )
