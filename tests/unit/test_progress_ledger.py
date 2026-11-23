"""Progress-ledger validation and serialization."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime

import pytest

from fsrs_exam_optimizer import InvalidScenario, ProgressLedger


def _ledger(**overrides: object) -> ProgressLedger:
    values: dict[str, object] = {
        "current_snapshot_fingerprint": "abc123",
        "completed_review_ids": ("review-2", "review-1"),
        "attempts_used_by_study_day": {date(2026, 11, 22): 2},
        "seconds_used_by_study_day": {date(2026, 11, 22): 12.5},
        "committed_new_cards_by_day": {date(2026, 11, 23): 1},
        "last_real_review_at": datetime(2026, 11, 22, 18, 0, tzinfo=UTC),
        "existing_plan_id": "plan-old",
    }
    values.update(overrides)
    return ProgressLedger(**values)  # type: ignore[arg-type]


def test_ledger_canonicalises_review_ids_and_serializes() -> None:
    ledger = _ledger()
    assert ledger.completed_review_ids == ("review-1", "review-2")
    payload = ledger.to_dict()
    assert payload["schema_version"] == "0.1.0"
    assert payload["completed_review_ids"] == ["review-1", "review-2"]
    assert payload["attempts_used_by_study_day"] == {"2026-11-22": 2}
    assert payload["last_real_review_at"] == "2026-11-22T18:00:00+00:00"
    json.dumps(payload)


def test_ledger_round_trips_through_json() -> None:
    ledger = _ledger()
    restored = ProgressLedger.from_dict(json.loads(json.dumps(ledger.to_dict())))
    assert restored.to_dict() == ledger.to_dict()
    assert restored.fingerprint() == ledger.fingerprint()
    assert restored.attempts_used_by_study_day[date(2026, 11, 22)] == 2


def test_ledger_round_trip_ignores_unknown_additive_keys() -> None:
    payload = _ledger().to_dict()
    payload["future_field"] = {"ignored": True}
    restored = ProgressLedger.from_dict(payload)
    assert restored.fingerprint() == _ledger().fingerprint()


@pytest.mark.parametrize(
    "payload",
    [
        {"schema_version": "9.9.9", "current_snapshot_fingerprint": "x"},
        {"current_snapshot_fingerprint": ""},
        {"current_snapshot_fingerprint": "x", "completed_review_ids": [1]},
        {"current_snapshot_fingerprint": "x", "completed_review_ids": "not-a-list"},
        {
            "current_snapshot_fingerprint": "x",
            "attempts_used_by_study_day": {"not-a-date": 1},
        },
        {
            "current_snapshot_fingerprint": "x",
            "attempts_used_by_study_day": {"2026-11-22": "2"},
        },
        {
            "current_snapshot_fingerprint": "x",
            "seconds_used_by_study_day": {"2026-11-22": "slow"},
        },
        {"current_snapshot_fingerprint": "x", "last_real_review_at": "yesterday"},
        {"current_snapshot_fingerprint": "x", "existing_plan_id": 3},
        "not-an-object",
    ],
)
def test_ledger_from_dict_rejects_invalid_payloads(payload: object) -> None:
    with pytest.raises(InvalidScenario):
        ProgressLedger.from_dict(payload)  # type: ignore[arg-type]


def test_ledger_fingerprint_is_order_insensitive_for_review_ids() -> None:
    first = _ledger(completed_review_ids=("a", "b"))
    second = _ledger(completed_review_ids=("b", "a"))
    assert first.fingerprint() == second.fingerprint()
    changed = _ledger(attempts_used_by_study_day={date(2026, 11, 22): 3})
    assert changed.fingerprint() != first.fingerprint()


@pytest.mark.parametrize(
    "overrides",
    [
        {"current_snapshot_fingerprint": " "},
        {"completed_review_ids": ("x", "x")},
        {"attempts_used_by_study_day": {date(2026, 11, 22): -1}},
        {"seconds_used_by_study_day": {date(2026, 11, 22): -0.5}},
        {"committed_new_cards_by_day": {date(2026, 11, 23): -1}},
        {
            "last_real_review_at": datetime(2026, 11, 22, 18, 0),
        },
        {
            "attempts_used_by_study_day": {
                datetime(2026, 11, 22, 18, 0, tzinfo=UTC): 1
            }
        },
    ],
)
def test_ledger_rejects_inconsistent_values(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidScenario):
        _ledger(**overrides)
