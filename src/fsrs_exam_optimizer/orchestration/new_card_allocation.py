"""New-card allocation remains unsupported without a pool and learning model."""

from __future__ import annotations

from ..contracts.models import ScheduleStatus
from ..contracts.orchestration import AllocationResult


def allocation_unsupported(*, candidate_pool_present: bool = False) -> AllocationResult:
    if candidate_pool_present:
        reason = (
            "a first-learning behavior and duration model is not available; new-card "
            "allocation remains unsupported"
        )
    else:
        reason = (
            "no candidate new-card pool and no first-learning model were supplied; "
            "new-card allocation is unsupported"
        )
    return AllocationResult(
        status=ScheduleStatus.UNSUPPORTED,
        reason=reason,
        warnings=(
            "no_fabricated_gains: no new-card benefit is estimated or reported.",
        ),
    )


__all__ = ["allocation_unsupported"]
