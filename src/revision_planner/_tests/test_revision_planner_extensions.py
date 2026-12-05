"""Regression tests for comparisons, search, deck hierarchy and committed progress."""

import unittest
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

from revision_planner import (
    FSRS_PLUS_OPTIMIZED,
    FULLY_OPTIMIZED,
    NO_REVIEWS,
    REGULAR_FSRS,
    CommittedReview,
    Options,
    Policy,
    Progress,
    RevisionPlanner,
    catch_up_workload,
    compare_strategies,
    find_daily_workload,
    find_revision_start,
    max_new_intake,
    resolve_deck_weights,
    start_workload_frontier,
)
from revision_planner.models import NewCardPolicy, Rating

from . import fixtures
from . import test_revision_planner as planner_tests

GoodGrades = fixtures.GoodGrades
fixture = fixtures.fixture


class ExtensionTests(unittest.TestCase):
    def planner(self, snapshot, scenario, **options):
        return RevisionPlanner(snapshot, scenario, Options(
            "protect_a", 0., search_rollouts=1, validation_rollouts=1, **options,
        ), grades=GoodGrades())

    def test_vital_relearning_reassesses_after_third_attempt(self):
        snapshot, scenario = fixture()
        first, alternative = snapshot.cards[:2]
        preset = next(iter(snapshot.presets.values()))
        snapshot = replace(snapshot, cards=(first, alternative), presets={
            preset.preset_id: replace(preset, relearning_steps_seconds=(60,)),
        })
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_a", 1, reassess_vital_relearning=True,
        ), grades=GoodGrades())
        current = snapshot.created_at
        lapsed = planner.scheduler.apply(first, current, Rating.AGAIN)
        cards = {first.card_id: lapsed, alternative.card_id: alternative}
        self.assertEqual(lapsed.state.name, "RELEARNING")
        pending_at = lapsed.due_at
        policy = Policy(1, 1)
        prior = CommittedReview("prior-1", first.card_id, planner.days[0], 1, 12)
        ledger = Progress.from_committed(
            [prior, prior, replace(prior, review_id="prior-2"), replace(prior, review_id="undo")],
            today=planner.days[1], eligible_days=planner.days, undone_ids=["undo"],
        )
        self.assertEqual(dict(ledger.revision_attempt_counts), {first.card_id: 2})
        counts = dict(ledger.revision_attempt_counts)
        session = planner.session(planner.days[0], policy, cards, now=pending_at,
                                  revision_attempts=counts)
        with patch.object(planner.scheduler, "comparison_gain",
                          side_effect=lambda card, at, end: 0.2 if card == alternative else 0.01):
            self.assertEqual(session.next().card_id, first.card_id)
            child = session.rate(session.next(), Rating.AGAIN)
            self.assertEqual(counts[first.card_id], 3)
            session.now = child.due_at
            self.assertEqual(session.next().card_id, alternative.card_id)
            self.assertEqual(session.used, 1)
            self.assertEqual(session.cards[first.card_id], child)
            session.rate(session.next(), Rating.GOOD)
            self.assertIsNone(session.next())
        tomorrow = planner.session(planner.days[1], policy, session.cards, revision_attempts=counts)
        with patch.object(planner.scheduler, "expected_rating_gain", return_value=0.2):
            self.assertEqual(tomorrow.next().card_id, first.card_id)
        baseline = planner.session(planner.days[0], policy, cards, strategy=REGULAR_FSRS,
                                   now=pending_at, revision_attempts={first.card_id: 3})
        self.assertEqual(baseline.next().card_id, first.card_id)

    def test_independent_vital_and_high_yield_thresholds(self):
        snapshot, scenario = fixture()
        vital, vital_alternative = snapshot.cards[:2]
        high_yield, high_yield_alternative = snapshot.cards[8:10]
        preset = next(iter(snapshot.presets.values()))
        snapshot = replace(snapshot, cards=(vital, vital_alternative, high_yield, high_yield_alternative),
                           presets={preset.preset_id: replace(preset, relearning_steps_seconds=(60,))})
        policy = Policy(1, 1)
        for card, alternative, thresholds, threshold in (
            (vital, vital_alternative, (0, 1), 0),
            (high_yield, high_yield_alternative, (0, 1), 1),
            (high_yield, high_yield_alternative, (12, 0), 0),
            (vital, vital_alternative, (12, 0), 12),
        ):
            for attempts in (0, 1, 11, 12):
                with self.subTest(card=card.card_id, thresholds=thresholds, attempts=attempts):
                    planner = RevisionPlanner(
                        snapshot, scenario, Options(
                            "protect_ab", 1, 1, reassess_vital_relearning=True, vital_relearning_after=thresholds[0],
                            reassess_high_yield_relearning=True, high_yield_relearning_after=thresholds[1],
                        ), grades=GoodGrades(),
                    )
                    lapsed = planner.scheduler.apply(card, snapshot.created_at, Rating.AGAIN)
                    cards = dict(planner.cards, **{card.card_id: lapsed})
                    session = planner.session(planner.days[0], policy, cards,
                                              now=lapsed.due_at, revision_attempts={card.card_id: attempts})
                    with patch.object(planner.scheduler, "expected_rating_gain",
                                      side_effect=lambda state, at, alternative=alternative: 0.25 if state == alternative else 0.01):
                        expected = alternative if attempts >= threshold else card
                        self.assertEqual(session.next().card_id, expected.card_id)
                        self.assertEqual(session.used, 0)
        self.assertEqual(Options("protect_a", .95, reassess_high_yield_relearning=True).relearning_thresholds, {2: 1})

    def test_testable_relearning_threshold_boundaries(self):
        snapshot, scenario = fixture()
        testable, alternative = snapshot.cards[16:18]
        preset = next(iter(snapshot.presets.values()))
        snapshot = replace(snapshot, cards=(testable, alternative), presets={
            preset.preset_id: replace(preset, relearning_steps_seconds=(60,)),
        })
        policy = Policy(1, 1)
        for threshold, attempts, swapped in (
            (0, 0, True), (1, 0, False), (1, 1, True),
            (3, 2, False), (3, 3, True),
        ):
            with self.subTest(threshold=threshold, attempts=attempts):
                planner = RevisionPlanner(snapshot, scenario, Options(
                    "protect_ab_maximize_c", 1, .85, reassess_testable_relearning=True,
                    testable_relearning_after=threshold,
                ), grades=GoodGrades())
                lapsed = planner.scheduler.apply(testable, snapshot.created_at, Rating.AGAIN)
                cards = dict(planner.cards, **{testable.card_id: lapsed})
                session = planner.session(planner.days[0], policy, cards, now=lapsed.due_at,
                                          revision_attempts={testable.card_id: attempts})
                with patch.object(planner.scheduler, "expected_rating_gain",
                                  side_effect=lambda state, at: 0.25 if state == alternative else 0.01):
                    expected = alternative if swapped else testable
                    self.assertEqual(session.next().card_id, expected.card_id)
                    self.assertEqual(session.used, 0)

    def test_reassessment_mode_matrix(self):
        self.assertEqual(
            Options("protect_a", 1, reassess_vital_relearning=True, vital_relearning_after=4,
                    reassess_high_yield_relearning=True, high_yield_relearning_after=3,
                    reassess_testable_relearning=True, testable_relearning_after=2
                    ).relearning_thresholds,
            {1: 4, 2: 3, 3: 2},
        )
        self.assertEqual(
            Options("protect_ab", 1, 1, reassess_vital_relearning=True, vital_relearning_after=4,
                    reassess_high_yield_relearning=True, high_yield_relearning_after=3,
                    reassess_testable_relearning=True, testable_relearning_after=2
                    ).relearning_thresholds,
            {1: 4, 2: 3},
        )
        self.assertEqual(
            Options("protect_ab_maximize_c", 1, .85, reassess_testable_relearning=True,
                    testable_relearning_after=2).relearning_thresholds,
            {3: 2},
        )
        self.assertEqual(Options("protect_ab_maximize_c", 1, .85).relearning_thresholds, {})

    def test_least_work_does_not_reassess_testable(self):
        snapshot, scenario = fixture()
        testable, alternative = snapshot.cards[16:18]
        preset = next(iter(snapshot.presets.values()))
        snapshot = replace(snapshot, cards=(testable, alternative), presets={
            preset.preset_id: replace(preset, relearning_steps_seconds=(60,)),
        })
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_ab", 1, 1, reassess_testable_relearning=True,
            testable_relearning_after=1,
        ), grades=GoodGrades())
        lapsed = planner.scheduler.apply(testable, snapshot.created_at, Rating.AGAIN)
        cards = dict(planner.cards, **{testable.card_id: lapsed})
        session = planner.session(planner.days[0], Policy(1, 1), cards, now=lapsed.due_at,
                                  revision_attempts={testable.card_id: 5})
        with patch.object(planner.scheduler, "expected_rating_gain",
                          side_effect=lambda state, at: 0.9 if state == alternative else 0.01):
            self.assertEqual(session.next().card_id, testable.card_id)

    def test_protect_a_weighs_high_yield_and_testable_alternatives(self):
        snapshot, scenario = fixture()
        high_yield, high_yield_alternative = snapshot.cards[8:10]
        testable_alternative = snapshot.cards[16]
        preset = next(iter(snapshot.presets.values()))
        snapshot = replace(
            snapshot, cards=(high_yield, high_yield_alternative, testable_alternative),
            presets={preset.preset_id: replace(preset, relearning_steps_seconds=(60,))},
        )
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_a", 1, reassess_high_yield_relearning=True, high_yield_relearning_after=1,
        ), grades=GoodGrades())
        lapsed = planner.scheduler.apply(high_yield, snapshot.created_at, Rating.AGAIN)
        cards = dict(planner.cards, **{high_yield.card_id: lapsed})

        def choose(high_yield_gain, testable_gain, pending_gain=0.01):
            session = planner.session(planner.days[0], Policy(1, 1), cards, now=lapsed.due_at,
                                      revision_attempts={high_yield.card_id: 1})

            def gain(state, at):
                if state == high_yield_alternative:
                    return high_yield_gain
                if state == testable_alternative:
                    return testable_gain
                return pending_gain

            with patch.object(planner.scheduler, "expected_rating_gain", side_effect=gain):
                return session.next().card_id

        self.assertEqual(choose(0.20, 0.30), high_yield_alternative.card_id)
        self.assertEqual(choose(0.10, 0.60), testable_alternative.card_id)
        self.assertEqual(choose(0.10, 0.25), high_yield_alternative.card_id)
        self.assertEqual(choose(0.10, 0.10, pending_gain=0.50), high_yield.card_id)

    def test_testable_reassessment_preserves_the_due_card(self):
        snapshot, scenario = fixture()
        testable, alternative = snapshot.cards[16:18]
        preset = next(iter(snapshot.presets.values()))
        snapshot = replace(snapshot, cards=(testable, alternative), presets={
            preset.preset_id: replace(preset, relearning_steps_seconds=(60,)),
        })
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_ab_maximize_c", 1, .85, reassess_testable_relearning=True,
            testable_relearning_after=1,
        ), grades=GoodGrades())
        lapsed = planner.scheduler.apply(testable, snapshot.created_at, Rating.AGAIN)
        cards = dict(planner.cards, **{testable.card_id: lapsed})
        counts = {testable.card_id: 1}
        session = planner.session(planner.days[0], Policy(1, 1), cards, now=lapsed.due_at,
                                  revision_attempts=counts)
        with patch.object(planner.scheduler, "expected_rating_gain",
                          side_effect=lambda state, at: 0.25 if state == alternative else 0.01):
            self.assertEqual(session.next().card_id, alternative.card_id)
            self.assertEqual(session.used, 0)
            self.assertEqual(session.cards[testable.card_id], lapsed)
            self.assertNotIn(testable.card_id, session.seen)
            self.assertEqual(counts[testable.card_id], 1)
        tomorrow = planner.session(planner.days[1], Policy(1, 1), session.cards,
                                   revision_attempts=counts)
        with patch.object(planner.scheduler, "expected_rating_gain", return_value=0.2):
            self.assertEqual(tomorrow.next().card_id, testable.card_id)

    def test_reassessment_is_same_tier_and_strict(self):
        snapshot, scenario = fixture()
        testable, testable_alternative = snapshot.cards[16:18]
        vital = snapshot.cards[0]
        preset = next(iter(snapshot.presets.values()))
        snapshot = replace(snapshot, cards=(testable, testable_alternative, vital), presets={
            preset.preset_id: replace(preset, relearning_steps_seconds=(60,)),
        })
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_ab_maximize_c", 0, .85, reassess_testable_relearning=True,
            testable_relearning_after=1,
        ), grades=GoodGrades())
        lapsed = planner.scheduler.apply(testable, snapshot.created_at, Rating.AGAIN)
        cards = dict(planner.cards, **{testable.card_id: lapsed})

        def choose(vital_gain, testable_gain):
            session = planner.session(planner.days[0], Policy(1, 1), cards, now=lapsed.due_at,
                                      revision_attempts={testable.card_id: 1})

            def gain(state, at):
                if state == vital:
                    return vital_gain
                if state == testable_alternative:
                    return testable_gain
                return 0.01

            with patch.object(planner.scheduler, "expected_rating_gain", side_effect=gain):
                return session.next().card_id

        self.assertEqual(choose(1.0, 0.01), testable.card_id)
        self.assertEqual(choose(0.01, 0.2), testable_alternative.card_id)
        self.assertEqual(choose(0.01, 0.01), testable.card_id)

    def test_reassessment_requires_fully_optimized(self):
        snapshot, scenario = fixture()
        testable, alternative = snapshot.cards[16:18]
        preset = next(iter(snapshot.presets.values()))
        snapshot = replace(snapshot, cards=(testable, alternative), presets={
            preset.preset_id: replace(preset, relearning_steps_seconds=(60,)),
        })
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_ab_maximize_c", 1, .85, reassess_testable_relearning=True,
            testable_relearning_after=1,
        ), grades=GoodGrades())
        lapsed = planner.scheduler.apply(testable, snapshot.created_at, Rating.AGAIN)
        cards = dict(planner.cards, **{testable.card_id: lapsed})
        session = planner.session(planner.days[0], Policy(1, 1), cards, now=lapsed.due_at,
                                  revision_attempts={testable.card_id: 5},
                                  strategy=REGULAR_FSRS)
        with patch.object(planner.scheduler, "expected_rating_gain", return_value=0.9):
            self.assertEqual(session.next().card_id, testable.card_id)

    def test_testable_reassessment_validation(self):
        for invalid in (
            {"reassess_testable_relearning": 1},
            {"reassess_testable_relearning": "yes"},
            {"testable_relearning_after": -1},
            {"testable_relearning_after": 1.5},
            {"testable_relearning_after": True},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                Options("protect_ab", 1, 1, **invalid)

    def test_planner_accepts_missed_fractions_through_all_eligible_days(self):
        snapshot, scenario = fixture()
        thirty = self.planner(snapshot, scenario, missed_fraction=.30)
        all_days = self.planner(snapshot, scenario, missed_fraction=1)
        self.assertEqual(thirty.initial_allowance, int(len(thirty.days) * .30 + .5))
        self.assertEqual(all_days.initial_allowance, len(all_days.days))
        for invalid in (-.01, 1.01):
            with self.assertRaises(ValueError):
                Options("protect_a", .95, missed_fraction=invalid)

    def test_deck_preflight_and_weighted_selection(self):
        parents = {"root": None, "a": "root", "b": "root", "a1": "a"}
        decks = ("root", "a1", "b")
        self.assertEqual(resolve_deck_weights("root", decks, parents, {"a": 5}).missing_branches,
                         ("b",))
        self.assertEqual(dict(resolve_deck_weights("root", decks, parents, {"a": 5, "b": 8,
                                                                            "a1": 1}).factors),
                         {"root": 1., "a1": 1., "b": 1.6})
        self.assertEqual(dict(resolve_deck_weights("a", ("a1", "a"), parents, {"a1": 2}).factors),
                         {"a": 1., "a1": .4})
        self.assertEqual(dict(resolve_deck_weights("root", decks, parents, {},
                                                   unweighted=True).factors),
                         dict.fromkeys(decks, 1.))
        snapshot, scenario = fixture()
        cards = list(snapshot.cards)
        cards[8], cards[9] = replace(cards[8], deck_id="a1"), replace(cards[9], deck_id="b")
        snapshot = replace(snapshot, cards=(cards[0], cards[8], cards[9]))
        planner = self.planner(snapshot, scenario, deck_factors=(("a1", .3), ("b", 1.6)))
        self.assertEqual(planner.session(planner.days[0], Policy(1, 1)).next().card_id,
                         cards[9].card_id)
        report = planner._evaluate(Policy(1, 1), 1, 0).forecasts[0]
        self.assertEqual(report.tiers[0].existing.target_cards, 0.)
        self.assertNotEqual(report.recalls[1], report.weighted_recalls[1])

    def test_strategy_comparison_and_hybrid_priority(self):
        snapshot, scenario = fixture()
        cards = (snapshot.cards[0], replace(snapshot.cards[8], due_at=scenario.exam_at),
                 replace(snapshot.cards[9], due_at=scenario.exam_at))
        snapshot = replace(snapshot, cards=cards)
        scenario = replace(scenario, daily_attempt_cap=2, total_attempt_cap=2)
        planner = self.planner(snapshot, scenario)
        q = planner.session(planner.days[0], Policy(1, 1), strategy=FSRS_PLUS_OPTIMIZED)
        self.assertEqual(q.next().card_id, cards[0].card_id)
        q.rate(q.next(), Rating.GOOD)
        self.assertIn(q.next().card_id, (cards[1].card_id, cards[2].card_id))
        comparison = compare_strategies(planner)
        results = {name: alternative.forecasts[0] for name, alternative in comparison.results}
        self.assertEqual(results[NO_REVIEWS].attempts, 0)
        self.assertEqual(results[REGULAR_FSRS].attempts, 1)
        self.assertEqual(results[FSRS_PLUS_OPTIMIZED].attempts, 2)
        self.assertEqual(results[FULLY_OPTIMIZED].attempts, 2)
        self.assertAlmostEqual(comparison.optimizer_lift,
                               sum(results[FULLY_OPTIMIZED].recalls) - sum(results[REGULAR_FSRS].recalls))

    def test_explicit_new_tiers_filter_every_strategy(self):
        snapshot, scenario = fixture()
        ids = [0, 1, 8, 9, 16, 17]
        cards = [replace(snapshot.cards[i], due_at=scenario.exam_at) for i in ids]
        cards = tuple(planner_tests.PlannerTests.as_new(card) if i % 2 else card
                      for i, card in enumerate(cards))
        snapshot = replace(snapshot, cards=cards)
        scenario = replace(scenario, daily_attempt_cap=8, new_card_policy=NewCardPolicy("capped", 3))
        options = Options("protect_ab_maximize_c", 0, 0, allowed_new_tiers=(1, 2),
                          additional_new_tiers=(1, 2), regular_new_per_day=3,
                          search_rollouts=1, validation_rollouts=1)
        planner = RevisionPlanner(snapshot, scenario, options, grades=GoodGrades())
        comparison = compare_strategies(planner)
        for name, alternative in comparison.results:
            with self.subTest(strategy=name):
                starts = [tier.new.cards for tier in alternative.forecasts[0].tiers]
                self.assertEqual(starts, [0, 0, 0] if name == NO_REVIEWS else [1, 1, 0])
        no_new = RevisionPlanner(snapshot, scenario, replace(options, allowed_new_tiers=()),
                                 grades=GoodGrades())
        for _, alternative in compare_strategies(no_new).results:
            self.assertEqual([tier.new.cards for tier in alternative.forecasts[0].tiers], [0, 0, 0])
        with self.assertRaisesRegex(ValueError, "Enable new cards"):
            replace(options, new_minimum_recalls=(0., 0., 1.))

    def test_reverse_search_preserves_caps_and_joint_targets(self):
        snapshot, scenario = fixture()
        days = self.planner(snapshot, scenario).days[:3]
        scenario = replace(scenario, allowed_study_dates=days, daily_attempt_cap=None,
                           daily_attempt_caps=dict(zip(days, (2, 8, 8), strict=False)), total_attempt_cap=7)
        planner = self.planner(snapshot, scenario, c_floor=.90,
                               coverage_minimum_recalls=(0., 999., 0.))
        result = find_daily_workload(planner, (5, 7), max_points=1)
        self.assertEqual(result.status, "partial")
        self.assertIsNone(result.best)
        forecast = result.points[0].plan.adaptive.forecasts[0]
        self.assertLessEqual(forecast.attempts, 7)
        self.assertFalse(forecast.tiers[2].existing_protected)
        self.assertEqual(forecast.joint_success_with_c_target, 0)
        self.assertEqual(forecast.tiers[1].coverage_requirement.status, "shortfall")
        capped = self.planner(snapshot, replace(scenario, allowed_study_dates=days[:1]))
        forecast = find_daily_workload(capped, (5,)).best.plan.adaptive.forecasts[0]
        self.assertLessEqual(forecast.attempts, 2)

    def test_reverse_search_uses_c_target_as_threshold_without_protection(self):
        snapshot, scenario = fixture()
        snapshot = replace(snapshot, cards=snapshot.cards[16:])
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_ab_maximize_c", .95, .85, c_floor=.90, search_rollouts=1,
            validation_rollouts=1, attempt_seconds=60,
        ), grades=GoodGrades())
        result = find_daily_workload(planner, (0, 8))
        low, high = result.points
        self.assertTrue(low.plan.adaptive.passed_validation)
        self.assertFalse(low.plan.adaptive.forecasts[0].tiers[2].existing_protected)
        self.assertEqual(low.plan.adaptive.forecasts[0].joint_success_with_c_target, 0)
        self.assertFalse(low.passed)
        self.assertFalse(high.plan.adaptive.forecasts[0].tiers[2].existing_protected)
        self.assertEqual(high.plan.adaptive.forecasts[0].joint_success_with_c_target, 1)
        self.assertTrue(high.passed)
        self.assertEqual(result.best.daily_cap, 8)

    def test_reverse_search_protects_c_when_configured(self):
        snapshot, scenario = fixture()
        snapshot = replace(snapshot, cards=snapshot.cards[16:])
        options = Options("protect_ab", .95, .85, c_floor=.90, search_rollouts=1,
                          validation_rollouts=1, attempt_seconds=60)
        unprotected = find_daily_workload(
            RevisionPlanner(snapshot, scenario, options, grades=GoodGrades()), (8,)
        ).points[0]
        forecast = unprotected.plan.adaptive.forecasts[0]
        self.assertFalse(forecast.tiers[2].existing_protected)
        self.assertEqual(forecast.joint_success_with_c_target, 0)
        self.assertFalse(unprotected.passed)
        planner = RevisionPlanner(snapshot, scenario, replace(options, protect_c=True),
                                  grades=GoodGrades())
        point = find_daily_workload(planner, (8,)).points[0]
        forecast = point.plan.adaptive.forecasts[0]
        self.assertTrue(forecast.tiers[2].existing_protected)
        self.assertIsNone(forecast.joint_success_with_c_target)
        self.assertGreater(forecast.attempts, 0)
        self.assertTrue(point.passed)

    def test_reverse_search_honors_date_overrides(self):
        snapshot, scenario = fixture()
        planner = self.planner(snapshot, scenario)
        days = planner.days
        scenario = replace(scenario, daily_attempt_cap=None,
                           daily_attempt_caps={day: 2 for day in days})
        from revision_planner.search import _bounded_scenario
        bounded = _bounded_scenario(scenario, 5, {days[0]: 8})
        self.assertEqual(bounded.daily_attempt_caps[days[0]], 8)
        self.assertEqual(bounded.daily_attempt_caps[days[1]], 5)

    def test_plan_uses_fixed_day_one_policy(self):
        snapshot, scenario = fixture()
        planner = self.planner(snapshot, scenario, fixed_protection_quota=.5)
        plan = planner.plan()
        self.assertEqual(plan.adaptive.policy, Policy(1, .5, 1.))
        self.assertEqual(plan.candidates_evaluated, 1)

    def test_find_latest_start_can_project_regular_study_from_same_snapshot(self):
        snapshot, scenario = fixture()
        planner = self.planner(snapshot, scenario)
        dates = planner.days[:3]
        no_study = find_revision_start(planner, dates, 0)
        projected = find_revision_start(planner, dates, 0, pre_revision="regular_fsrs",
                                        pre_revision_daily_cap=8)
        self.assertEqual(projected.best.value, dates[-1])
        self.assertEqual(projected.best.plan.adaptive.forecasts[0].attempts, 0)
        self.assertGreater(sum(projected.best.plan.adaptive.forecasts[0].recalls),
                           sum(no_study.best.plan.adaptive.forecasts[0].recalls))
        self.assertEqual(planner.snapshot, snapshot)

    def test_absolute_acquisition_and_new_percentage_are_distinct(self):
        snapshot, scenario = fixture()
        new = planner_tests.PlannerTests.as_new(snapshot.cards[0])
        snapshot = replace(snapshot, cards=(new, *snapshot.cards[1:]))
        scenario = replace(scenario, new_card_policy=NewCardPolicy("capped", 1))
        planner = self.planner(snapshot, scenario, new_minimum_recalls=(.8, 0., 0.))
        result = planner.plan().adaptive
        self.assertTrue(result.passed_validation)
        self.assertEqual(result.forecasts[0].tiers[0].new_requirement.target_cards, .8)
        self.assertEqual(result.forecasts[0].tiers[0].new.cards, 1)
        self.assertEqual(result.forecasts[0].tiers[0].untouched_cards, 0)

    def test_secondary_estimates_share_the_primary_constraints(self):
        snapshot, scenario = fixture()
        new = planner_tests.PlannerTests.as_new(snapshot.cards[0])
        snapshot = replace(snapshot, cards=(new, *snapshot.cards[1:]))
        scenario = replace(scenario, new_card_policy=NewCardPolicy("optimizer_decides", 0))
        planner = self.planner(snapshot, scenario)
        result = max_new_intake(planner, (0, 1))
        self.assertEqual(result.best.value, 0)
        self.assertEqual(result.best.expected_new_starts, 0)
        optimized = self.planner(snapshot, scenario, maximize_new_starts=True)
        self.assertEqual(max_new_intake(optimized, (0, 1)).best.expected_new_starts, 1)
        self.assertEqual(catch_up_workload(planner, 4, (0, 4)).additional_daily_capacity, 0)
        frontier = start_workload_frontier(planner, planner.days[:2], (0, 4))
        self.assertEqual([cap for cap, _ in frontier], [0, 4])
        self.assertTrue(all(result.best.value == planner.days[1] for _, result in frontier))

    def test_committed_ledger_retries_undo_and_actual_session_clock(self):
        snapshot, scenario = fixture()
        planner = self.planner(snapshot, scenario)
        day = planner.days[0]
        attempt = CommittedReview("r1", snapshot.cards[0].card_id, day, 1, 38, True)
        followup = CommittedReview("r2", attempt.card_id, day, 1, 15)
        progress = Progress.from_committed([attempt, attempt, followup], today=day,
                                           eligible_days=planner.days, undone_ids={"r2"})
        self.assertEqual(progress.attempts_today, 1)
        self.assertEqual(progress.seconds_today, 38)
        self.assertEqual(progress.newly_started_ids, {attempt.card_id})
        self.assertEqual(progress.attended, {day})
        undone = Progress.from_committed([attempt, attempt, followup], today=day,
                                         eligible_days=planner.days, undone_ids={"r1", "r2"})
        self.assertEqual(undone.attempts_today, 0)
        self.assertEqual(undone.newly_started_ids, frozenset())
        planner = RevisionPlanner(snapshot, scenario, planner.options, progress=progress,
                                  grades=GoodGrades())
        now = snapshot.created_at + timedelta(minutes=5)
        self.assertIsNone(planner.session(day, Policy(1, 1), now=now,
                                          session_end_at=now + timedelta(seconds=5)).next())

