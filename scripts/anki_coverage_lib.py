"""Read-only, aggregate-only Anki collection coverage reporting (ANKI-00).

The report never reads note text, card question/answer fields, tags, or deck
names. It extracts counts from ``revlog``, ``cards.data`` keys, selected config
flags, and schema metadata only, so it can be shared without personal content.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import Counter
from collections.abc import Mapping
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any

USABLE_TYPES = (0, 1, 2)
TYPE_NAMES = {
    0: "learning",
    1: "review",
    2: "relearning",
    3: "cram",
    4: "rescheduled",
}
RATING_NAMES = {0: "unrated", 1: "again", 2: "hard", 3: "good", 4: "easy"}
DEFAULT_WINDOWS = {
    "all_usable": None,
    "since_2025-08-01": "2025-08-01",
    "since_2026-01-01": "2026-01-01",
}
CONFIG_KEYS = (
    "rollover",
    "fsrs",
    "fsrsHealthCheck",
    "fsrsShortTermWithStepsEnabled",
    "lastFsrsOptimize",
    "schedVer",
    "sched2021",
    "dayLearnFirst",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _connect_ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(
        f"file:{path.as_posix()}?mode=ro&immutable=1", uri=True
    )


def _tables(cur: sqlite3.Cursor) -> set[str]:
    return {
        row[0]
        for row in cur.execute(
            "select name from sqlite_master where type='table'"
        )
    }


def _iso(epoch_ms: int | None) -> str | None:
    if not epoch_ms:
        return None
    return datetime.fromtimestamp(epoch_ms / 1000, tz=UTC).isoformat()


def _cutoff_ms(value: str | None) -> int | None:
    if value is None:
        return None
    start = datetime.combine(date.fromisoformat(value), time.min, tzinfo=UTC)
    return int(start.timestamp() * 1000)


def _decode_config(value: object) -> object:
    if isinstance(value, bytes):
        text = value.decode("utf-8", "replace")
    else:
        text = str(value)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _card_state_summary(cur: sqlite3.Cursor) -> dict[str, object]:
    key_counts: Counter[str] = Counter()
    nonempty = 0
    with_s = 0
    with_d = 0
    if "cards" not in _tables(cur):
        return {
            "cards_with_nonempty_data": 0,
            "card_data_keys": {},
            "cards_with_fsrs_stability": 0,
            "cards_with_fsrs_difficulty": 0,
        }
    for (raw,) in cur.execute(
        "select data from cards where data is not null and data != ''"
    ):
        if not isinstance(raw, (str, bytes)):
            continue
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(parsed, dict) or not parsed:
            continue
        nonempty += 1
        key_counts.update(parsed.keys())
        if parsed.get("s") is not None:
            with_s += 1
        if parsed.get("d") is not None:
            with_d += 1
    return {
        "cards_with_nonempty_data": nonempty,
        "card_data_keys": dict(key_counts.most_common()),
        "cards_with_fsrs_stability": with_s,
        "cards_with_fsrs_difficulty": with_d,
    }


def _revlog_summary(
    cur: sqlite3.Cursor, windows: Mapping[str, str | None]
) -> dict[str, object]:
    total = cur.execute("select count(*) from revlog").fetchone()[0]
    distinct_cards = cur.execute(
        "select count(distinct cid) from revlog"
    ).fetchone()[0]
    min_id, max_id = cur.execute(
        "select min(id), max(id) from revlog"
    ).fetchone()
    by_type = {
        TYPE_NAMES.get(int(kind), str(kind)): count
        for kind, count in cur.execute(
            "select type, count(*) from revlog group by type order by type"
        )
    }
    by_ease = {
        RATING_NAMES.get(int(ease), str(ease)): count
        for ease, count in cur.execute(
            "select ease, count(*) from revlog group by ease order by ease"
        )
    }
    by_year = [
        {"year": year, "type": TYPE_NAMES.get(int(kind), str(kind)), "count": count}
        for year, kind, count in cur.execute(
            """
            select strftime('%Y', id/1000, 'unixepoch') as year, type, count(*)
            from revlog group by year, type order by year, type
            """
        )
    ]
    excluded = {
        TYPE_NAMES[3]: by_type.get(TYPE_NAMES[3], 0),
        TYPE_NAMES[4]: by_type.get(TYPE_NAMES[4], 0),
    }
    window_report: dict[str, object] = {}
    for label, start in windows.items():
        cutoff = _cutoff_ms(start)
        if cutoff is None:
            rows = cur.execute(
                "select type, count(*) from revlog where type in (0,1,2) "
                "group by type"
            ).fetchall()
            cards = cur.execute(
                "select count(distinct cid) from revlog where type in (0,1,2)"
            ).fetchone()[0]
        else:
            rows = cur.execute(
                "select type, count(*) from revlog "
                "where type in (0,1,2) and id >= ? group by type",
                (cutoff,),
            ).fetchall()
            cards = cur.execute(
                "select count(distinct cid) from revlog "
                "where type in (0,1,2) and id >= ?",
                (cutoff,),
            ).fetchone()[0]
        window_report[label] = {
            "total_usable": sum(count for _, count in rows),
            "by_type": {
                TYPE_NAMES.get(int(kind), str(kind)): count for kind, count in rows
            },
            "distinct_cards": cards,
        }
    duplicate_ids = total - cur.execute(
        "select count(distinct id) from revlog"
    ).fetchone()[0]
    unknown_types = cur.execute(
        "select count(*) from revlog where type is null or type not in (0,1,2,3,4)"
    ).fetchone()[0]
    return {
        "total_rows": total,
        "distinct_reviewed_cards": distinct_cards,
        "first_review_utc": _iso(min_id),
        "last_review_utc": _iso(max_id),
        "by_type": by_type,
        "by_rating": by_ease,
        "by_year_type": by_year,
        "excluded_rows": excluded,
        "duplicate_ids": duplicate_ids,
        "unknown_type_rows": unknown_types,
        "windows": window_report,
    }


def collect_coverage(
    collection: str | Path,
    *,
    windows: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """Return aggregate coverage for one Anki collection file.

    The file is opened read-only and immutably. ``windows`` maps a label to an
    inclusive ISO date start (or ``None`` for all history).
    """
    path = Path(collection)
    if not path.is_file():
        raise FileNotFoundError(f"collection not found: {path}")
    selected_windows = DEFAULT_WINDOWS if windows is None else windows
    con = _connect_ro(path)
    try:
        cur = con.cursor()
        tables = _tables(cur)
        if "revlog" not in tables:
            raise ValueError("not an Anki collection: revlog table is missing")
        card_count = (
            cur.execute("select count(*) from cards").fetchone()[0]
            if "cards" in tables
            else None
        )
        deck_config_count = (
            cur.execute("select count(*) from deck_config").fetchone()[0]
            if "deck_config" in tables
            else None
        )
        schema = None
        created = None
        if "col" in tables:
            row = cur.execute("select ver, crt from col limit 1").fetchone()
            if row is not None:
                schema = row[0]
                created = _iso(int(row[1]) * 1000 if row[1] else None)
        config: dict[str, object] = {}
        if "config" in tables:
            for key in CONFIG_KEYS:
                row = cur.execute(
                    "select val from config where key = ?", (key,)
                ).fetchone()
                if row is not None:
                    config[key] = _decode_config(row[0])
        report: dict[str, Any] = {
            "privacy": (
                "aggregate_only: no note text, card question/answer, tags, or "
                "deck names were read"
            ),
            "file": path.name,
            "sha256": _sha256(path),
            "size_bytes": path.stat().st_size,
            "schema_version": schema,
            "collection_created_utc": created,
            "cards_count": card_count,
            "deck_config_count": deck_config_count,
            "config": config,
            "card_state": _card_state_summary(cur),
            "revlog": _revlog_summary(cur, selected_windows),
        }
    finally:
        con.close()

    warnings: list[str] = []
    if config.get("fsrs") is True and str(config.get("schedVer")) != "3":
        warnings.append(
            "scheduler_mismatch: fsrs=true but schedVer is not 3; confirm the "
            "FSRS-era boundary before fitting"
        )
    if "fsrs" not in config:
        warnings.append("fsrs_config_missing: no global fsrs flag found")
    warnings.append(
        "fsrs_era_unknown: the collection does not record the date FSRS was enabled"
    )
    excluded = report["revlog"]["excluded_rows"]
    if excluded.get("cram") or excluded.get("rescheduled"):
        warnings.append(
            "excluded_non_scheduled_reviews: cram and rescheduled rows are not "
            "usable observations"
        )
    report["warnings"] = warnings
    return report


__all__ = ["DEFAULT_WINDOWS", "collect_coverage"]
