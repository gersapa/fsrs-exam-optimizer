"""Property tests for the workload search grid."""

from __future__ import annotations

from itertools import pairwise

from hypothesis import given, settings
from hypothesis import strategies as st

from fsrs_exam_optimizer import WorkloadSearchSpace


@settings(max_examples=50, deadline=None)
@given(
    minimum=st.integers(min_value=0, max_value=100),
    span=st.integers(min_value=0, max_value=500),
    step=st.integers(min_value=1, max_value=50),
)
def test_grid_is_ascending_and_includes_the_maximum(
    minimum: int,
    span: int,
    step: int,
) -> None:
    maximum = minimum + span
    values = WorkloadSearchSpace(minimum, maximum, step).daily_values()
    assert values == tuple(sorted(set(values)))
    assert values[0] == minimum
    assert values[-1] == maximum
    assert all(left < right for left, right in pairwise(values))
