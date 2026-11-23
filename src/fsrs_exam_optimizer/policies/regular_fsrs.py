"""Regular FSRS policy: learning-first, due-first, backlog-draining.

This is the documented D1-A core subset (ADR-0029), not a byte-exact
reproduction of every application session mode:

- learning/relearning obligations are submitted first by the simulator;
- this policy selects cards whose due study day is today or earlier;
- no pre-due reviews, no NEW cards, no randomization, no per-preset limits;
- global scenario daily/total caps apply;
- order is learning/relearning, then earliest due, then card id;
- same-day due instants are treated as due at the study-day start.
"""

from __future__ import annotations

from datetime import date

from ..ports.policy import PolicyContext

POLICY_ID = "regular_fsrs_v1"


class RegularFsrsPolicy:
    """Ordinary due/backlog selection over the policy view."""

    policy_id = POLICY_ID

    def __init__(self) -> None:
        self._study_day: date | None = None
        self._queue: tuple[str, ...] = ()
        self._position = 0

    def choose(self, context: PolicyContext) -> str | None:
        if context.study_day != self._study_day:
            self._study_day = context.study_day
            # An explicit zero weight is outside the objective even if the card
            # is due; the caller's eligibility set already excludes it in the
            # simulator, and this guard keeps direct policy use honest.
            self._queue = tuple(
                candidate.card_id
                for candidate in context.view.due_candidates
                if candidate.weight is None or candidate.weight > 0.0
            )
            self._position = 0
        while self._position < len(self._queue):
            card_id = self._queue[self._position]
            self._position += 1
            if card_id in context.eligible_card_ids:
                return card_id
        return None
