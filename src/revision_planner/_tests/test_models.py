"""Card state validation for the tier input and snapshot contract."""

import unittest
from datetime import UTC, datetime
from uuid import UUID

from revision_planner import CardMemoryState, CardState
from revision_planner.errors import InvalidMemorySnapshot


def card(**overrides):
    values = {
        "card_id": str(UUID(int=1)),
        "preset_id": str(UUID(int=2)),
        "state": CardState.NEW,
        "created_at": datetime(2026, 10, 1, 4, tzinfo=UTC),
        "step": 0,
    }
    values.update(overrides)
    return CardMemoryState(**values)


class UserPriorityTests(unittest.TestCase):
    def test_accepts_tier_input_and_none(self):
        self.assertIsNone(card().user_priority)
        for tier in (1, 2, 3):
            self.assertEqual(card(user_priority=tier).user_priority, tier)

    def test_rejects_values_outside_the_tier_range(self):
        for tier in (0, 4, 5, -1):
            with self.subTest(tier=tier), self.assertRaises(InvalidMemorySnapshot):
                card(user_priority=tier)
