"""Export the app's read-only snapshot and scenario for a sensitivity run.

This helper must run with the application's Python environment because it uses
the app's read-only snapshot/scenario adapter (``fsrs_cards_api``). Put this
repository's ``src`` first on ``PYTHONPATH`` so the newer optimizer library is
used instead of the app's pinned installation.

It writes ``snapshot.json`` and ``scenario.json`` to a local output directory
(use the git-ignored ``local/`` tree). It never writes to the app database and
never selects note text, tags, deck names, emails, or password hashes.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from fsrs_cards_api.infrastructure.database.session import create_session_factory
from fsrs_cards_api.infrastructure.exam_optimizer.scenario import (
    ExamPlanRequest,
    build_exam_scenario,
)
from fsrs_cards_api.infrastructure.exam_optimizer.snapshot import (
    SnapshotScope,
    build_memory_snapshot,
    read_user_settings,
)
from fsrs_core.kernel.ids import UserId
from sqlalchemy import create_engine


def _read_only_url(database: Path) -> str:
    path = database.resolve().as_posix()
    return f"sqlite+pysqlite:///file:{path}?mode=ro&uri=true"


def _first_user_id(database: Path) -> str:
    connection = sqlite3.connect(
        f"file:{database.as_posix()}?mode=ro",
        uri=True,
    )
    try:
        row = connection.execute("select user_id from users limit 1").fetchone()
    finally:
        connection.close()
    if row is None:
        raise SystemExit("the app database has no user")
    return str(row[0])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--user-id", default=None)
    parser.add_argument("--exam-days", type=int, default=14)
    parser.add_argument("--daily-attempt-cap", type=int, default=500)
    args = parser.parse_args()

    if not args.database.is_file():
        raise SystemExit(f"database not found: {args.database}")
    if args.exam_days < 1:
        raise SystemExit("--exam-days must be at least 1")

    user_id = UserId(UUID(args.user_id or _first_user_id(args.database)))
    now = datetime.now(UTC).replace(microsecond=0)
    exam_at = now + timedelta(days=args.exam_days)

    engine = create_engine(_read_only_url(args.database))
    try:
        session_factory = create_session_factory(engine)
        settings = read_user_settings(session_factory, user_id)
        snapshot = build_memory_snapshot(
            session_factory,
            user_id,
            now=now,
            scope=SnapshotScope(),
        )
        scenario = build_exam_scenario(
            settings,
            ExamPlanRequest(
                scenario_id=f"real-sensitivity-{now.date().isoformat()}",
                exam_at=exam_at,
                plan_start_at=now,
                daily_attempt_cap=args.daily_attempt_cap,
                scope=SnapshotScope(),
                snapshot_id=snapshot.snapshot_id,
            ),
        )
    finally:
        engine.dispose()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = args.output_dir / "snapshot.json"
    scenario_path = args.output_dir / "scenario.json"
    snapshot_path.write_text(
        json.dumps(snapshot.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    scenario_path.write_text(
        json.dumps(scenario.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {snapshot_path} ({len(snapshot.cards)} cards)")
    print(f"wrote {scenario_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
