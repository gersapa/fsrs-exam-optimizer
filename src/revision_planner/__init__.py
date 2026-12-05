"""Exam revision planning and advisory adaptive scheduling."""

from fsrs_core import __version__ as _fsrs_version

__version__ = "0.2.1"

if _fsrs_version != "0.4.1":
    raise ImportError(
        f"revision-planner {__version__} requires fsrs-full==0.4.1; "
        f"loaded fsrs_core {_fsrs_version}"
    )

from .inputs import CommittedReview, DeckWeights, resolve_deck_weights
from .models import (
    CardMemoryState,
    CardState,
    ExamScenario,
    MemorySnapshot,
    NewCardPolicy,
    PresetConfig,
    Rating,
)
from .orchestrator import (
    Alternative,
    CohortForecast,
    Forecast,
    Options,
    Plan,
    Policy,
    Progress,
    RevisionPlanner,
    TierForecast,
)
from .scheduler import MAX_FOLLOW_UP_DEPTH, AdaptiveScheduler, Attempt
from .search import (
    FSRS_PLUS_OPTIMIZED,
    FULLY_OPTIMIZED,
    NO_REVIEWS,
    REGULAR_FSRS,
    CatchUpWorkload,
    ReverseSearch,
    SearchPoint,
    StrategyComparison,
    StrategyLift,
    catch_up_workload,
    compare_strategies,
    find_daily_workload,
    find_revision_start,
    max_new_intake,
    start_workload_frontier,
)

__all__ = [
    "CardMemoryState", "CardState", "ExamScenario", "MemorySnapshot", "NewCardPolicy",
    "PresetConfig", "Rating",
    "AdaptiveScheduler", "Alternative", "Attempt", "CohortForecast", "Forecast", "Options",
    "Plan", "Policy", "Progress", "RevisionPlanner", "TierForecast", "MAX_FOLLOW_UP_DEPTH",
    "CommittedReview", "DeckWeights", "FULLY_OPTIMIZED", "FSRS_PLUS_OPTIMIZED",
    "NO_REVIEWS", "REGULAR_FSRS", "ReverseSearch", "SearchPoint", "StrategyComparison", "StrategyLift",
    "compare_strategies", "find_daily_workload", "find_revision_start", "resolve_deck_weights",
    "CatchUpWorkload", "catch_up_workload", "max_new_intake", "start_workload_frontier",
]
