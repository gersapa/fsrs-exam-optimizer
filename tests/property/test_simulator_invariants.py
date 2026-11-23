"""Property tests: every simulated path respects caps, calendars, and inputs."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from fsrs_exam_optimizer import CardState
from fsrs_exam_optimizer.adapters.fsrs import FsrsCalendar, FsrsMemoryModel
from fsrs_exam_optimizer.adapters.grade_model import ProfileGradeModel
from fsrs_exam_optimizer.policies import FsrsPlusConfig, FsrsPlusOptimizedPolicy, RegularFsrsPolicy
from fsrs_exam_optimizer.simulation import EventSimulator
from tests.support import (
    ALLOWED_DATES,
    DAY_START_HOUR,
    SUBJECT_ID,
    TIME_ZONE,
    SequencePolicy,
    make_learning_card,
    make_review_card,
    make_scenario,
    make_snapshot,
)

CALENDAR = FsrsCalendar(TIME_ZONE, DAY_START_HOUR)
CARD_IDS = (
    "00000000-0000-4000-8000-000000000001",
    "00000000-0000-4000-8000-000000000002",
    "00000000-0000-4000-8000-000000000003",
)


def _snapshot():
    cards = (
        make_review_card(CARD_IDS[0], stability=8.0),
        make_learning_card(CARD_IDS[1]),
        make_learning_card(CARD_IDS[2], state=CardState.RELEARNING),
    )
    return make_snapshot(cards)


@settings(max_examples=20, deadline=None)
@given(
    daily_cap=st.integers(min_value=0, max_value=4),
    total_cap=st.integers(min_value=0, max_value=8),
    blackouts=st.sets(st.sampled_from(ALLOWED_DATES[:5]), max_size=2),
    order=st.permutations(CARD_IDS),
    seed=st.integers(min_value=0, max_value=10_000),
)
def test_every_path_respects_caps_and_calendar(
    daily_cap: int,
    total_cap: int,
    blackouts: set,
    order: tuple[str, ...],
    seed: int,
) -> None:
    snapshot = _snapshot()
    fingerprint = snapshot.fingerprint()
    scenario = make_scenario(
        daily_attempt_cap=daily_cap,
        total_attempt_cap=total_cap,
        blackout_dates=tuple(sorted(blackouts)),
    )
    model = FsrsMemoryModel(CALENDAR, SUBJECT_ID)
    simulator = EventSimulator(model, ProfileGradeModel(), CALENDAR)
    result = simulator.simulate(
        snapshot, scenario, SequencePolicy(list(order)), seed=seed
    )

    assert result.total_attempts == sum(result.attempts_by_day.values())
    assert result.total_attempts == sum(result.grade_counts.values())
    assert result.total_attempts <= total_cap
    for day, count in result.attempts_by_day.items():
        assert day in ALLOWED_DATES
        assert day not in blackouts
        assert count <= daily_cap
        assert CALENDAR.day_start(day) < scenario.exam_at
    assert result.incomplete_learning_cards <= len(CARD_IDS)
    assert result.unlearned_cards == 0
    assert all(0.0 <= value <= 1.0 for value in result.per_card_recall.values())
    assert result.weighted_recall == result.unweighted_recall
    assert snapshot.fingerprint() == fingerprint

    replay = simulator.simulate(
        snapshot, scenario, SequencePolicy(list(order)), seed=seed
    )
    assert replay.to_dict() == result.to_dict()


@settings(max_examples=15, deadline=None)
@given(
    daily_cap=st.integers(min_value=0, max_value=4),
    total_cap=st.integers(min_value=0, max_value=8),
    blackouts=st.sets(st.sampled_from(ALLOWED_DATES[:5]), max_size=2),
    seed=st.integers(min_value=0, max_value=10_000),
)
def test_regular_fsrs_paths_respect_caps_and_calendar(
    daily_cap: int,
    total_cap: int,
    blackouts: set,
    seed: int,
) -> None:
    snapshot = _snapshot()
    fingerprint = snapshot.fingerprint()
    scenario = make_scenario(
        daily_attempt_cap=daily_cap,
        total_attempt_cap=total_cap,
        blackout_dates=tuple(sorted(blackouts)),
    )
    simulator = EventSimulator(
        FsrsMemoryModel(CALENDAR, SUBJECT_ID), ProfileGradeModel(), CALENDAR
    )
    result = simulator.simulate(
        snapshot, scenario, RegularFsrsPolicy(), seed=seed
    )
    assert result.total_attempts == sum(result.attempts_by_day.values())
    assert result.total_attempts <= total_cap
    for day, count in result.attempts_by_day.items():
        assert day in ALLOWED_DATES
        assert day not in blackouts
        assert count <= daily_cap
        assert CALENDAR.day_start(day) < scenario.exam_at
    assert result.unlearned_cards == 0
    assert snapshot.fingerprint() == fingerprint
    replay = simulator.simulate(
        snapshot, scenario, RegularFsrsPolicy(), seed=seed
    )
    assert replay.to_dict() == result.to_dict()


@settings(max_examples=10, deadline=None)
@given(
    daily_cap=st.integers(min_value=0, max_value=3),
    total_cap=st.integers(min_value=0, max_value=6),
    seed=st.integers(min_value=0, max_value=10_000),
)
def test_c_without_extras_matches_regular_fsrs(
    daily_cap: int,
    total_cap: int,
    seed: int,
) -> None:
    snapshot = _snapshot()
    scenario = make_scenario(
        daily_attempt_cap=daily_cap,
        total_attempt_cap=total_cap,
        blackout_dates=(),
    )
    model = FsrsMemoryModel(CALENDAR, SUBJECT_ID)
    simulator = EventSimulator(model, ProfileGradeModel(), CALENDAR)
    regular = simulator.simulate(
        snapshot, scenario, RegularFsrsPolicy(), seed=seed
    )
    supplemental = simulator.simulate(
        snapshot,
        scenario,
        FsrsPlusOptimizedPolicy(
            snapshot, scenario, model, FsrsPlusConfig(extras_enabled=False)
        ),
        seed=seed,
    )
    regular_payload = regular.to_dict()
    supplemental_payload = supplemental.to_dict()
    for field in (
        "total_attempts",
        "attempts_by_day",
        "grade_counts",
        "per_card_recall",
        "weighted_recall",
        "unweighted_recall",
        "actions_by_day",
    ):
        assert supplemental_payload[field] == regular_payload[field]


@settings(max_examples=10, deadline=None)
@given(
    daily_cap=st.integers(min_value=0, max_value=4),
    total_cap=st.integers(min_value=0, max_value=8),
    seed=st.integers(min_value=0, max_value=10_000),
)
def test_fsrs_plus_paths_respect_caps(
    daily_cap: int,
    total_cap: int,
    seed: int,
) -> None:
    snapshot = _snapshot()
    scenario = make_scenario(
        daily_attempt_cap=daily_cap,
        total_attempt_cap=total_cap,
        blackout_dates=(),
    )
    model = FsrsMemoryModel(CALENDAR, SUBJECT_ID)
    result = EventSimulator(model, ProfileGradeModel(), CALENDAR).simulate(
        snapshot,
        scenario,
        FsrsPlusOptimizedPolicy(snapshot, scenario, model),
        seed=seed,
    )
    assert result.total_attempts == sum(result.attempts_by_day.values())
    assert result.total_attempts <= total_cap
    assert all(count <= daily_cap for count in result.attempts_by_day.values())
    assert snapshot.fingerprint() == result.snapshot_fingerprint
