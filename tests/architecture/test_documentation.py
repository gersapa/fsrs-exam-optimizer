"""Release metadata and documentation-index invariants."""

from __future__ import annotations

import tomllib
from pathlib import Path

from fsrs_exam_optimizer import __version__

_ROOT = Path(__file__).resolve().parents[2]


def _pyproject() -> dict[str, object]:
    return tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_package_version_matches_pyproject() -> None:
    project = _pyproject()["project"]
    assert isinstance(project, dict)
    assert __version__ == project["version"]


def test_supported_python_and_fsrs_dependency_are_declared() -> None:
    project = _pyproject()["project"]
    assert isinstance(project, dict)
    assert project["requires-python"] == ">=3.11"
    dependencies = project["dependencies"]
    assert isinstance(dependencies, list)
    assert "fsrs-full>=0.4.1,<0.5" in dependencies


def test_changelog_records_the_current_version() -> None:
    changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{__version__}]" in changelog


def test_project_metadata_declares_repository_and_typed_classifier() -> None:
    project = _pyproject()["project"]
    assert isinstance(project, dict)
    classifiers = project["classifiers"]
    assert isinstance(classifiers, list)
    assert "Typing :: Typed" in classifiers
    urls = _pyproject()["project"]["urls"]
    assert isinstance(urls, dict)
    assert urls["Repository"].endswith("fsrs-exam-optimizer")


def test_every_document_is_reachable_from_the_documentation_index() -> None:
    docs = _ROOT / "docs"
    index = (docs / "README.md").read_text(encoding="utf-8")
    missing = [
        path.relative_to(docs).as_posix()
        for path in sorted(docs.rglob("*.md"))
        if path != docs / "README.md"
        and path.relative_to(docs).as_posix() not in index
    ]
    assert missing == []
