"""Synthetic tests for the aggregate Anki coverage report."""

from __future__ import annotations

import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from anki_coverage_lib import collect_coverage  # noqa: E402


def _epoch_ms(year: int, month: int, day: int) -> int:
    return int(datetime(year, month, day, tzinfo=UTC).timestamp() * 1000)


def _collection(path: Path, *, sched_ver: int = 3) -> Path:
    con = sqlite3.connect(path)
    cur = con.cursor()
    cur.executescript(
        """
        create table col (ver integer, crt integer);
        create table cards (id integer primary key, data text);
        create table revlog (
            id integer primary key, cid integer, usn integer, ease integer,
            ivl integer, lastIvl integer, factor integer, time integer, type integer
        );
        create table config (key text primary key, usn integer, mtime_secs integer, val blob);
        create table deck_config (id integer primary key, config blob);
        """
    )
    cur.execute("insert into col values (18, 1600000000)")
    cur.executemany(
        "insert into cards values (?, ?)",
        [
            (1, '{"s": 2.0, "d": 5.0, "dr": 0.9}'),
            (2, '{"s": 4.0, "d": 4.0}'),
            (3, "{}"),
        ],
    )
    cur.executemany(
        "insert into revlog values (?, ?, 0, ?, 10, 5, 2500, 1200, ?)",
        [
            (_epoch_ms(2025, 9, 1), 1, 3, 0),
            (_epoch_ms(2025, 9, 2), 1, 3, 1),
            (_epoch_ms(2025, 9, 3), 2, 2, 2),
            (_epoch_ms(2025, 9, 4), 2, 0, 3),
        ],
    )
    cur.executemany(
        "insert into config values (?, 0, 0, ?)",
        [
            ("rollover", b"4"),
            ("fsrs", b"true"),
            ("schedVer", str(sched_ver).encode()),
            ("lastFsrsOptimize", b"1"),
        ],
    )
    cur.execute("insert into deck_config values (1, x'00')")
    con.commit()
    con.close()
    return path


def test_collect_coverage_aggregates_without_content(tmp_path: Path) -> None:
    path = _collection(tmp_path / "collection.anki2")
    report = collect_coverage(path)

    assert report["schema_version"] == 18
    assert report["cards_count"] == 3
    assert report["deck_config_count"] == 1
    assert report["config"]["fsrs"] is True
    assert report["config"]["rollover"] == 4
    assert report["card_state"]["cards_with_fsrs_stability"] == 2
    assert report["card_state"]["cards_with_fsrs_difficulty"] == 2
    revlog = report["revlog"]
    assert revlog["total_rows"] == 4
    assert revlog["by_type"] == {
        "learning": 1,
        "review": 1,
        "relearning": 1,
        "cram": 1,
    }
    assert revlog["excluded_rows"] == {"cram": 1, "rescheduled": 0}
    assert revlog["windows"]["all_usable"]["total_usable"] == 3
    assert revlog["windows"]["since_2025-08-01"]["total_usable"] == 3
    assert revlog["windows"]["since_2026-01-01"]["total_usable"] == 0
    assert report["warnings"]
    assert "aggregate_only" in report["privacy"]
    assert "notes" not in str(report.get("tables", ""))


def test_scheduler_mismatch_is_reported(tmp_path: Path) -> None:
    path = _collection(tmp_path / "collection.anki2", sched_ver=2)
    report = collect_coverage(path)
    assert any(
        warning.startswith("scheduler_mismatch") for warning in report["warnings"]
    )


def test_missing_revlog_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "not_anki.sqlite"
    con = sqlite3.connect(path)
    con.execute("create table col (ver integer, crt integer)")
    con.commit()
    con.close()
    with pytest.raises(ValueError):
        collect_coverage(path)


def test_missing_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        collect_coverage(tmp_path / "missing.anki2")
