"""Measure the five-rollout GATE-1B Python allocation peak.

Run from the repository root:

    uv run python scripts/measure_gate1b_memory.py

The fixture and options match the primary GATE-1B test. ``tracemalloc`` sees
Python allocations only; native Rust memory is outside its view.
"""

from __future__ import annotations

import json
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fsrs_exam_optimizer import compare_policies  # noqa: E402
from tests.performance.test_four_policy_benchmark import (  # noqa: E402
    ROLLOUTS,
    SEED,
    _options,
    benchmark_scenario,
    staggered_snapshot,
)


def main() -> int:
    snapshot = staggered_snapshot()
    scenario = benchmark_scenario()
    options = _options(ROLLOUTS)

    tracemalloc.start()
    started = time.perf_counter()
    comparison = compare_policies(snapshot, scenario, options=options)
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    summary = {
        "rollouts": ROLLOUTS,
        "seed": SEED,
        "elapsed_seconds": round(elapsed, 1),
        "peak_python_mib": round(peak / (1024 * 1024), 1),
        "policy_results": {
            result.policy.value: {
                "weighted_recall": round(result.weighted_recall, 3),
                "attempts_used": result.attempts_used,
            }
            for result in comparison.policy_results
        },
        "optimized_vs_regular": round(
            comparison.comparisons["optimized_vs_regular"].difference, 3
        ),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
