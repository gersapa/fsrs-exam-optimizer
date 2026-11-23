"""Test double for the future app snapshot adapter.

The real adapter will live in
``fsrs_cards/apps/api/src/fsrs_cards_api/infrastructure/exam_optimizer/snapshot.py``
(phase 2 of the transition plan). This copy is deliberately narrow: it opens a
SQLite library with ``mode=ro``, maps rows to neutral DTOs, and imports only the
public ``fsrs_exam_optimizer`` facade. The fixture schema below is a minimal
test schema, not the application's schema.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from fsrs_exam_optimizer import (
    CardMemoryState,
    CardState,
    InvalidMemorySnapshot,
    MemorySnapshot,
    PresetConfig,
)

_CARD_COLUMNS = (
    "card_id, preset_id, deck_id, tags, state, step, stability, difficulty, "
    "due_at, last_review_at, created_at, reps, lapses, retention_override, "
    "suspended, buried"
)
_PRESET_COLUMNS = (
    "preset_id, parameters, desired_retention, learning_steps, relearning_steps, "
    "maximum_interval, enable_fuzzing, version"
)


def connect_read_only(database: Path) -> sqlite3.Connection:
    """Open the library so SQLite itself refuses every write."""
    return sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)


def _timestamp(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


def _required_timestamp(value: str | None) -> datetime:
    parsed = _timestamp(value)
    if parsed is None:
        raise InvalidMemorySnapshot("cards.created_at is required")
    return parsed


def read_snapshot(
    database: Path,
    *,
    snapshot_id: str,
    subject_id: str,
    source_fingerprint: str,
) -> MemorySnapshot:
    """Build a neutral snapshot from a read-only SQLite library."""
    with closing(connect_read_only(database)) as connection:
        preset_rows = connection.execute(
            f"SELECT {_PRESET_COLUMNS} FROM presets ORDER BY preset_id"
        ).fetchall()
        card_rows = connection.execute(
            f"SELECT {_CARD_COLUMNS} FROM cards ORDER BY card_id"
        ).fetchall()

    presets = {
        row[0]: PresetConfig(
            preset_id=row[0],
            parameters=tuple(json.loads(row[1])),
            desired_retention=row[2],
            learning_steps_seconds=tuple(json.loads(row[3])),
            relearning_steps_seconds=tuple(json.loads(row[4])),
            maximum_interval_days=row[5],
            enable_fuzzing=bool(row[6]),
            version=row[7],
        )
        for row in preset_rows
    }
    cards = tuple(
        CardMemoryState(
            card_id=row[0],
            preset_id=row[1],
            deck_id=row[2],
            tags=tuple(json.loads(row[3])) if row[3] else (),
            state=CardState(row[4]),
            step=row[5],
            stability=row[6],
            difficulty=row[7],
            due_at=_timestamp(row[8]),
            last_review_at=_timestamp(row[9]),
            created_at=_required_timestamp(row[10]),
            reps=row[11],
            lapses=row[12],
            retention_override=row[13],
            suspended=bool(row[14]),
            buried=bool(row[15]),
        )
        for row in card_rows
    )
    return MemorySnapshot(
        snapshot_id=snapshot_id,
        subject_id=subject_id,
        created_at=datetime.fromisoformat("2026-11-22T16:00:00+00:00"),
        cards=cards,
        presets=presets,
        source_fingerprint=source_fingerprint,
    )
