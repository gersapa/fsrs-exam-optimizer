---
title: "ADR-0031 — Sibling pins updated to fsrs-full 0.4.1"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0031 — Sibling pins updated to `fsrs-full` 0.4.1

- **Status:** Accepted (2026-11-23)
- **Supersedes in part:** ADR-0027 (pin values), ADR-0028/ADR-0021 (dependency floor).
  Those records remain historical.

## Context

ADR-0012's fuzz sensitivity preview requires a **seedable** interval draw. `fsrs-full` already
supported `fuzz_draw` natively, but the public `SchedulerEngine`/`RustFsrsEngine.review` wrapper
hard-coded it to `None`, so the draw could not be reproduced. Reimplementing the fuzz range in
the optimizer would duplicate FSRS logic (INV-2), so a sibling change was requested.

That change landed in `fsrs-full` 0.4.1:

- feature commit `a95137a`; `master` @ `5e3910e`;
- keyword-only `fuzz_draw: float | None = None` on the port and Rust engine, forwarded to the
  native handle; out-of-range draws raise `ValidationError`;
- the reference py-fsrs engine fails closed when a draw is supplied;
- sibling evidence: 538 passed / 1 skipped, parity 318 passed / 1 skipped, mypy and ruff clean.

This repository verified against 0.4.1 before adopting it: the full suite passed, a fixed draw
reproduced exactly, `fuzzing=False` ignored the draw, and the adapter matched the engine. The
fuzz preview (SLICE-14) is implemented against this version.

## Decision

Adopt `fsrs-full` **0.4.1 at `5e3910e`** as the verified engine pin and raise the declared
dependency floor to `fsrs-full>=0.4.1,<0.5`.

- The upper bound stays `<0.5`.
- 0.4.0 is no longer the supported floor because it cannot run the advertised fuzz preview.
  A 0.4.0 environment can still use the primary deterministic path, but the preview fails with
  `UnsupportedCapability`.
- `fsrs_cards` remains at its existing pin (`37ba588` documented; `7ac9307` checkout) until a
  separate app re-pin is approved.

## Evidence

- Sibling: `5e3910e`, 0.4.1; `a95137a` feature; 538/1 and 318/1 suites, mypy/ruff clean.
- This repository: 542 non-performance tests and 6 slow performance tests pass; ruff and mypy
  clean; parity includes the seeded fuzz draw and both retrievability paths.
- Record: [`../tasks/slices/2026-11-23-SIBLING-PIN-01-0-4-1.md`](../tasks/slices/2026-11-23-SIBLING-PIN-01-0-4-1.md).

## Consequences

- The fuzz sensitivity preview is a supported public capability.
- The dependency floor change is breaking for an environment pinned to 0.4.0; this is
  intentional and recorded here rather than silently changed.
- Prior evidence records that cite 0.4.0 remain accurate as historical evidence and are not
  rewritten.
- Any app lockfile must resolve `fsrs-full` inside `>=0.4.1,<0.5` when it adopts the preview.
