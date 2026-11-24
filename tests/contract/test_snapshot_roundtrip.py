"""Snapshot contract round-trip: canonical JSON, validation, and examples."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fsrs_exam_optimizer import (
    SCHEMA_VERSION,
    CardState,
    InvalidMemorySnapshot,
    MemorySnapshot,
)
from tests.support import (
    SUBJECT_ID,
    make_learning_card,
    make_new_card,
    make_review_card,
    make_snapshot,
)

EXAMPLE = Path(__file__).resolve().parents[2] / "docs" / "contracts" / "examples" / "snapshot.json"
EXAMPLE_FINGERPRINT = "bb41064ff60115c5db0a00c445cb3f119e9f370a16860cb0dd0575aa7f9bc7c1"


def _snapshot() -> MemorySnapshot:
    return make_snapshot(
        (
            make_review_card(SUBJECT_ID, deck_id="deck-a", tags=("exam",)),
            make_learning_card("44444444-4444-4444-8444-444444444444"),
            make_new_card("55555555-5555-4555-8555-555555555555"),
        )
    )


def test_snapshot_json_round_trip_is_lossless() -> None:
    snapshot = _snapshot()
    payload = snapshot.to_dict()
    encoded = json.dumps(payload)
    restored = MemorySnapshot.from_dict(json.loads(encoded))
    assert restored == snapshot
    assert restored.fingerprint() == snapshot.fingerprint()
    assert restored.to_dict() == payload
    assert restored.schema_version == SCHEMA_VERSION


def test_round_trip_preserves_state_and_preset_details() -> None:
    snapshot = _snapshot()
    restored = MemorySnapshot.from_dict(snapshot.to_dict())
    by_id = {card.card_id: card for card in restored.cards}
    assert by_id[SUBJECT_ID].state is CardState.REVIEW
    assert by_id["44444444-4444-4444-8444-444444444444"].state is CardState.LEARNING
    assert by_id["55555555-5555-4555-8555-555555555555"].state is CardState.NEW
    preset = next(iter(restored.presets.values()))
    assert preset.parameter_hash == next(iter(snapshot.presets.values())).parameter_hash


def test_absent_last_rating_is_omitted_and_preserves_the_fingerprint() -> None:
    snapshot = _snapshot()
    payload = snapshot.to_dict()
    cards = payload["cards"]
    assert isinstance(cards, list)
    assert all("last_rating" not in card for card in cards)
    assert snapshot.fingerprint() == _snapshot().fingerprint()


def test_last_rating_round_trips_and_changes_the_fingerprint() -> None:
    from fsrs_exam_optimizer import Rating

    card = make_learning_card(
        "44444444-4444-4444-8444-444444444444", last_rating=Rating.GOOD
    )
    snapshot = make_snapshot((card,))
    payload = snapshot.to_dict()
    cards = payload["cards"]
    assert isinstance(cards, list)
    assert cards[0]["last_rating"] == "GOOD"

    restored = MemorySnapshot.from_dict(payload)
    assert restored == snapshot
    assert restored.cards[0].last_rating is Rating.GOOD
    assert restored.fingerprint() == snapshot.fingerprint()
    assert restored.fingerprint() != make_snapshot(
        (make_learning_card("44444444-4444-4444-8444-444444444444"),)
    ).fingerprint()


def test_payload_is_independent_of_the_snapshot() -> None:
    snapshot = _snapshot()
    payload = snapshot.to_dict()
    cards = payload["cards"]
    assert isinstance(cards, list)
    cards.clear()
    assert len(snapshot.cards) == 3
    assert snapshot.to_dict()["cards"]


def test_unknown_top_level_keys_are_ignored() -> None:
    payload = _snapshot().to_dict()
    payload["future_field"] = {"additive": True}
    restored = MemorySnapshot.from_dict(payload)
    assert restored.fingerprint() == _snapshot().fingerprint()


def test_unsupported_schema_version_is_rejected() -> None:
    payload = _snapshot().to_dict()
    payload["schema_version"] = "99.0.0"
    with pytest.raises(InvalidMemorySnapshot, match="schema_version"):
        MemorySnapshot.from_dict(payload)


@pytest.mark.parametrize("field", ["snapshot_id", "subject_id", "created_at", "cards", "presets"])
def test_required_fields_are_enforced(field: str) -> None:
    payload = _snapshot().to_dict()
    del payload[field]
    with pytest.raises(InvalidMemorySnapshot):
        MemorySnapshot.from_dict(payload)


def test_unknown_state_is_rejected() -> None:
    payload = _snapshot().to_dict()
    cards = payload["cards"]
    assert isinstance(cards, list)
    first = cards[0]
    assert isinstance(first, dict)
    first["state"] = "SUSPENDED"
    with pytest.raises(InvalidMemorySnapshot, match="unknown card state"):
        MemorySnapshot.from_dict(payload)


def test_naive_timestamp_is_rejected() -> None:
    payload = _snapshot().to_dict()
    payload["created_at"] = "2026-11-22T16:00:00"
    with pytest.raises(InvalidMemorySnapshot):
        MemorySnapshot.from_dict(payload)


def test_duplicate_preset_entries_are_rejected() -> None:
    payload = _snapshot().to_dict()
    presets = payload["presets"]
    assert isinstance(presets, list)
    presets.append(presets[0])
    with pytest.raises(InvalidMemorySnapshot, match="duplicate preset_id"):
        MemorySnapshot.from_dict(payload)


def test_documented_example_round_trips_exactly() -> None:
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    snapshot = MemorySnapshot.from_dict(payload)
    assert snapshot.schema_version == SCHEMA_VERSION
    assert snapshot.to_dict() == payload
    assert snapshot.fingerprint() == EXAMPLE_FINGERPRINT
    assert len(snapshot.cards) == 4
    assert sum(1 for card in snapshot.cards if card.suspended) == 1
