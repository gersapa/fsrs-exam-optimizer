"""Synthetic tests for the Anki revlog importer (ANKI-01)."""

from __future__ import annotations

import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fsrs_exam_optimizer import CardState, Rating

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from anki_observations_lib import extract_observations  # noqa: E402


def _ms(year: int, month: int, day: int, hour: int = 8, minute: int = 0) -> int:
    return int(datetime(year, month, day, hour, minute, tzinfo=UTC).timestamp() * 1000)


def _collection(path: Path) -> Path:
    con = sqlite3.connect(path)
    con.execute(
        """
        create table revlog (
            id integer primary key, cid integer, usn integer, ease integer,
            ivl integer, lastIvl integer, factor integer, time integer, type integer
        )
        """
    )
    rows = [
        (_ms(2025, 2, 1, 8, 0), 1, 3, 0, 0, 2500, 1000, 0),
        (_ms(2025, 2, 1, 8, 10), 1, 3, 0, 0, 2500, 900, 0),
        (_ms(2025, 2, 2, 8, 0), 1, 3, 10, 0, 2500, 1100, 1),
        (_ms(2025, 2, 10, 8, 0), 1, 1, 10, 10, 2500, 1200, 2),
        (_ms(2025, 2, 10, 8, 10), 1, 3, 0, 10, 2500, 1000, 2),
        (_ms(2025, 2, 20, 8, 0), 1, 4, 20, 10, 2500, 800, 1),
        (_ms(2025, 2, 3, 8, 0), 2, 3, 5, 0, 2500, 700, 1),
        (_ms(2025, 2, 4, 8, 0), 2, 3, 0, 5, 2500, 700, 3),
        (_ms(2025, 2, 5, 8, 0), 2, 0, 0, 5, 2500, 700, 4),
        (_ms(2025, 2, 6, 8, 0), 2, 0, 0, 5, 2500, 700, 0),
    ]
    con.executemany(
        "insert into revlog values (?, ?, 0, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    con.commit()
    con.close()
    return path


def test_extract_observations_infers_states_and_steps(tmp_path: Path) -> None:
    observations = extract_observations(_collection(tmp_path / "collection.anki2"))
    assert len(observations) == 7  # cram, rescheduled, and unrated rows excluded
    card1 = [item for item in observations if item.card_id == "1"]
    assert [item.sequence for item in card1] == [0, 1, 2, 3, 4, 5]
    assert [item.state_before for item in card1] == [
        CardState.NEW,
        CardState.LEARNING,
        CardState.REVIEW,
        CardState.RELEARNING,
        CardState.RELEARNING,
        CardState.REVIEW,
    ]
    assert [item.step_before for item in card1] == [0, 1, None, 0, 1, None]
    assert [item.rating for item in card1] == [
        Rating.GOOD,
        Rating.GOOD,
        Rating.GOOD,
        Rating.AGAIN,
        Rating.GOOD,
        Rating.EASY,
    ]
    assert card1[0].state_after is CardState.LEARNING
    assert card1[1].state_after is CardState.REVIEW
    assert card1[2].scheduled_interval_days == 10
    assert card1[3].scheduled_interval_days == 10
    assert card1[5].scheduled_interval_days == 20
    assert all(item.source_kind == "anki_external" for item in observations)
    assert all(item.log_id for item in observations)


def test_since_filter_keeps_only_the_window(tmp_path: Path) -> None:
    observations = extract_observations(
        _collection(tmp_path / "collection.anki2"), since="2025-02-05"
    )
    assert len(observations) == 3
    assert {item.card_id for item in observations} == {"1"}


def test_missing_collection_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        extract_observations(tmp_path / "missing.anki2")
