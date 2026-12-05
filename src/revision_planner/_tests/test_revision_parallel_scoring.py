"""Regression checks for adaptive score dispatch and reuse."""

import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch

from revision_planner import Options, RevisionPlanner, parallel_scoring
from revision_planner.grade_model import ProfileGradeModel
from revision_planner.models import CardState
from revision_planner.parallel_scoring import ParallelScoring, ScoreCache

from .fixtures import fixture


class ParallelScoringTests(unittest.TestCase):
    def setUp(self):
        self.at = datetime(2027, 10, 4, 8, tzinfo=UTC)
        self.end = self.at + timedelta(hours=1)
        self.scheduler = SimpleNamespace(batch_scorer=None, _score=Mock(side_effect=self.gain))

    @staticmethod
    def gain(card, at, end):
        return float(card)

    def test_dispatches_only_misses_and_keeps_scores_in_input_order(self):
        def score_jobs(score_batch, jobs):
            for cards, at, end in jobs:
                transmitted.extend(cards)
                yield tuple(self.gain(card, at, end) for card in cards)

        transmitted = []
        pool = Mock()
        pool.map.side_effect = score_jobs
        scoring = ParallelScoring(self.scheduler, workers=4)
        with scoring:
            scoring.pool = pool
            original = list(range(256))
            self.assertEqual(self.scheduler.batch_scorer(original, self.at, self.end), original)
            self.assertEqual(transmitted, original)

            extra = list(range(256, 512))
            mixed = [31, *extra, 0, 300]
            self.assertEqual(scoring.score(mixed, self.at, self.end), mixed)
            self.assertEqual(transmitted, original + extra)

            mostly_cached = [*original, 512, 512]
            self.assertEqual(scoring.score(mostly_cached, self.at, self.end), mostly_cached)
            self.assertEqual(pool.map.call_count, 2)
            self.scheduler._score.assert_called_once_with(512, self.at, self.end)

        self.assertIsNone(self.scheduler.batch_scorer)
        pool.shutdown.assert_called_once_with(cancel_futures=True)

    def test_small_cache_retains_positions_even_when_batch_evicts_a_hit(self):
        with patch("revision_planner.parallel_scoring._SCORE_CACHE_SIZE", 2):
            scoring = ParallelScoring(self.scheduler, workers=4)
            scoring.score([0, 1], self.at, self.end)
            batch = [2, 0, 3, 2, 4, 0]
            self.assertEqual(scoring.score(batch, self.at, self.end), batch)
            self.assertEqual(len(scoring._scores), 2)
            self.assertEqual(self.scheduler._score.call_count, 5)

            scoring.score([3, 4, 0], self.at, self.end)
            self.assertEqual(self.scheduler._score.call_count, 6)

    def test_score_cache_distinguishes_session_end_times(self):
        scoring = ParallelScoring(self.scheduler, workers=4)
        scoring.score([5], self.at, self.end)
        scoring.score([5], self.at, self.end + timedelta(minutes=1))
        self.assertEqual(self.scheduler._score.call_count, 2)

    def test_review_scores_survive_worker_shutdown_only_for_equivalent_windows(self):
        snapshot, scenario = fixture()
        preset = next(iter(snapshot.presets.values()))
        preset = replace(preset, relearning_steps_seconds=(600,))
        snapshot = replace(snapshot, presets={preset.preset_id: preset})
        cache = ScoreCache()
        at = scenario.plan_start_at.astimezone(UTC)
        end = at + timedelta(hours=2)
        later = at + timedelta(minutes=20)
        card = snapshot.cards[0]
        scheduler = RevisionPlanner(snapshot, scenario, Options("protect_a", .85),
                                    grades=ProfileGradeModel()).scheduler
        expected = scheduler._score(card, later, end)
        with ParallelScoring(scheduler, workers=4, cache=cache) as first:
            self.assertEqual(first.score([card], at, end), [expected])

        short_end = later + timedelta(minutes=1)
        short_gain = scheduler._score(card, later, short_end)
        with (ParallelScoring(scheduler, workers=1, cache=cache) as second,
              patch.object(scheduler, "_score", wraps=scheduler._score) as score):
            self.assertEqual(second.score([card], later, end), [expected])
            score.assert_not_called()
            self.assertEqual(second.score([card], later, short_end), [short_gain])
            score.assert_called_once_with(card, later, short_end)

    def test_worker_batch_matches_serial_at_branching_depths(self):
        snapshot, scenario = fixture()
        at = scenario.plan_start_at
        end = at + timedelta(hours=4)
        cards = list(snapshot.cards[:4])
        for depth in (1, 2):
            scheduler = RevisionPlanner(
                snapshot, scenario,
                Options("protect_a", .85, follow_up_depth=depth),
                grades=ProfileGradeModel(),
            ).scheduler
            parallel_scoring._initialize(
                dict(snapshot.presets), scenario.exam_at, scenario.time_zone,
                scenario.day_start_hour, snapshot.subject_id,
                scheduler.grades, scheduler.duration.total_seconds(),
                scheduler.follow_up_depth,
            )
            with self.subTest(depth=depth):
                self.assertEqual(
                    list(parallel_scoring._score_batch((cards, at, end))),
                    [scheduler._score(card, at, end) for card in cards],
                )

    def test_score_cache_separates_branching_depths(self):
        snapshot, scenario = fixture()
        at = scenario.plan_start_at
        end = at + timedelta(hours=4)
        card = snapshot.cards[0]
        cache = ScoreCache()
        gains = {}
        for depth in (0, 1):
            scheduler = RevisionPlanner(
                snapshot, scenario,
                Options("protect_a", .85, follow_up_depth=depth),
                grades=ProfileGradeModel(),
            ).scheduler
            scoring = ParallelScoring(scheduler, workers=1, cache=cache)
            gains[depth] = scoring.score([card], at, end)[0]
        self.assertEqual(len(cache.entries), 2)
        self.assertNotEqual(gains[0], gains[1])

    def test_review_day_reuse_is_disabled_when_branching(self):
        from datetime import UTC

        snapshot, scenario = fixture()
        at = scenario.plan_start_at.astimezone(UTC)
        end = at + timedelta(hours=4)

        def windows(depth):
            scheduler = RevisionPlanner(
                snapshot, scenario,
                Options("protect_a", .85, follow_up_depth=depth),
                grades=ProfileGradeModel(),
            ).scheduler
            return ParallelScoring(scheduler, workers=1)._review_day_windows(at, end)

        self.assertTrue(windows(0))
        self.assertEqual(windows(1), {})

    def test_grouping_unseen_keeps_scores_and_respects_retention(self):
        snapshot, scenario = fixture()
        scheduler = RevisionPlanner(snapshot, scenario, Options("protect_a", .85)).scheduler
        reviewed = snapshot.cards[2]
        new = replace(snapshot.cards[0], state=CardState.NEW, step=0, stability=None,
                      difficulty=None, last_review_at=None, due_at=None, reps=0)
        equivalent = replace(new, card_id=snapshot.cards[1].card_id,
                             user_priority=3, weight=5, tags=("anatomy",))
        override = replace(new, card_id=snapshot.cards[3].card_id, retention_override=.7)
        cards = [equivalent, reviewed, new, override]
        at = scenario.plan_start_at
        end = at + timedelta(hours=4)
        expected = [scheduler._score(card, at, end) for card in cards]

        self.assertEqual(list(scheduler.score_many_grouping_unseen(cards, at, end)), expected)
        self.assertEqual(scheduler.score.cache_info().misses, 3)

        scoring = ParallelScoring(scheduler, workers=4, group_unseen=True)
        with patch.object(scheduler, "_score", wraps=scheduler._score) as score:
            self.assertEqual(scoring.score(cards, at, end), expected)
            self.assertEqual(score.call_count, 3)
            self.assertEqual(scoring.score([new, equivalent], at, end),
                             [expected[2], expected[0]])
            self.assertEqual(score.call_count, 3)
