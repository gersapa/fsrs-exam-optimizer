"""Scaffold smoke test: the package imports and reports its version."""

import fsrs_exam_optimizer


def test_package_imports_and_exposes_version() -> None:
    assert fsrs_exam_optimizer.__version__ == "0.1.0"
