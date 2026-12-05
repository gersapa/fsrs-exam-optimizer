"""Deterministic checks for the scheduler's follow-up valuation."""

from dataclasses import replace
from datetime import timedelta
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import UUID

from revision_planner import (
    CardMemoryState,
    CardState,
    MemorySnapshot,
    Options,
    Rating,
    RevisionPlanner,
)
from revision_planner._tests.fixtures import GoodGrades, fixture
from revision_planner.fsrs_adapter import FsrsCalendar, FsrsMemoryModel, default_fsrs6_preset
from revision_planner.grade_model import ProfileGradeModel
from revision_planner.objective import terminal_recall
from revision_planner.scheduler import MAX_SCORE_ATTEMPTS, AdaptiveScheduler
from revision_planner.state import card_after

DEFAULT_PRESET = str(UUID(int=90))
MULTI_PRESET = str(UUID(int=92))
DEFAULT_GOLDENS = {
    "profile": {
        "new": 0.35748606486222617,
        "review": 0.0731075086885342,
        "learning1": 0.008592414422276182,
        "learning2": 0.07497271352384187,
        "relearning": 0.04016604256857516,
    },
    "good": {
        "new": 0.4041549701187776,
        "review": 0.09686826048351838,
        "learning1": 0.04843413024175919,
        "learning2": 0.09686826048351838,
        "relearning": 0.09686826048351838,
    },
}
MULTI_GOLDENS = {
    "profile": {
        "new": 0.25948570880052435,
        "review": 0.06822466300705357,
        "learning1": 0.0065048505645543325,
        "learning2": 0.04124589886728336,
        "learning3": 0.07187512805605746,
        "relearning": 0.023494930970708663,
        "relearning2": 0.05433611436624966,
    },
    "good": {
        "new": 0.2694366467458517,
        "review": 0.09686826048351838,
        "learning1": 0.03228942016117279,
        "learning2": 0.04843413024175919,
        "learning3": 0.09686826048351838,
        "relearning": 0.04843413024175919,
        "relearning2": 0.09686826048351838,
    },
}
# Branched values with the native memory path. GoodGrades is invariant across
# depths (asserted separately), so only the profile model needs goldens here.
BRANCH_GOLDENS = {
    "default": {
        1: {
            "new": 0.3234766756635351,
            "review": 0.07032039511638422,
            "learning1": 0.0029898157523970234,
            "learning2": 0.07075970977661948,
            "relearning": 0.034569847687167775,
        },
        2: {
            "new": 0.308304170983587,
            "review": 0.06959414228003652,
            "learning1": 0.0009834033361394749,
            "learning2": 0.06875813058939866,
            "relearning": 0.03305634790973107,
        },
    },
    "multi": {
        1: {
            "new": 0.24422775812629527,
            "review": 0.06607210481191472,
            "learning1": 0.0027668464120164937,
            "learning2": 0.035799758098451415,
            "learning3": 0.06807840263711272,
            "relearning": 0.01743742187968816,
            "relearning2": 0.04897986530838914,
        },
        2: {
            "new": 0.2304951315722047,
            "review": 0.0641127914897168,
            "learning1": 0.0009671378282007044,
            "learning2": 0.033884586720221294,
            "learning3": 0.06632920572214564,
            "relearning": 0.014989390963193778,
            "relearning2": 0.0458703643924482,
        },
    },
}


def _cards(preset_id, start, multi=False):
    base = dict(
        created_at=start - timedelta(days=30),
        stability=8.0,
        difficulty=5.0,
        last_review_at=start - timedelta(days=6),
        due_at=start,
        reps=3,
        user_priority=1,
    )

    def card(number, state, **extra):
        return CardMemoryState(
            str(UUID(int=number)), preset_id, state, **base, **extra
        )

    cards = {
        "new": CardMemoryState(
            str(UUID(int=1)), preset_id, CardState.NEW, start, step=0, user_priority=1
        ),
        "review": card(2, CardState.REVIEW),
        "learning1": card(
            3, CardState.LEARNING, step=0, last_rating=Rating.AGAIN
        ),
        "learning2": card(
            4, CardState.LEARNING, step=1, last_rating=Rating.GOOD
        ),
        "relearning": card(
            5, CardState.RELEARNING, step=0, last_rating=Rating.AGAIN
        ),
    }
    if multi:
        cards["learning3"] = card(
            6, CardState.LEARNING, step=2, last_rating=Rating.GOOD
        )
        cards["relearning2"] = card(
            7, CardState.RELEARNING, step=1, last_rating=Rating.GOOD
        )
    return cards


class BranchingTests(TestCase):
    def setUp(self):
        self.scenario = fixture()[1]
        self.start = self.scenario.plan_start_at
        self.end = self.start + timedelta(hours=4)
        self.calendar = FsrsCalendar(
            self.scenario.time_zone, self.scenario.day_start_hour
        )

    def _default_setup(self):
        snapshot = fixture()[0]
        preset = snapshot.presets[DEFAULT_PRESET]
        cards = _cards(preset.preset_id, self.start)
        return replace(snapshot, cards=tuple(cards.values())), cards

    def _multi_setup(self):
        preset = default_fsrs6_preset(
            MULTI_PRESET,
            desired_retention=0.9,
            learning_steps_seconds=(60, 600, 1800),
            relearning_steps_seconds=(60, 600),
        )
        cards = _cards(preset.preset_id, self.start, multi=True)
        snapshot = MemorySnapshot(
            "branch-multi", str(UUID(int=93)), self.start,
            tuple(cards.values()), {preset.preset_id: preset},
        )
        return snapshot, cards

    def _scheduler(self, snapshot, cards, grades, *, depth=None):
        memory = FsrsMemoryModel(self.calendar, snapshot.subject_id)
        extra = {} if depth is None else {"follow_up_depth": depth}
        return AdaptiveScheduler(
            snapshot, self.scenario, memory, grades, {key: 1 for key in cards},
            12, calendar=self.calendar, **extra,
        )

    def test_distribution_is_memoized_per_card_and_instant(self):
        snapshot, cards = self._default_setup()
        calls = []

        class CountingGrades(ProfileGradeModel):
            def probabilities(self, card, at, preset, memory_model, previous_rating=None):
                calls.append((card.card_id, at))
                return super().probabilities(
                    card, at, preset, memory_model, previous_rating
                )

        scheduler = self._scheduler(snapshot, cards, CountingGrades())
        card = cards["review"]
        first = scheduler.distribution(card, self.start)
        self.assertEqual(scheduler.distribution(card, self.start), first)
        self.assertEqual(len(calls), 1)
        scheduler.distribution(card, self.start + timedelta(minutes=1))
        self.assertEqual(len(calls), 2)
        scheduler.distribution(cards["new"], self.start)
        self.assertEqual(len(calls), 3)

    def test_depth_zero_goldens(self):
        for setup, goldens in (
            (self._default_setup, DEFAULT_GOLDENS),
            (self._multi_setup, MULTI_GOLDENS),
        ):
            snapshot, cards = setup()
            for grader_name, grades in (
                ("profile", ProfileGradeModel()),
                ("good", GoodGrades()),
            ):
                scheduler = self._scheduler(snapshot, cards, grades)
                for name, expected in goldens[grader_name].items():
                    with self.subTest(setup=setup.__name__, grader=grader_name, card=name):
                        self.assertEqual(
                            scheduler._score(cards[name], self.start, self.end),
                            expected,
                        )

    def test_depth_one_and_two_goldens(self):
        for setup, goldens in (
            (self._default_setup, BRANCH_GOLDENS["default"]),
            (self._multi_setup, BRANCH_GOLDENS["multi"]),
        ):
            snapshot, cards = setup()
            for depth, expected_by_card in goldens.items():
                scheduler = self._scheduler(
                    snapshot, cards, ProfileGradeModel(), depth=depth
                )
                for name, expected in expected_by_card.items():
                    with self.subTest(
                        setup=setup.__name__, card=name, depth=depth
                    ):
                        self.assertEqual(
                            scheduler._score(cards[name], self.start, self.end),
                            expected,
                        )

    def test_native_and_generic_paths_agree_at_each_depth(self):
        for setup in (self._default_setup, self._multi_setup):
            snapshot, cards = setup()
            for depth in (0, 1, 2):
                native = self._scheduler(
                    snapshot, cards, ProfileGradeModel(), depth=depth
                )
                generic = self._scheduler(
                    snapshot, cards, ProfileGradeModel(), depth=depth
                )
                generic.uses_native_memory = False
                for name, card in cards.items():
                    with self.subTest(
                        setup=setup.__name__, card=name, depth=depth
                    ):
                        self.assertEqual(
                            native._score(card, self.start, self.end),
                            generic._score(card, self.start, self.end),
                        )

    def test_reference_matches_branching_depths(self):
        for setup in (self._default_setup, self._multi_setup):
            snapshot, cards = setup()
            for depth in range(3):
                scheduler = self._scheduler(
                    snapshot, cards, ProfileGradeModel(), depth=depth
                )
                scheduler.uses_native_memory = False
                for name, card in cards.items():
                    with self.subTest(
                        setup=setup.__name__, card=name, depth=depth
                    ):
                        self.assertAlmostEqual(
                            scheduler._score(card, self.start, self.end),
                            self._reference(
                                scheduler, card, self.start, self.end, depth
                            ),
                            places=12,
                        )

    def test_good_grades_invariant_across_depths(self):
        for setup in (self._default_setup, self._multi_setup):
            snapshot, cards = setup()
            baseline = self._scheduler(snapshot, cards, GoodGrades(), depth=0)
            for name, card in cards.items():
                expected = baseline._score(card, self.start, self.end)
                for depth in (1, 2):
                    scheduler = self._scheduler(
                        snapshot, cards, GoodGrades(), depth=depth
                    )
                    with self.subTest(
                        setup=setup.__name__, card=name, depth=depth
                    ):
                        self.assertEqual(
                            scheduler._score(card, self.start, self.end),
                            expected,
                        )

    def test_depth_is_validated(self):
        snapshot, cards = self._default_setup()
        for value in (-1, 3, 1.0, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self._scheduler(
                        snapshot, cards, GoodGrades(), depth=value
                    )

    def test_options_validate_and_forward_follow_up_depth(self):
        for value in (-1, 3, 1.0, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Options("protect_a", .85, follow_up_depth=value)
        self.assertEqual(Options("protect_a", .85).follow_up_depth, 0)
        self.assertEqual(
            Options("protect_a", .85, follow_up_depth=2).follow_up_depth, 2
        )
        snapshot, _ = self._default_setup()
        planner = RevisionPlanner(
            snapshot, self.scenario,
            Options("protect_a", .85, follow_up_depth=1),
        )
        self.assertEqual(planner.scheduler.follow_up_depth, 1)
        replaced = replace(planner.options, follow_up_depth=2)
        self.assertEqual(replaced.follow_up_depth, 2)

    def test_follow_up_depth_is_read_only_after_construction(self):
        snapshot, cards = self._default_setup()
        scheduler = self._scheduler(snapshot, cards, GoodGrades(), depth=1)
        with self.assertRaises(AttributeError):
            scheduler.follow_up_depth = 2

    def test_comparison_gain_follows_the_branching_depth(self):
        snapshot, cards = self._default_setup()
        card = cards["relearning"]
        legacy = self._scheduler(snapshot, cards, ProfileGradeModel(), depth=0)
        with patch.object(legacy, "expected_rating_gain", return_value=0.25) as gain:
            self.assertEqual(
                legacy.comparison_gain(card, self.start, self.end), 0.25
            )
            gain.assert_called_once_with(card, self.start)
        branched = self._scheduler(snapshot, cards, ProfileGradeModel(), depth=1)
        with patch.object(branched, "score", return_value=0.5) as gain:
            self.assertEqual(
                branched.comparison_gain(card, self.start, self.end), 0.5
            )
            gain.assert_called_once_with(card, self.start, self.end)

    def test_plan_records_follow_up_depth(self):
        snapshot, scenario = fixture()
        planner = RevisionPlanner(
            snapshot, scenario, Options("protect_a", .85, follow_up_depth=2)
        )
        self.assertEqual(planner.plan().follow_up_depth, 2)

    def test_follow_up_never_starts_at_or_after_the_horizon(self):
        snapshot, cards = self._default_setup()
        end = self.start + timedelta(seconds=13)
        for depth in (0, 1, 2):
            scheduler = self._scheduler(
                snapshot, cards, ProfileGradeModel(), depth=depth
            )
            memory = Mock(wraps=scheduler.memory)
            scheduler.memory = memory
            scheduler.uses_native_memory = False
            scheduler._score(cards["review"], self.start, end)
            self.assertEqual(memory.review.call_count, 0)

    def test_branching_increases_transition_calls_without_timing(self):
        snapshot, cards = self._multi_setup()
        counts = {}
        for depth in (0, 1, 2):
            scheduler = self._scheduler(
                snapshot, cards, ProfileGradeModel(), depth=depth
            )
            memory = Mock(wraps=scheduler.memory)
            scheduler.memory = memory
            scheduler.uses_native_memory = False
            scheduler._score(cards["review"], self.start, self.end)
            counts[depth] = memory.preview.call_count + memory.review.call_count
        self.assertGreater(counts[1], counts[0])
        self.assertGreaterEqual(counts[2], counts[1])
        self.assertLessEqual(counts[2], MAX_SCORE_ATTEMPTS * 4 ** 3)

    def _reference(self, scheduler, card, at, end, depth):
        """Explicit worklist over the intended probability tree."""
        total_recall = total_attempts = 0.0
        preset = scheduler.snapshot.presets[card.preset_id]
        stack = [(card, at, 1.0, 0, depth, True)]
        while stack:
            current, when, probability, used, remaining, root = stack.pop()
            previews = scheduler.memory.preview(current, when, preset) if root else None
            if root:
                assert previews is not None
            for grade, weight in scheduler.distribution(current, when):
                if weight <= 0.0:
                    continue
                if root:
                    child = card_after(current, when, previews[grade])
                else:
                    child = card_after(
                        current,
                        when,
                        scheduler.memory.review(current, grade, when, preset),
                    )
                attempts = used + 1
                if child.state not in (
                    CardState.LEARNING,
                    CardState.RELEARNING,
                ):
                    total_recall += probability * weight * terminal_recall(
                        child, self.scenario.exam_at, preset, scheduler.memory
                    )
                    total_attempts += probability * weight * attempts
                    continue
                next_at = max(when + scheduler.duration, child.due_at)
                if next_at + scheduler.duration > end or attempts >= MAX_SCORE_ATTEMPTS:
                    total_recall += probability * weight * terminal_recall(
                        child, self.scenario.exam_at, preset, scheduler.memory
                    )
                    total_attempts += probability * weight * attempts
                    continue
                if remaining == 0:
                    cursor, node = next_at, child
                    while node.state in (
                        CardState.LEARNING,
                        CardState.RELEARNING,
                    ) and attempts < MAX_SCORE_ATTEMPTS:
                        cursor = max(cursor, node.due_at)
                        if cursor + scheduler.duration > end:
                            break
                        node = card_after(
                            node,
                            cursor,
                            scheduler.memory.review(
                                node, Rating.GOOD, cursor, preset
                            ),
                        )
                        attempts += 1
                        cursor += scheduler.duration
                    total_recall += probability * weight * terminal_recall(
                        node, self.scenario.exam_at, preset, scheduler.memory
                    )
                    total_attempts += probability * weight * attempts
                    continue
                stack.append(
                    (
                        child,
                        next_at,
                        probability * weight,
                        attempts,
                        remaining - 1,
                        False,
                    )
                )
        base = terminal_recall(card, self.scenario.exam_at, preset, scheduler.memory)
        return (total_recall - base) / total_attempts
