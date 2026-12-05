"""Relative cost and ordering probe for follow-up branching.

Not part of CI and not a production latency benchmark. It uses synthetic cards to
compare depths on the same machine and reports call counts plus wall-clock medians.
"""

from __future__ import annotations

import json
import time
from dataclasses import replace
from datetime import timedelta
from functools import partial
from statistics import median
from unittest.mock import Mock
from uuid import UUID

from revision_planner import (
    CardMemoryState,
    CardState,
    MemorySnapshot,
    Options,
    Rating,
    RevisionPlanner,
)
from revision_planner._tests.fixtures import fixture
from revision_planner.fsrs_adapter import FsrsCalendar, FsrsMemoryModel, default_fsrs6_preset
from revision_planner.grade_model import ProfileGradeModel
from revision_planner.scheduler import AdaptiveScheduler

REPEATS = 7
MULTI_PRESET = str(UUID(int=92))


class AgainHeavy:
    model_id = "bench-again-heavy"
    model_version = "1"

    def probabilities(self, card, at, preset, memory_model, previous_rating=None):
        if card.state is CardState.NEW:
            return {Rating.AGAIN: .4, Rating.HARD: .2, Rating.GOOD: .3, Rating.EASY: .1}
        if card.state is CardState.REVIEW:
            recall = memory_model.retrievability(card, at, preset)
            return {
                Rating.AGAIN: 1.0 - recall,
                Rating.HARD: recall * .2,
                Rating.GOOD: recall * .5,
                Rating.EASY: recall * .3,
            }
        return {Rating.AGAIN: .5, Rating.HARD: .25, Rating.GOOD: .2, Rating.EASY: .05}


def build_cards(preset_id, start, multi=False):
    base = dict(
        created_at=start - timedelta(days=30),
        stability=8.0,
        difficulty=5.0,
        last_review_at=start - timedelta(days=6),
        due_at=start,
        reps=3,
        user_priority=1,
    )

    def card(number, state, **extra):
        return CardMemoryState(str(UUID(int=number)), preset_id, state, **base, **extra)

    cards = {
        "new": CardMemoryState(
            str(UUID(int=1)), preset_id, CardState.NEW, start, step=0, user_priority=1
        ),
        "review": card(2, CardState.REVIEW),
        "learning1": card(3, CardState.LEARNING, step=0, last_rating=Rating.AGAIN),
        "learning2": card(4, CardState.LEARNING, step=1, last_rating=Rating.GOOD),
        "relearning": card(5, CardState.RELEARNING, step=0, last_rating=Rating.AGAIN),
    }
    if multi:
        cards["learning3"] = card(6, CardState.LEARNING, step=2, last_rating=Rating.GOOD)
        cards["relearning2"] = card(7, CardState.RELEARNING, step=1, last_rating=Rating.GOOD)
    return cards


def setups():
    scenario = fixture()[1]
    start = scenario.plan_start_at
    default_snapshot = fixture()[0]
    default_preset = default_snapshot.presets[str(UUID(int=90))]
    default_cards = build_cards(default_preset.preset_id, start)
    multi_preset = default_fsrs6_preset(
        MULTI_PRESET,
        desired_retention=0.9,
        learning_steps_seconds=(60, 600, 1800),
        relearning_steps_seconds=(60, 600),
    )
    multi_cards = build_cards(multi_preset.preset_id, start, multi=True)
    multi_snapshot = MemorySnapshot(
        "branch-multi", str(UUID(int=93)), start, tuple(multi_cards.values()),
        {multi_preset.preset_id: multi_preset},
    )
    return [
        ("default", replace(default_snapshot, cards=tuple(default_cards.values())),
         default_cards),
        ("multi", multi_snapshot, multi_cards),
    ], scenario, start


def scheduler_for(snapshot, scenario, cards, grades, depth):
    calendar = FsrsCalendar(scenario.time_zone, scenario.day_start_hour)
    memory = FsrsMemoryModel(calendar, snapshot.subject_id)
    return AdaptiveScheduler(
        snapshot, scenario, memory, grades, {key: 1 for key in cards},
        12, calendar=calendar, follow_up_depth=depth,
    )


def counted_score(scheduler, card, at, end):
    memory = Mock(wraps=scheduler.memory)
    scheduler.memory = memory
    scheduler._score(card, at, end)
    return {
        name: getattr(memory, name).call_count
        for name in ("preview", "review", "retrievability", "review_retrievability")
    }


def timed(call):
    started = time.perf_counter()
    call()
    return (time.perf_counter() - started) * 1000


def inversions(left, right):
    pairs = total = 0
    for i in range(len(left)):
        for j in range(i + 1, len(left)):
            first = left[i] - left[j]
            second = right[i] - right[j]
            if first == 0.0 and second == 0.0:
                continue
            total += 1
            if (first > 0) != (second > 0):
                pairs += 1
    return pairs / total if total else 0.0


def top_overlap(left, right, size=10):
    size = min(size, len(left))
    order_left = {index for index in sorted(range(len(left)), key=left.__getitem__, reverse=True)[:size]}
    order_right = {index for index in sorted(range(len(right)), key=right.__getitem__, reverse=True)[:size]}
    return len(order_left & order_right) / size if size else 1.0


def main():
    setup_rows, scenario, start = setups()
    end = start + timedelta(hours=4)
    rows = []
    for setup_name, snapshot, cards in setup_rows:
        for grader_name, grades in (("profile", ProfileGradeModel()), ("again", AgainHeavy())):
            for depth in range(3):
                for name, card in cards.items():
                    scheduler = scheduler_for(snapshot, scenario, cards, grades, depth)
                    timed_score = partial(scheduler._score, card, start, end)
                    cold = median(timed(timed_score) for _ in range(REPEATS))
                    scheduler = scheduler_for(snapshot, scenario, cards, grades, depth)
                    scheduler._score(card, start, end)
                    timed_score = partial(scheduler._score, card, start, end)
                    warm = median(timed(timed_score) for _ in range(REPEATS))
                    rows.append({
                        "setup": setup_name,
                        "grades": grader_name,
                        "depth": depth,
                        "card": name,
                        "gain": scheduler._score(card, start, end),
                        "cold_ms": round(cold, 4),
                        "warm_ms": round(warm, 4),
                        "calls": counted_score(scheduler, card, start, end),
                    })

    print(f"{'setup':8} {'grades':7} {'depth':5} {'card':11} {'gain':10} "
          f"{'cold_ms':8} {'warm_ms':8} preview review")
    for row in rows:
        print(f"{row['setup']:8} {row['grades']:7} {row['depth']:<5} {row['card']:11} "
              f"{row['gain']:10.6f} {row['cold_ms']:8.4f} {row['warm_ms']:8.4f} "
              f"{row['calls']['preview']:7} {row['calls']['review']:6}")

    snapshot, cards = setup_rows[0][1], setup_rows[0][2]
    pool = list(cards.values())
    ranked = {}
    for depth in (0, 1, 2):
        scheduler = scheduler_for(snapshot, scenario, cards, ProfileGradeModel(), depth)
        ranked[depth] = [scheduler._score(card, start, end) for card in pool]
    ordering = {
        "inversion_0_1": inversions(ranked[0], ranked[1]),
        "inversion_1_2": inversions(ranked[1], ranked[2]),
        "top10_overlap_1_2": top_overlap(ranked[1], ranked[2]),
        "sign_flips_0_1": sum((a > 0) != (b > 0)
                              for a, b in zip(ranked[0], ranked[1], strict=True)),
        "sign_flips_1_2": sum((a > 0) != (b > 0)
                              for a, b in zip(ranked[1], ranked[2], strict=True)),
    }

    plans = {}
    for depth in (0, 1, 2):
        planner = RevisionPlanner(
            snapshot, scenario, Options("protect_a", .85, follow_up_depth=depth)
        )
        forecast = planner.plan().adaptive.forecasts[0]
        plans[depth] = {
            "attempts": forecast.attempts,
            "recalls": forecast.recalls,
        }

    print(json.dumps({"ordering": ordering, "plans": plans}, indent=2))


if __name__ == "__main__":
    main()
