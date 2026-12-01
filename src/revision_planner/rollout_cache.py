"""Bounded checkpoints for deterministic study-day prefixes in one search."""

from collections import OrderedDict
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DayResult:
    changes: dict
    outcome: tuple
    prefix: object = field(default_factory=object)


class RolloutCache:
    def __init__(self, max_days=128, max_changes=64_000):
        self.max_days = max_days
        self.max_changes = max_changes
        self.days = OrderedDict()
        self.changes = 0

    def get(self, key):
        result = self.days.get(key)
        if result is not None:
            self.days.move_to_end(key)
        return result

    def store(self, key, changes, outcome):
        while (len(self.days) >= self.max_days
               or self.changes + len(changes) > self.max_changes):
            _, previous = self.days.popitem(last=False)
            self.changes -= len(previous.changes)
        result = DayResult(changes, outcome)
        self.days[key] = result
        self.changes += len(changes)
        return result.prefix
