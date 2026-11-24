"""Tests for the labelled personalized-model sensitivity summary."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fsrs_exam_optimizer import (
    ALL_POLICIES,
    PolicyComparisonOptions,
    compare_policies,
)
from tests.support import SUBJECT_ID, make_review_card, make_scenario, make_snapshot

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from real_model_sensitivity import _comparison_summary  # noqa: E402


def test_summary_is_aggregate_only_and_label_ready() -> None:
    comparison = compare_policies(
        make_snapshot((make_review_card(SUBJECT_ID),)),
        make_scenario(),
        ALL_POLICIES,
        options=PolicyComparisonOptions(
            evaluation_rollouts=1,
            search_rollouts=1,
            search_seed=0,
            evaluation_seed=0,
        ),
    )
    summary = _comparison_summary(comparison)
    rendered = json.dumps(summary, sort_keys=True)

    assert summary["run_id"] == comparison.run_id
    assert summary["primary_comparison"] == "optimized_vs_regular"
    assert len(summary["policies"]) == 4
    assert set(summary["comparisons"]) == {
        "regular_vs_none",
        "supplemental_vs_regular",
        "optimized_vs_regular",
        "optimized_vs_none",
        "optimized_vs_supplemental",
    }
    assert "daily_schedule" not in rendered
    assert "per_card_recall" not in rendered
    assert "card_id" not in rendered
