"""Optional process-parallel adaptive card scoring.

Serial scoring is the default. A service must run a simulation in a background
job before raising ``workers``: spawning a pool inside a request handler
multiplies processes and duplicates the card snapshot.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from itertools import chain
from multiprocessing import get_context
from types import SimpleNamespace
from typing import Any

from ..adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from ..contracts.models import CardMemoryState
from ..ports.grades import GradeModel
from .scheduler import AdaptiveScheduler

_SCORE_BATCH_THRESHOLD = 256
_WORKER: AdaptiveScheduler | None = None


def _initialize(
    presets: dict[str, Any],
    exam_at: object,
    time_zone: str,
    day_start_hour: int,
    subject_id: str,
    grades: GradeModel,
    seconds: float,
) -> None:
    global _WORKER
    calendar = FsrsCalendar(time_zone, day_start_hour)
    _WORKER = AdaptiveScheduler(
        SimpleNamespace(presets=presets, cards=()),  # type: ignore[arg-type]
        SimpleNamespace(exam_at=exam_at),  # type: ignore[arg-type]
        FsrsMemoryModel(calendar, subject_id),
        grades,
        {},
        int(seconds),
    )


def _score_batch(job: tuple[Sequence[CardMemoryState], object, object]) -> tuple[float, ...]:
    cards, at, end = job
    if _WORKER is None:  # pragma: no cover - initializer always runs
        raise RuntimeError("scoring worker was not initialized")
    return tuple(_WORKER.score_many(cards, at, end))  # type: ignore[arg-type]


class ParallelScoring:
    """Install a process-pool batch scorer on one scheduler for the block's life."""

    def __init__(self, scheduler: AdaptiveScheduler, workers: int) -> None:
        if type(workers) is not int or workers < 1:
            raise ValueError("worker count must be a positive integer")
        self.scheduler = scheduler
        self.workers = workers
        self.pool: ProcessPoolExecutor | None = None

    def __enter__(self) -> ParallelScoring:
        self.scheduler.batch_scorer = self.score
        return self

    def __exit__(self, *_: object) -> None:
        self.scheduler.batch_scorer = None
        if self.pool is not None:
            self.pool.shutdown(cancel_futures=True)

    def score(
        self,
        cards: Sequence[CardMemoryState],
        at: datetime,
        end: datetime,
    ) -> Iterable[float]:
        """Score only the cache misses; the parent cache keeps reused work local.

        A plan search re-scores the same card at the same instant under many
        candidate policies. Dispatching every card would recompute those hits in
        worker processes, which is why an uncached pool can be slower than the
        serial path it replaces.
        """
        scheduler = self.scheduler
        cache = scheduler.score
        keys = [(card, at, end) for card in cards]
        missing = [key for key in keys if key not in cache]
        if missing and len(missing) >= _SCORE_BATCH_THRESHOLD:
            if self.pool is None:
                self.pool = ProcessPoolExecutor(
                    self.workers,
                    mp_context=get_context("spawn"),
                    initializer=_initialize,
                    initargs=(
                        dict(scheduler.snapshot.presets),
                        scheduler.scenario.exam_at,
                        scheduler.scenario.time_zone,
                        scheduler.scenario.day_start_hour,
                        scheduler.snapshot.subject_id,
                        scheduler.grades,
                        scheduler.duration.total_seconds(),
                    ),
                )
            pending = [key[0] for key in missing]
            size = (len(pending) + self.workers - 1) // self.workers
            jobs = (
                (pending[i : i + size], at, end)
                for i in range(0, len(pending), size)
            )
            for key, value in zip(
                missing, chain.from_iterable(self.pool.map(_score_batch, jobs)), strict=True
            ):
                cache[key] = value
        return (cache(card, when, until) for card, when, until in keys)
