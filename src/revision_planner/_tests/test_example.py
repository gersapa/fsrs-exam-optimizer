"""Compare the documented workflow with the original simulator shipment."""

import unittest

from revision_planner.example import run_example


class ExampleTests(unittest.TestCase):
    def test_forward_comparison_reverse_search_and_advisory_rating(self):
        report = run_example()
        self.assertEqual(report["memory_engine"], "0.4.1")
        self.assertEqual(report["eligible_days"], [
            "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"
        ])
        self.assertEqual(report["tier_sizes"], (4, 4, 4))
        self.assertTrue(report["forecast_passed"])
        for actual, expected in zip(
            report["expected_recalls_by_tier"],
            (3.6118980619898124, 3.5067032649752496, 3.9632475676862526),
            strict=True,
        ):
            self.assertAlmostEqual(actual, expected, places=6)
        self.assertEqual(report["expected_attempts"], 17)
        self.assertEqual(report["policy_attempts"], {
            "no_reviews": 0,
            "regular_fsrs": 41 / 3,
            "fsrs_plus_optimized": 21,
            "fully_optimized": 17,
        })
        self.assertEqual(report["tested_daily_caps"], [0, 2, 4, 6])
        self.assertEqual(report["passing_daily_cap"], 2)
        self.assertEqual(report["rated_card"], "00000000-0000-0000-0000-000000000009")
        self.assertEqual(report["attempts_after_rating"], 1)
