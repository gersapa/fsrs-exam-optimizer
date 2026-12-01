"""FSRS interval conversion for synthetic snapshots."""

import math


def interval_ratio(target: float, decay: float) -> float:
    """The ratio of stability to interval at ``target`` retention (FSRS-6)."""

    exponent = -1 / decay
    factor = math.pow(0.9, exponent) - 1
    try:
        return (math.pow(target, exponent) - 1) / factor
    except OverflowError:
        return math.inf
