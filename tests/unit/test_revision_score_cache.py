"""The score cache is introspectable and the pool only receives misses."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

from fsrs_exam_optimizer.contracts.models import CardMemoryState
from fsrs_exam_optimizer.revision.scheduler import ScoreCache
from fsrs_exam_optimizer.revision.scoring import ParallelScoring
from tests.support import make_review_card

AT = datetime(2026, 11, 22, 4, tzinfo=UTC)
END = datetime(2026, 11, 29, 4, tzinfo=UTC)


def card(index: int) -> CardMemoryState:
    return make_review_card(f"00000000-0000-4000-8000-{index:012d}")


def test_cache_computes_once_and_exposes_membership() -> None:
    calls = 0

    def compute(value: CardMemoryState, at: datetime, end: datetime) -> float:
        nonlocal calls
        calls += 1
        return float(calls)

    cache = ScoreCache(compute, maxsize=10)
    first = card(1)

    assert (first, AT, END) not in cache
    assert cache(first, AT, END) == 1.0
    assert cache(first, AT, END) == 1.0
    assert calls == 1
    assert (first, AT, END) in cache
    assert len(cache) == 1


def test_cache_accepts_zero_and_negative_scores() -> None:
    cache = ScoreCache(lambda *_args: 0.0, maxsize=10)
    first = card(1)

    assert cache(first, AT, END) == 0.0
    assert (first, AT, END) in cache


def test_cache_evicts_when_full() -> None:
    cache = ScoreCache(lambda *_args: 1.0, maxsize=2)
    cache(card(1), AT, END)
    cache(card(2), AT, END)
    cache(card(3), AT, END)

    assert len(cache) == 2
    assert (card(1), AT, END) not in cache


def test_parallel_scoring_never_starts_a_pool_when_every_card_is_cached() -> None:
    cache = ScoreCache(lambda _card, _at, _end: 0.5, maxsize=100)
    cards = [card(index) for index in range(1, 5)]
    for item in cards:
        cache(item, AT, END)
    scheduler = SimpleNamespace(score=cache)

    scorer = ParallelScoring(scheduler, workers=4)  # type: ignore[arg-type]
    values = list(scorer.score(cards, AT, END))

    assert values == [0.5, 0.5, 0.5, 0.5]
    assert scorer.pool is None
