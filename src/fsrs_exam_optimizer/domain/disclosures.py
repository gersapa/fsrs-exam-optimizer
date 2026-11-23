"""Disclosure strings for accepted modeling approximations.

These are attached to results so a caller never has to read the ADRs to know
that simulated due dates are unfuzzed (ADR-0012) or that ``exam_at`` is
evaluated at study-day resolution (ADR-0022).
"""

FUZZ_DISCLOSURE = (
    "fuzz_convention: simulated due dates use unfuzzed intervals (ADR-0012); the app may "
    "fuzz real due dates, so this plan can differ from the live schedule."
)

EXAM_TIME_DISCLOSURE = (
    "exam_time_resolution: exam_at is evaluated with study-day resolution (ADR-0022); "
    "the exam clock time inside the study day is not modeled."
)

__all__ = ["EXAM_TIME_DISCLOSURE", "FUZZ_DISCLOSURE"]
