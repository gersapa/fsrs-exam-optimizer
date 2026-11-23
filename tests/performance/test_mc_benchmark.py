"""Monte Carlo Policy D scale smoke."""

from __future__ import annotations

import time
from datetime import timedelta
from uuid import UUID

import pytest

from fsrs_exam_optimizer import OptimizerOptions, optimize_schedule
from tests.support import PLAN_START, make_review_card, make_scenario, make_snapshot

CARD_COUNT = 1_000


@pytest.mark.slow
def test_monte_carlo_1k_smoke() -> None:
    cards = tuple(
        make_review_card(
            str(UUID(int=index + 1)),
            stability=2.0,
            difficulty=5.0,
            last_review_at=PLAN_START - timedelta(days=20),
            due_at=PLAN_START + timedelta(days=20),
        )
        for index in range(CARD_COUNT)
    )
    snapshot = make_snapshot(cards)
    scenario = make_scenario(
        daily_attempt_cap=50,
        total_attempt_cap=200,
        optimizer=OptimizerOptions(
            search_rollouts=1,
            evaluation_rollouts=1,
            search_seed=3,
            evaluation_seed=4,
        ),
    )
    started = time.perf_counter()
    result = optimize_schedule(snapshot, scenario, optimizer="monte_carlo")
    elapsed = time.perf_counter() - started
    assert result.engine_id == "monte_carlo_v1"
    assert result.predictions.estimate_kind == "monte_carlo"
    assert elapsed < 60.0
