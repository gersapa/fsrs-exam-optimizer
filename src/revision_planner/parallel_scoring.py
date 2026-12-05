"""Persistent process workers for independent adaptive card scoring."""

from collections import OrderedDict
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, timedelta
from itertools import chain
from multiprocessing import get_context
from threading import Lock
from types import SimpleNamespace

from .fsrs_adapter import FsrsCalendar, FsrsMemoryModel
from .grade_model import ProfileGradeModel
from .models import CardState
from .scheduler import AdaptiveScheduler, unseen_score_key

_MIN_PARALLEL_BATCH = 256
_SCORE_CACHE_SIZE = 200_000


class ScoreCache:
    """Bounded scores for one snapshot and scoring configuration."""

    def __init__(self):
        self.entries = OrderedDict()
        self.lock = Lock()


def _initialize(presets, exam_at, time_zone, day_start_hour, subject_id, grades, seconds,
                follow_up_depth):
    global _worker
    calendar = FsrsCalendar(time_zone, day_start_hour)
    _worker = AdaptiveScheduler(
        SimpleNamespace(presets=presets, cards=()), SimpleNamespace(exam_at=exam_at),
        FsrsMemoryModel(calendar, subject_id), grades, {}, seconds,
        follow_up_depth=follow_up_depth,
    )


def _score_batch(job):
    cards, at, end = job
    return tuple(_worker._score(card, at, end) for card in cards)


class ParallelScoring:
    def __init__(self, scheduler, workers, *, group_unseen=False, cache=None,
                 time_independent_grades=False):
        self.scheduler = scheduler
        self.workers = workers
        self.group_unseen = group_unseen
        self.pool = None
        self._cache = ScoreCache() if cache is None else cache
        self._scores = self._cache.entries
        self._reuse_review_day = (
            getattr(scheduler, "uses_native_memory", False)
            and getattr(scheduler, "follow_up_depth", 0) == 0
            and (type(scheduler.grades) is ProfileGradeModel or time_independent_grades)
        )

    def __enter__(self):
        self.scheduler.batch_scorer = self.score
        return self

    def __exit__(self, *_):
        self.scheduler.batch_scorer = None
        if self.pool is not None:
            self.pool.shutdown(cancel_futures=True)
            self.pool = None

    def _review_day_windows(self, at, end):
        if not self._reuse_review_day or at.tzinfo is not UTC:
            return {}
        scheduler = self.scheduler
        calendar = scheduler.memory.calendar
        day = calendar.study_day(at)
        boundary = calendar.day_start(day + timedelta(days=1))
        windows = {}
        for preset_id, preset in scheduler.snapshot.presets.items():
            steps = preset.relearning_steps_seconds
            if len(steps) > 1:
                continue
            delay = max(scheduler.duration, timedelta(seconds=steps[0] if steps else 0))
            finish = at + delay + scheduler.duration
            # A REVIEW preview depends on study days. Its only possible follow-up
            # must also finish within the session and the same FSRS study day.
            if (delay < timedelta(days=1) and finish <= end and finish < boundary
                    and calendar.study_day(at + delay) == day):
                windows[preset_id] = ("review-day", day)
        return windows

    def score(self, cards, at, end):
        # Snapshot the batch results separately so a batch larger than the cache
        # can evict old entries without changing its output or rescoring them.
        scores = []
        missing = {}
        window = (at.isoformat(), end.isoformat())
        depth = getattr(self.scheduler, "follow_up_depth", 0)
        day_windows = self._review_day_windows(at, end)
        with self._cache.lock:
            for card in cards:
                identity = (unseen_score_key(card)
                            if self.group_unseen and card.state is CardState.NEW else card)
                key = (depth, identity, day_windows.get(card.preset_id, window)
                       if day_windows and card.state is CardState.REVIEW else window)
                gain = self._scores.get(key)
                if gain is None:
                    entry = missing.get(key)
                    if entry is None:
                        entry = missing[key] = (card, [])
                    entry[1].append(len(scores))
                else:
                    self._scores.move_to_end(key)
                scores.append(gain)

        if missing:
            pending = [card for card, _ in missing.values()]
            gains = tuple(self._score_missing(pending, at, end))
            with self._cache.lock:
                for (key, (_, positions)), gain in zip(missing.items(), gains, strict=True):
                    self._scores[key] = gain
                    self._scores.move_to_end(key)
                    if len(self._scores) > _SCORE_CACHE_SIZE:
                        self._scores.popitem(last=False)
                    for index in positions:
                        scores[index] = gain
        return scores

    def _score_missing(self, cards, at, end):
        scheduler = self.scheduler
        if self.workers == 1 or len(cards) < _MIN_PARALLEL_BATCH:
            return (scheduler._score(card, at, end) for card in cards)
        if self.pool is None:
            self.pool = ProcessPoolExecutor(
                self.workers, mp_context=get_context("spawn"), initializer=_initialize,
                initargs=(dict(scheduler.snapshot.presets), scheduler.scenario.exam_at,
                          scheduler.scenario.time_zone, scheduler.scenario.day_start_hour,
                          scheduler.snapshot.subject_id, scheduler.grades,
                          scheduler.duration.total_seconds(),
                          getattr(scheduler, "follow_up_depth", 0)),
            )
        size = (len(cards) + self.workers - 1) // self.workers
        jobs = ((cards[i:i + size], at, end) for i in range(0, len(cards), size))
        return chain.from_iterable(self.pool.map(_score_batch, jobs))
