"""No-extra-review projection: freeze the present states until the exam.

This is ``NO_EXTRA_REVIEWS`` from ADR-0011. It does not assume that due cards
are reviewed; it is the ``sum of terminal R`` baseline.
"""

from __future__ import annotations

import json
from hashlib import sha256

from ..contracts.models import (
    BaselineForecast,
    CardState,
    ExamScenario,
    MemorySnapshot,
    ScheduleStatus,
)
from ..domain import (
    EXAM_TIME_DISCLOSURE,
    FUZZ_DISCLOSURE,
    card_weight,
    eligible_cards,
    terminal_recall,
)
from ..ports.memory import MemoryModel
from ..version import __version__

EVALUATOR_ID = "no_extra_reviews_v1"

WARNINGS = (
    "no_extra_reviews: present states are frozen until the exam; due cards are "
    "not assumed to be reviewed.",
    "terminal_recall: NEW cards contribute 0.0 and are reported as unlearned "
    "(ADR-0026); they are never given a fabricated recall estimate.",
    "terminal_recall: REVIEW uses the RSD primitive; LEARNING/RELEARNING use "
    "the engine retrievability from their simulated S/D.",
    FUZZ_DISCLOSURE,
    EXAM_TIME_DISCLOSURE,
)


def evaluate_no_extra_reviews(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    memory_model: MemoryModel,
) -> BaselineForecast:
    """Project every card in scope to ``scenario.exam_at`` with no reviews."""
    cards = eligible_cards(snapshot, scenario)
    per_card: dict[str, float] = {}
    counts: dict[str, int] = {}
    weighted = 0.0
    unweighted = 0.0
    for card in cards:
        preset = snapshot.presets[card.preset_id]
        value = terminal_recall(card, scenario.exam_at, preset, memory_model)
        per_card[card.card_id] = value
        unweighted += value
        weighted += value * card_weight(card, scenario)
        counts[card.state.name] = counts.get(card.state.name, 0) + 1
    eligible = len(cards)
    parameter_hashes = tuple(
        (preset_id, preset.parameter_hash)
        for preset_id, preset in sorted(snapshot.presets.items())
    )
    return BaselineForecast(
        run_id=_run_id(snapshot, scenario, memory_model),
        scenario_id=scenario.scenario_id,
        snapshot_id=snapshot.snapshot_id,
        snapshot_fingerprint=snapshot.fingerprint(),
        source_fingerprint=snapshot.source_fingerprint,
        exam_at=scenario.exam_at,
        status=ScheduleStatus.FEASIBLE,
        baseline="no_extra_reviews",
        denominator="all_eligible_cards",
        engine_id=EVALUATOR_ID,
        engine_version=__version__,
        memory_model_id=memory_model.engine_id,
        memory_model_version=memory_model.engine_version,
        parameter_hashes=parameter_hashes,
        weighted_recall=weighted,
        unweighted_recall=unweighted,
        mean_terminal_recall=(unweighted / eligible if eligible else 0.0),
        eligible_cards=eligible,
        unlearned_cards=counts.get(CardState.NEW.name, 0),
        per_card_recall=per_card,
        counts_by_state=counts,
        warnings=WARNINGS,
    )


def _run_id(
    snapshot: MemorySnapshot,
    scenario: ExamScenario,
    memory_model: MemoryModel,
) -> str:
    payload = json.dumps(
        {
            "baseline": "no_extra_reviews",
            "snapshot": snapshot.fingerprint(),
            "scenario": scenario.to_dict(),
            "engine": [EVALUATOR_ID, __version__],
            "memory": [memory_model.engine_id, memory_model.engine_version],
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return "baseline-" + sha256(payload.encode("utf-8")).hexdigest()[:16]
