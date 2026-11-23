---
title: "Sibling change request — expose a seedable fuzz draw in fsrs-full"
summary: "Landed in fsrs-full 0.4.1 (5e3910e); unblocked the ADR-0012 fuzz sensitivity preview."
status: "Landed (2026-11-23)"
date: "2026-11-23"
---

# Sibling change request — expose a seedable fuzz draw in `fsrs-full`

- **Requested of:** `D:\_Projects\Kuremo\fsrs-full`.
- **Status:** **Landed in 0.4.1**, feature commit `a95137a`, master `5e3910e`; the sibling suite
  reports 538 passed / 1 skipped, parity 318 passed / 1 skipped, mypy and ruff clean.
- **Requested by:** `fsrs-exam-optimizer`, ADR-0012 follow-up; implemented in SLICE-14.
- **Why this repository cannot make it:** both siblings are read-only for this project
  ([`CLAUDE.md`](../../CLAUDE.md), ADR-0023). This document is the request; no sibling file was
  modified from this repository.
- **Blocks:** ADR-0012 Option 4 — resolved. The documented sibling pin remains `70d897e`/0.4.0
  pending owner approval; the preview is verified against 0.4.1.

## Verified current state (2026-11-23)

The native layer already supports an injected draw; only the public Python wrapper hides it.

| Location | Finding |
|---|---|
| `crates/fsrs-full-core/src/fuzz.rs:109-123` | `apply_fuzz(interval_days, maximum_interval, draw: Option<f64>)` accepts an injected uniform draw; `None` uses the crate RNG. |
| `crates/fsrs-full-core/src/fuzz.rs:40-59` | `fuzz_range` is the py-fsrs draw range; `fuzz_bounds` (76-99) is a different FSRS Helper primitive and is **not** a substitute. |
| `src/fsrs_core/_native.pyi:58-72` | Free `review(...)` exposes `fuzz_draw: float \| None = None`. |
| `src/fsrs_core/_native.pyi:120-130` | `NativeScheduler.review(..., enable_fuzzing, fuzz_draw: float \| None = None)`. |
| `src/fsrs_core/adapters/fsrs/engine.py:167-193` | `RustFsrsEngine.review` passes `None` as the draw: `handle.review(..., fuzzing, None)`. |
| `src/fsrs_core/ports/scheduler_engine.py:24-35` | The `SchedulerEngine` protocol exposes `fuzzing` but not `fuzz_draw`. |
| `src/fsrs_core/adapters/fsrs/reference_engine.py:44-75` | The py-fsrs reference engine has no injectable draw (py-fsrs uses global randomness). |
| `src/fsrs_core/application/review_service.py:163` | The app calls `review(...)` without a draw; the default must preserve behavior. |

**Consequence:** the optimizer's adapter forces `fuzzing=False`
(`src/fsrs_exam_optimizer/adapters/fsrs.py:180`). Turning fuzzing on would use an unseedable
crate RNG, so the same seed, snapshot, and options would not produce the same result — a
violation of the optimizer's reproducibility invariant (INV-11). Reimplementing the fuzz range
in the optimizer is forbidden (INV-2, no duplicate FSRS).

## Requested change (minimal, additive)

1. **`src/fsrs_core/adapters/fsrs/engine.py`** — add a keyword-only parameter to
   `RustFsrsEngine.review` and forward it:

   ```python
   def review(
       self,
       card: Card,
       rating: Rating,
       at_utc: datetime,
       elapsed_study_days: int,
       elapsed_engine_days: int,
       config: SchedulerConfig,
       *,
       duration_ms: int | None = None,
       fuzzing: bool | None = None,
       fuzz_draw: float | None = None,
   ) -> ReviewOutcome:
       ...
       state, step, stability, difficulty, interval_micros = handle.review(
           int(card.state),
           card.step,
           card.stability,
           card.difficulty,
           int(rating),
           elapsed_engine_days,
           config.enable_fuzzing if fuzzing is None else fuzzing,
           fuzz_draw,          # was: None
       )
   ```

2. **`src/fsrs_core/ports/scheduler_engine.py`** — add the same optional keyword to the
   `SchedulerEngine.review` protocol. Existing keyword-only callers are unaffected.

3. **`src/fsrs_core/adapters/fsrs/reference_engine.py`** — accept the keyword for structural
   compatibility and fail closed when a draw is supplied, because py-fsrs cannot inject one:

   ```python
   if fuzz_draw is not None:
       raise SchedulerEngineError(
           "the reference py-fsrs engine cannot accept an injected fuzz draw"
       )
   ```

   The Rust engine remains the authoritative and only draw-capable implementation.

4. **Validation** — if `fuzz_draw is not None`, require `0.0 <= fuzz_draw < 1.0`; reject
   otherwise with the sibling's typed configuration/validation error. The native layer treats
   the value verbatim; the wrapper is the right place to enforce the contract.

5. **Semantics**
   - `fuzz_draw` is used only when fuzzing is enabled. If `fuzzing is False`, the draw is
     ignored (the interval is deterministic).
   - `fuzz_draw=None` keeps today's behavior exactly: `config.enable_fuzzing` and the crate RNG.
   - The draw affects due-date timing only, never S/D or state transitions.

6. **Tests (sibling)**
   - Same card, rating, elapsed, config, `fuzzing=True`, and the same draw → identical
     `interval_micros` across calls.
   - Two different draws → intervals inside the native `fuzz_range` window, matching
     `apply_fuzz` for the same draw.
   - `fuzzing=False` with a draw → identical to `fuzzing=False` without one.
   - Out-of-range draws → typed validation error.
   - `fuzz_draw=None` → existing parity and unit tests unchanged.

7. **Release hygiene** — patch/minor version bump, changelog entry, and a note in the sibling's
   port documentation that the draw is optional and keyword-only.

## Optimizer-side plan once accepted

This repository will implement ADR-0012 Option 4 as a **separate preview path**, never the
primary comparison:

- Add an optional `fuzz_draw` keyword to the optimizer's `MemoryModel.review` port and
  `FsrsMemoryModel.review`; the default keeps `fuzzing=False`.
- Add a preview entry point (name to be fixed in the slice) that:
  - uses a dedicated preview seed and samples one draw per simulated attempt from a
    deterministic RNG keyed by `(seed, rollout, study_day, card_id, attempt_index)`;
  - enables fuzzing only inside the preview;
  - stamps a distinct run ID, an explicit `fuzz_sensitivity` label, and a warning that the
    result is a sensitivity check, not the primary comparison;
  - never writes, never changes the primary `compare_policies` path, and remains reproducible
    for the same seed and inputs.
- Add a capability probe: if the injected memory model does not accept a draw, fail with
  `UnsupportedCapability` and a message naming the required sibling version.
- Parity test: with `fuzz_draw` fixed, the optimizer's transition equals the engine's
  `apply_fuzz` result for the same draw.

## Acceptance criteria

- The Rust engine accepts and forwards a draw; the default path is byte-for-byte unchanged.
- Same draw → same due; draws stay inside the native fuzz window.
- The reference engine fails closed with a typed error when a draw is supplied.
- The optimizer can build a reproducible preview without duplicating FSRS math.

## Rollback

The change is additive and keyword-only with a `None` default. Removing the parameter restores
the current behavior; no data migration, persistence, or schema change is involved.
