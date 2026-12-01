"""Run the planner regression suite from an installed wheel."""

import unittest
from pathlib import Path


def main() -> int:
    package = Path(__file__).resolve().parent
    suite = unittest.defaultTestLoader.discover(
        str(package / "_tests"), top_level_dir=str(package.parent)
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.testsRun and result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
