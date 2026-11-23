"""Packaging contracts: the package must advertise its inline type information."""

from __future__ import annotations

from pathlib import Path

import fsrs_exam_optimizer


def test_package_ships_a_py_typed_marker() -> None:
    package_dir = Path(fsrs_exam_optimizer.__file__).resolve().parent
    marker = package_dir / "py.typed"
    assert marker.is_file()
    assert marker.read_bytes() == b""
