"""Policy port: the action proposer driven by the event simulator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class PolicyContext:
    """What a policy may consider at one decision instant.

    ``remaining_*`` is ``None`` when the corresponding cap is absent.
    """

    now: datetime
    study_day: date
    eligible_card_ids: tuple[str, ...]
    remaining_today: int | None
    remaining_total: int | None


class Policy(Protocol):
    """Choose the next card to review, or ``None`` to stop for now."""

    policy_id: str

    def choose(self, context: PolicyContext) -> str | None:
        """Return an eligible card id or ``None``."""
