"""Native-engine integration checks. Run with python -B -m unittest -v tests.test_revision_planner."""
import unittest
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

from revision_planner import (
    CardState,
    NewCardPolicy,
    Options,
    Policy,
    Progress,
    Rating,
    RevisionPlanner,
)
from revision_planner.rollout_cache import RolloutCache

from .fixtures import GoodGrades, fixture


class PlannerTests(unittest.TestCase):
    def test_shared_prefix_restores_counts_cards_and_forecasts(self):
        snapshot, scenario = fixture()
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_ab_maximize_c", .95, .85, reassess_vital_relearning=True,
            vital_relearning_after=1,
        ))
        prefix_cache = RolloutCache()
        planner._rollout(Policy(4, 1), frozenset(), 194, prefix_cache=prefix_cache)

        def forecast(cache):
            cards, counts, checkpoints = {}, {}, {}
            result = planner._rollout(
                Policy(3, 1, b_protection_start=4), frozenset({planner.days[-1]}), 194,
                checkpoints=checkpoints, final_cards=cards, final_attempt_counts=counts,
                prefix_cache=cache,
            )
            return result, checkpoints, cards, counts

        expected = forecast(None)
        with patch.object(planner, "session", wraps=planner.session) as session:
            self.assertEqual(forecast(prefix_cache), expected)
            self.assertEqual(session.call_count, len(planner.days) - 3)

    def test_shared_prefix_storage_evicts_old_changes(self):
        cache = RolloutCache(max_days=2, max_changes=3)
        cache.store("a", {"first": None, "second": None}, ())
        cache.store("b", {"third": None}, ())
        cache.store("c", {"fourth": None, "fifth": None}, ())
        self.assertIsNone(cache.get("a"))
        self.assertEqual(cache.changes, 3)
        self.assertEqual(tuple(cache.days), ("b", "c"))

    @staticmethod
    def as_new(card):
        return replace(card, state=CardState.NEW, step=0, stability=None,
                       difficulty=None, last_review_at=None, reps=0)

    def test_untouched_new_card_does_not_raise_existing_target(self):
        snapshot, scenario = fixture()
        new = self.as_new(snapshot.cards[0])
        snapshot = replace(snapshot, cards=(new, *snapshot.cards[1:]))
        planner = RevisionPlanner(snapshot, replace(scenario, total_attempt_cap=0),
                                  Options("protect_a", .85), grades=GoodGrades())
        result = planner._evaluate(Policy(1, 1), 1, 0)
        tier_a = result.forecasts[0].tiers[0]
        self.assertTrue(result.passed_validation)
        self.assertEqual(tier_a.existing.cards, 7)
        self.assertAlmostEqual(tier_a.existing.target_cards, 5.95)
        self.assertAlmostEqual(tier_a.existing.expected_recalls, 6.0435, places=4)
        self.assertEqual(tier_a.new.status, "no_new_cards_started")
        self.assertEqual(tier_a.untouched_cards, 1)

    def test_new_learning_is_counted_once_and_cannot_mask_existing_shortfall(self):
        snapshot, scenario = fixture()
        new = self.as_new(snapshot.cards[0])
        snapshot = replace(snapshot, cards=(new, *snapshot.cards[1:]))
        scenario = replace(scenario, new_card_policy=NewCardPolicy("capped", 1))
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_a", .95, weights=(100, 5, 2), additional_new_tiers=(1,),
        ), grades=GoodGrades())
        protected = planner.session(planner.days[0], Policy(1, 1)).next()
        self.assertIn(protected.card_id, planner.scheduler.existing_ids)
        session = planner.session(planner.days[0], Policy(7, 1))
        self.assertEqual(session.next().card_id, new.card_id)
        opening_recall = session.existing_recall[1]
        child = session.rate(session.next(), Rating.GOOD)
        self.assertEqual(child.state, CardState.LEARNING)
        self.assertEqual(session.new_counts[1], 1)
        self.assertEqual(session.existing_recall[1], opening_recall)
        while (attempt := session.next()) is not None:
            session.rate(attempt, Rating.GOOD)
        self.assertEqual(session.new_counts[1], 1)
        self.assertEqual(session.existing_recall[1], opening_recall)
        self.assertGreater(planner._outcome(session.cohorts, session.used)[2][0], 0)

    def test_replan_reports_existing_pass_and_new_shortfall_separately(self):
        snapshot, scenario = fixture()
        new = self.as_new(snapshot.cards[0])
        options = Options("protect_a", .95)
        opening = RevisionPlanner(snapshot, scenario, options, grades=GoodGrades())
        child = opening.scheduler.apply(new, snapshot.created_at, Rating.GOOD)
        still_new = self.as_new(snapshot.cards[1])
        snapshot = replace(snapshot, created_at=snapshot.created_at + timedelta(days=1),
                           cards=(child, still_new, *(replace(c, stability=100)
                                                      for c in snapshot.cards[2:])))
        scenario = replace(scenario, total_attempt_cap=0)
        progress = Progress(newly_started_ids=frozenset({new.card_id}))
        planner = RevisionPlanner(snapshot, scenario, options, progress=progress, grades=GoodGrades())
        alternative = planner._evaluate(Policy(1, 1), 1, 0)
        tier_a = alternative.forecasts[0].tiers[0]
        self.assertTrue(alternative.passed_validation)
        self.assertEqual(tier_a.existing.status, "met")
        self.assertEqual(tier_a.existing.cards, 6)
        self.assertEqual(tier_a.new.cards, 1)
        self.assertAlmostEqual(tier_a.new.target_cards, .95)
        self.assertEqual(tier_a.new.status, "shortfall")
        self.assertEqual(tier_a.untouched_cards, 1)
        self.assertAlmostEqual(alternative.forecasts[0].recalls[0],
                               tier_a.existing.expected_recalls + tier_a.new.expected_recalls)
        undone = replace(snapshot, cards=(new, *snapshot.cards[1:]))
        with self.assertRaisesRegex(ValueError, "undone"):
            RevisionPlanner(undone, scenario, options, progress=progress, grades=GoodGrades())
        reconciled = RevisionPlanner(undone, scenario, options, grades=GoodGrades())
        outcome = reconciled._evaluate(Policy(1, 1), 1, 0).forecasts[0].tiers[0]
        self.assertEqual(outcome.existing.cards, 6)
        self.assertEqual(outcome.new.status, "no_new_cards_started")
        self.assertEqual(outcome.untouched_cards, 2)

    def test_same_tier_targets_apply_independently_to_a_b_and_c(self):
        snapshot, scenario = fixture()
        options = Options("protect_ab_maximize_c", .95, .85, c_floor=.90)
        opening = RevisionPlanner(snapshot, scenario, options, grades=GoodGrades())
        started = [self.as_new(snapshot.cards[i]) for i in (0, 8, 16)]
        late = scenario.exam_at - timedelta(minutes=10)
        children = {
            started[0].card_id: opening.scheduler.apply(started[0], late, Rating.EASY),
            started[1].card_id: opening.scheduler.apply(started[1], snapshot.created_at, Rating.AGAIN),
            started[2].card_id: opening.scheduler.apply(started[2], snapshot.created_at, Rating.GOOD),
        }
        snapshot = replace(snapshot, created_at=late, cards=tuple(
            children[c.card_id] if c.card_id in children else replace(c, stability=100)
            for c in snapshot.cards
        ))
        scenario = replace(scenario, total_attempt_cap=0)
        planner = RevisionPlanner(snapshot, scenario, options,
                                  progress=Progress(newly_started_ids=frozenset(children)),
                                  grades=GoodGrades())
        result = planner._evaluate(Policy(1, 1), 1, 0)
        self.assertTrue(result.passed_validation)
        a, b, c = result.forecasts[0].tiers
        self.assertEqual([t.existing.status for t in (a, b, c)], ["met"] * 3)
        self.assertEqual([t.new.status for t in (a, b, c)], ["met", "shortfall", "shortfall"])
        self.assertEqual([t.new.target_cards for t in (a, b, c)], [.95, .85, .90])
        self.assertEqual([t.existing_protected for t in (a, b, c)], [True, True, False])

    def test_tier_without_existing_cards_skips_its_floor(self):
        snapshot, scenario = fixture()
        no_a = replace(snapshot, cards=tuple(
            self.as_new(card) if card.user_priority == 1 else card
            for card in snapshot.cards))
        planner = RevisionPlanner(no_a, scenario, Options("protect_ab", .95, .85))
        self.assertEqual(planner.floors, {2: .85 * 8})
        self.assertIsNotNone(planner.plan())

    def test_protect_c_without_existing_cards_skips_tier_c(self):
        snapshot, scenario = fixture()
        no_c = replace(snapshot, cards=tuple(
            self.as_new(card) if card.user_priority == 3 else card
            for card in snapshot.cards))
        planner = RevisionPlanner(no_c, scenario, Options(
            "protect_ab_maximize_c", .95, .85, c_floor=.90, protect_c=True))
        self.assertEqual(planner.floors, {1: .95 * 8, 2: .85 * 8})
        self.assertIsNotNone(planner.plan())

    def test_no_existing_cards_anywhere_still_plans(self):
        snapshot, scenario = fixture()
        blank = replace(snapshot, cards=tuple(self.as_new(card) for card in snapshot.cards))
        planner = RevisionPlanner(blank, scenario, Options("protect_ab", .95, .85))
        self.assertEqual(planner.floors, {})
        self.assertIsNotNone(planner.plan())

    def test_modes_risk_and_reproducibility(self):
        snapshot, scenario = fixture()
        for mode in ("protect_a", "protect_ab", "protect_ab_maximize_c"):
            with self.subTest(mode=mode):
                options = Options(mode, .88, .84, missed_fraction=.2,
                                  search_rollouts=1, validation_rollouts=2)
                planner = RevisionPlanner(snapshot, scenario, options, grades=GoodGrades())
                plan = planner.plan()
                self.assertEqual(plan, planner.plan())
                self.assertEqual(plan.initial_miss_allowance, 1)
                self.assertEqual(plan.day_one.policy.protection_start, 1)
                self.assertEqual([f.pattern for f in plan.adaptive.forecasts],
                                 ["full", "scattered", "final"])
                self.assertTrue(plan.adaptive.passed_validation)
                self.assertLessEqual(plan.adaptive.forecasts[2].attempts, 40)
                if mode == "protect_ab":
                    self.assertLess(plan.adaptive.forecasts[0].attempts, 48)
                else:
                    baseline_c = sum(planner.scheduler.recall(c) for c in snapshot.cards if c.user_priority == 3)
                    self.assertGreater(plan.adaptive.forecasts[0].recalls[2], baseline_c)

    def test_follow_up_counts_and_survives_missed_day(self):
        snapshot, scenario = fixture()
        scenario = replace(scenario, daily_attempt_cap=1)
        planner = RevisionPlanner(snapshot, scenario, Options("protect_a", .95), grades=GoodGrades())
        first = planner.session(planner.days[0], Policy(1, 1))
        action = first.next()
        self.assertEqual(first.next(), action)
        updated = first.rate(action, Rating.AGAIN)
        self.assertEqual(updated.state, CardState.RELEARNING)
        self.assertEqual(first.used, 1)
        self.assertIsNone(first.next())
        with self.assertRaises(ValueError):
            first.rate(action, Rating.GOOD)
        later = planner.session(planner.days[2], Policy(1, 1), first.cards)
        self.assertEqual(later.next().card_id, action.card_id)

    def test_new_admission_and_weighted_preferences(self):
        snapshot, scenario = fixture()
        for weights, chosen in [((9, 5, 2), 2), ((9, 2, 5), 3)]:
            planner = RevisionPlanner(snapshot, scenario, Options("protect_a", 0, weights=weights),
                                      grades=GoodGrades())
            self.assertEqual(planner.session(planner.days[0], Policy(1, 1)).next().tier, chosen)
        new = replace(snapshot.cards[-1], state=CardState.NEW, step=0,
                      stability=None, difficulty=None, last_review_at=None, reps=0)
        snapshot = replace(snapshot, cards=(*snapshot.cards[:-1], new))
        scenario = replace(scenario, new_card_policy=NewCardPolicy("capped", 1))
        planner = RevisionPlanner(snapshot, scenario, Options("protect_a", 0),
                                  grades=GoodGrades())
        session = planner.session(planner.days[0], Policy(1, 1))
        while (action := session.next()) is not None:
            session.rate(action, Rating.GOOD)
        self.assertLessEqual(session.used, 8)
        self.assertGreater(session.cards[new.card_id].reps, 0)

    def test_resume_keeps_original_calendar_and_consumed_capacity(self):
        snapshot, scenario = fixture()
        start = snapshot.created_at
        snapshot = replace(snapshot, created_at=start+timedelta(days=2, hours=1))
        progress = Progress(missed=frozenset({start.date()}), attempts_today=7,
                            attempts_by_tier_today=(5, 2, 0), seconds_today=84)
        planner = RevisionPlanner(snapshot, scenario, Options("protect_a", .95, missed_days=2),
                                  progress=progress, grades=GoodGrades())
        self.assertEqual(planner.remaining, 1)
        self.assertNotIn(planner.current_day, planner.risk_days)
        session = planner.session(planner.current_day, Policy(1, 1))
        self.assertEqual(session.cap, 1)
        self.assertEqual(session.now, snapshot.created_at)

    def test_final_loss_prefix_matches_separate_replay(self):
        snapshot, scenario = fixture()
        planner = RevisionPlanner(snapshot, scenario, Options(
            "protect_ab_maximize_c", .88, .84, missed_days=2,
        ))
        policy = Policy(2, .75)
        checkpoints = {}
        planner._rollout(policy, frozenset(), 193, checkpoints=checkpoints)
        absent = planner._absences("final", 2, 193)
        self.assertEqual(checkpoints[len(planner.days)-2],
                         planner._rollout(policy, absent, 193))

    def test_reports_unmet_floors_without_relaxation(self):
        snapshot, scenario = fixture()
        planner = RevisionPlanner(snapshot, replace(scenario, total_attempt_cap=0),
                                  Options("protect_ab", .95, .85, search_rollouts=1, validation_rollouts=1))
        result = planner.plan().adaptive
        self.assertFalse(result.passed_validation)
        self.assertGreater(result.forecasts[0].shortfalls[0], 0)
        self.assertEqual(result.forecasts[0].attempts, 0)


if __name__ == "__main__":
    unittest.main()
