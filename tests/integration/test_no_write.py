"""Adapter-level import and zero-write integration tests.

A synthetic SQLite library stands in for the application's database. The test
adapter reads it through SQLite's ``mode=ro`` URI, the library receives only
neutral DTOs, and the database bytes and directory are asserted unchanged.
"""

from __future__ import annotations

import ast
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest
from fsrs_core.kernel.defaults import DEFAULT_FSRS6_PARAMETERS

from fsrs_exam_optimizer import MemorySnapshot, no_extra_reviews, optimize_schedule
from tests.integration import app_snapshot_adapter
from tests.integration.app_snapshot_adapter import connect_read_only, read_snapshot
from tests.support import SUBJECT_ID, make_scenario

REVIEW_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"
LEARNING_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2"
NEW_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3"
SUSPENDED_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa4"
PRESET_ID = "22222222-2222-4222-8222-222222222222"

SCHEMA = """
CREATE TABLE presets (
    preset_id TEXT PRIMARY KEY,
    parameters TEXT NOT NULL,
    desired_retention REAL NOT NULL,
    learning_steps TEXT NOT NULL,
    relearning_steps TEXT NOT NULL,
    maximum_interval INTEGER NOT NULL,
    enable_fuzzing INTEGER NOT NULL,
    version INTEGER NOT NULL
);
CREATE TABLE cards (
    card_id TEXT PRIMARY KEY,
    preset_id TEXT NOT NULL REFERENCES presets(preset_id),
    deck_id TEXT,
    tags TEXT,
    state INTEGER NOT NULL,
    step INTEGER,
    stability REAL,
    difficulty REAL,
    due_at TEXT,
    last_review_at TEXT,
    created_at TEXT NOT NULL,
    reps INTEGER NOT NULL,
    lapses INTEGER NOT NULL,
    retention_override REAL,
    suspended INTEGER NOT NULL,
    buried INTEGER NOT NULL
);
"""


def build_library(directory: Path) -> Path:
    database = directory / "library.sqlite"
    with sqlite3.connect(database) as connection:
        connection.executescript(SCHEMA)
        connection.execute(
            "INSERT INTO presets VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                PRESET_ID,
                json.dumps(list(DEFAULT_FSRS6_PARAMETERS)),
                0.9,
                json.dumps([60, 600]),
                json.dumps([600]),
                36500,
                1,
                0,
            ),
        )
        connection.executemany(
            "INSERT INTO cards VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    REVIEW_ID, PRESET_ID, "deck-a", json.dumps(["exam"]), 2, None,
                    10.0, 5.0, "2026-11-27T16:00:00+00:00",
                    "2026-11-17T16:00:00+00:00", "2026-10-23T16:00:00+00:00",
                    3, 0, None, 0, 0,
                ),
                (
                    LEARNING_ID, PRESET_ID, "deck-a", "[]", 1, 0,
                    2.0, 5.0, "2026-11-22T16:00:00+00:00",
                    "2026-11-22T14:00:00+00:00", "2026-11-21T16:00:00+00:00",
                    1, 0, None, 0, 0,
                ),
                (
                    NEW_ID, PRESET_ID, "deck-b", json.dumps(["reading"]), 0, 0,
                    None, None, None, None, "2026-11-21T16:00:00+00:00",
                    0, 0, None, 0, 0,
                ),
                (
                    SUSPENDED_ID, PRESET_ID, "deck-b", "[]", 2, None,
                    8.0, 4.0, "2026-12-01T16:00:00+00:00",
                    "2026-11-20T16:00:00+00:00", "2026-10-20T16:00:00+00:00",
                    5, 0, None, 1, 0,
                ),
            ],
        )
    return database


def file_state(directory: Path) -> dict[str, str]:
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(directory.iterdir())
        if path.is_file()
    }


def row_counts(database: Path) -> dict[str, int]:
    with connect_read_only(database) as connection:
        return {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("cards", "presets")
        }


@pytest.fixture
def library(tmp_path: Path) -> Path:
    return build_library(tmp_path)


def test_snapshot_round_trip_from_a_read_only_library(library: Path) -> None:
    snapshot = read_snapshot(
        library,
        snapshot_id="db-snapshot",
        subject_id=SUBJECT_ID,
        source_fingerprint="db-source",
    )
    assert len(snapshot.cards) == 4
    assert len(snapshot.presets) == 1
    restored = MemorySnapshot.from_dict(json.loads(json.dumps(snapshot.to_dict())))
    assert restored == snapshot
    assert restored.fingerprint() == snapshot.fingerprint()


def test_planning_and_baseline_write_nothing(library: Path) -> None:
    before_files = file_state(library.parent)
    before_counts = row_counts(library)
    before_fingerprint = hashlib.sha256(library.read_bytes()).hexdigest()

    snapshot = read_snapshot(
        library,
        snapshot_id="db-snapshot",
        subject_id=SUBJECT_ID,
        source_fingerprint="db-source",
    )
    scenario = make_scenario()
    baseline = no_extra_reviews(snapshot, scenario)
    result = optimize_schedule(snapshot, scenario)

    assert file_state(library.parent) == before_files
    assert row_counts(library) == before_counts
    assert hashlib.sha256(library.read_bytes()).hexdigest() == before_fingerprint

    assert baseline.eligible_cards == 3
    assert baseline.unlearned_cards == 1
    assert result.snapshot_fingerprint == snapshot.fingerprint()
    assert result.status.value == "feasible"
    scheduled = {
        action.card_id
        for day in result.daily_plan
        for action in day.planned_actions
    }
    assert scheduled <= {REVIEW_ID, LEARNING_ID}
    assert SUSPENDED_ID not in scheduled


def test_the_database_connection_refuses_writes(library: Path) -> None:
    with connect_read_only(library) as connection:
        with pytest.raises(sqlite3.OperationalError):
            connection.execute(
                "INSERT INTO cards (card_id, preset_id, created_at, state, reps, lapses, "
                "suspended, buried) VALUES ('x', ?, '2026-11-22T00:00:00+00:00', 0, 0, 0, 0, 0)",
                (PRESET_ID,),
            )
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM cards")


def test_adapter_imports_only_the_public_facade() -> None:
    source = Path(app_snapshot_adapter.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            modules.add(node.module)
    library_imports = {module for module in modules if module.startswith("fsrs_")}
    assert library_imports == {"fsrs_exam_optimizer"}
    for forbidden in ("fsrs_core", "sqlalchemy", "exam_revision"):
        assert forbidden not in modules
