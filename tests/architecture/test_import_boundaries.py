"""Import-boundary tests: the library stays standalone and read-only."""

from __future__ import annotations

import ast
from pathlib import Path

import fsrs_exam_optimizer

SRC = Path(fsrs_exam_optimizer.__file__).resolve().parent
FORBIDDEN_ROOT_MODULES = (
    "sqlalchemy",
    "sqlite3",
    "exam_revision",
    "fsrs_cards",
    "psycopg",
    "alembic",
)


def _sources() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            modules.add(node.module)
    return modules


def _root(module: str) -> str:
    return module.split(".", 1)[0]


def test_no_application_or_storage_imports() -> None:
    offenders: list[str] = []
    for path in _sources():
        for module in _imported_modules(path):
            if _root(module) in FORBIDDEN_ROOT_MODULES:
                offenders.append(f"{path.relative_to(SRC)}: {module}")
    assert offenders == []


def test_fsrs_core_imports_are_confined_to_adapters() -> None:
    offenders: list[str] = []
    for path in _sources():
        if "adapters" in path.relative_to(SRC).parts:
            continue
        for module in _imported_modules(path):
            if _root(module) == "fsrs_core":
                offenders.append(f"{path.relative_to(SRC)}: {module}")
    assert offenders == []


def test_no_write_or_persistence_call_sites() -> None:
    offenders: list[str] = []
    for path in _sources():
        text = path.read_text(encoding="utf-8")
        for token in ("open(", "Path(", ".write_text(", ".write_bytes("):
            if token in text:
                offenders.append(f"{path.relative_to(SRC)}: {token}")
    assert offenders == []
