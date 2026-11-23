"""Canonical policy identifiers and legacy aliases (ADR-0029, D5)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from enum import StrEnum

from .errors import InvalidScenario


class PolicyId(StrEnum):
    """The four first-class evaluation policies. Exact values are contract."""

    NO_REVIEWS = "NO_REVIEWS"
    REGULAR_FSRS = "REGULAR_FSRS"
    FSRS_PLUS_OPTIMIZED = "FSRS_PLUS_OPTIMIZED"
    FULLY_OPTIMIZED = "FULLY_OPTIMIZED"


ALL_POLICIES: tuple[PolicyId, ...] = (
    PolicyId.NO_REVIEWS,
    PolicyId.REGULAR_FSRS,
    PolicyId.FSRS_PLUS_OPTIMIZED,
    PolicyId.FULLY_OPTIMIZED,
)

POLICY_ALIASES: Mapping[str, PolicyId] = {
    "NO_EXTRA_REVIEWS": PolicyId.NO_REVIEWS,
    "no_extra_reviews": PolicyId.NO_REVIEWS,
    "CONTINUE_STANDARD_POLICY": PolicyId.REGULAR_FSRS,
    "continue_standard_policy": PolicyId.REGULAR_FSRS,
}


def normalize_policy_id(value: str | PolicyId) -> PolicyId:
    """Return the canonical identifier or raise ``InvalidScenario``."""
    if isinstance(value, PolicyId):
        return value
    if not isinstance(value, str):
        raise InvalidScenario(f"invalid policy identifier: {value!r}")
    if value in PolicyId._value2member_map_:
        return PolicyId(value)
    alias = POLICY_ALIASES.get(value)
    if alias is not None:
        return alias
    raise InvalidScenario(f"unknown policy identifier: {value!r}")


def normalize_policies(values: Iterable[str | PolicyId]) -> tuple[PolicyId, ...]:
    """Normalize, de-duplicate, and order policies canonically.

    Canonical order is the order of :data:`ALL_POLICIES`, independent of input
    order, so results and run IDs are reproducible.
    """
    selected = {normalize_policy_id(value) for value in values}
    if not selected:
        raise InvalidScenario("at least one policy is required")
    return tuple(policy for policy in ALL_POLICIES if policy in selected)


def canonical_policy_order(policies: Iterable[PolicyId]) -> tuple[PolicyId, ...]:
    """Order already-normalized policies canonically; validate membership."""
    selected = tuple(policies)
    unknown = [policy for policy in selected if policy not in ALL_POLICIES]
    if unknown:
        raise InvalidScenario(f"unknown policy identifiers: {unknown!r}")
    if len(set(selected)) != len(selected):
        raise InvalidScenario("duplicate policy identifiers")
    return tuple(policy for policy in ALL_POLICIES if policy in selected)
