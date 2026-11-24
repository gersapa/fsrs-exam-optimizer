"""Map an Anki collection's revlog to external ReviewObservation rows (ANKI-01).

Only scheduled review rows (types 0/1/2 and ratings 1–4) are used. State and
learning-step values are inferred from the revlog sequence; Anki does not store
per-review FSRS S/D, so those fields remain ``None``. This is an external
behavior corpus, never an FSRS transition calibration.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

from fsrs_exam_optimizer import (
    CardState,
    Rating,
    ReviewObservation,
    sort_observations,
)
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar

_USABLE_TYPES = {0, 1, 2}
_TYPE_STATE = {
    0: CardState.LEARNING,
    1: CardState.REVIEW,
    2: CardState.RELEARNING,
}


def _state_for_first(typ: int) -> CardState:
    if typ == 0:
        return CardState.NEW
    return _TYPE_STATE[typ]


def _state_after(typ: int, next_type: int | None) -> CardState:
    return _TYPE_STATE[next_type if next_type is not None else typ]


def _step_after(step: int, typ: int, next_type: int | None) -> int | None:
    if typ == 1:
        return None
    if next_type is None:
        return step
    if next_type == 1:
        return None
    if next_type == typ:
        return step + 1
    return 0


def _since_ms(since: str | None) -> int | None:
    if since is None:
        return None
    start = datetime.fromisoformat(since).replace(tzinfo=UTC)
    return int(start.timestamp() * 1000)


def extract_observations(
    collection: str | Path,
    *,
    since: str | None = None,
    timezone: str = "UTC",
    day_start_hour: int = 4,
) -> tuple[ReviewObservation, ...]:
    """Return canonical external observations for usable Anki reviews."""
    path = Path(collection)
    if not path.is_file():
        raise FileNotFoundError(f"collection not found: {path}")
    if not 0 <= day_start_hour <= 23:
        raise ValueError("day_start_hour must be between 0 and 23")
    calendar = FsrsCalendar(timezone, day_start_hour)
    cutoff = _since_ms(since)
    query = (
        "select id, cid, ease, ivl, time, type from revlog "
        "where type in (0,1,2) and ease in (1,2,3,4)"
    )
    params: tuple[object, ...] = ()
    if cutoff is not None:
        query += " and id >= ?"
        params = (cutoff,)
    query += " order by cid, id"

    con = sqlite3.connect(
        f"file:{path.as_posix()}?mode=ro&immutable=1", uri=True
    )
    try:
        rows = con.execute(query, params).fetchall()
    finally:
        con.close()

    observations: list[ReviewObservation] = []
    index = 0
    while index < len(rows):
        cid = rows[index][1]
        group: list[tuple] = []
        while index < len(rows) and rows[index][1] == cid:
            group.append(rows[index])
            index += 1
        previous_time: datetime | None = None
        previous_type: int | None = None
        step = 0
        for position, (log_id, _cid, ease, ivl, duration, typ) in enumerate(group):
            review_time = datetime.fromtimestamp(log_id / 1000, tz=UTC)
            next_type = group[position + 1][5] if position + 1 < len(group) else None
            study_day: date = calendar.study_day(review_time)
            if previous_time is None:
                state_before = _state_for_first(typ)
                step_before = 0 if typ in (0, 2) else None
                elapsed = 0
            else:
                state_before = _TYPE_STATE[typ]
                if typ == 1:
                    step_before = None
                elif previous_type == typ:
                    step_before = step + 1
                else:
                    step_before = 0
                elapsed = calendar.elapsed_study_days(previous_time, review_time)
            if typ in (0, 2):
                step = step_before or 0
            else:
                step = 0
            observations.append(
                ReviewObservation(
                    card_id=str(cid),
                    review_time=review_time,
                    study_day=study_day,
                    rating=Rating(int(ease)),
                    state_before=state_before,
                    state_after=_state_after(typ, next_type),
                    sequence=position,
                    log_id=str(log_id),
                    step_before=step_before,
                    step_after=_step_after(step, typ, next_type),
                    elapsed_study_days=elapsed,
                    elapsed_engine_days=elapsed,
                    scheduled_interval_days=(
                        int(ivl) if isinstance(ivl, int) and ivl > 0 else None
                    ),
                    scheduled_interval_seconds=(
                        int(ivl) * 86_400
                        if isinstance(ivl, int) and ivl > 0
                        else None
                    ),
                    duration_ms=(
                        int(duration)
                        if isinstance(duration, int) and duration >= 0
                        else None
                    ),
                    timezone=timezone,
                    day_start_hour=day_start_hour,
                    source_kind="anki_external",
                )
            )
            previous_time = review_time
            previous_type = typ
    return sort_observations(observations)


__all__ = ["extract_observations"]
