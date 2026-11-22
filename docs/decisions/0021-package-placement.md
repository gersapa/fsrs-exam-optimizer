---
title: "ADR-0021 — Package placement, language, and distribution"
status: "Proposed"
date: "2026-11-22"
---

# ADR-0021 — Package placement, language, and distribution

- **Status:** Proposed
- **Date:** 2026-11-22

## Context

The original question was where the optimizer should live. The owner has since designated
this repository (`D:\_Projects\fsrs-exam-optimizer`) as the replacement for `exam_revision`.

## Recommendation

A Python package in this repository, reusing `fsrs_core` from the local `fsrs-full` checkout.
Package name, import name, semver policy, and publishing channel remain open.

## Consequences

- Local editable sibling paths during development; pinned commits in CI.
- Distribution must not require the application repository at runtime.
