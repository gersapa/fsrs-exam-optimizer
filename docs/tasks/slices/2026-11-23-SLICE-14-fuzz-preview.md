---
title: "SLICE-14 — fuzz sensitivity preview (ADR-0012)"
summary: "Implement the seedable, separately labeled fuzz preview against fsrs-full 0.4.1."
status: "Complete"
date: "2026-11-23"
---

# SLICE-14 — fuzz sensitivity preview (ADR-0012)

- **Date:** 2026-11-23
- **Objective:** Implement the accepted ADR-0012 Option 4 preview now that the sibling exposes a
  seedable fuzz draw.
- **ADRs / requirements:** ADR-0012, ADR-0003, REQ-REP-001.
- **Sibling:** `fsrs-full` 0.4.1, feature commit `a95137a`, master `5e3910e`. Sibling suite
  reported 538 passed / 1 skipped, parity 318 passed / 1 skipped, mypy and ruff clean.
- **Scope:** memory port capability, adapter draw forwarding, simulator seeded draws, policy
  evaluators, a new public preview function, DTO fields, schemas, tests, and docs.
- **Out of scope:** changing the primary comparison, a fuzz preview for scenarios/frontier/
  rolling replan, and updating the documented sibling pin (owner-gated).

## Behavior

- `compare_policies_fuzz_preview(snapshot, scenario, policies, *, fuzz_seed, options)` runs the
  four-policy comparison with a **seedable** fuzz draw sampled once per simulated attempt from
  an RNG independent of the grade RNG. The same seed and inputs reproduce the result exactly;
  grades are unchanged for the same evaluation seed, isolating the due-date perturbation.
- The result carries `fuzz_preview=true`, `fuzz_seed`, and an explicit warning; the primary
  `compare_policies` remains deterministic with `fuzz_preview=false`/`fuzz_seed=null`.
- The preview requires an engine that accepts `fuzz_draw`; the adapter checks at runtime and
  raises `UnsupportedCapability` with a version hint otherwise (pre-0.4.1 engines).
- Fuzz affects due-date timing only; S/D and state transitions are unchanged.
- The simulator and simulation result also carry `fuzz_preview`/`fuzz_seed` for provenance.
- Run IDs and the shared-conditions fingerprint include the preview flag/seed only when the
  preview is active, so primary IDs stay stable.

## Verification against 0.4.1

- Before the preview, the full suite passed at 536 tests against 0.4.1 after updating the
  engine-version provenance assertions.
- A direct engine check confirmed: the signature includes `fuzz_draw`; the same draw is
  reproducible; `fuzzing=False` ignores the draw; an out-of-range draw raises `ValidationError`.
- Adapter parity: `FsrsMemoryModel.review(..., fuzz_draw=0.25)` equals the engine's
  `fuzzing=True, fuzz_draw=0.25` outcome, and the default path still equals `fuzzing=False`.

## Tests added

- `tests/parity/test_fsrs_adapter.py` — seeded draw matches the engine; default unchanged.
- `tests/unit/test_simulator.py` — preview reproducibility/provenance; non-capable model
  refuses.
- `tests/integration/test_policy_comparison.py` — preview is labeled, reproducible, and
  distinct from the primary run.
- `tests/contract/test_json_schemas.py` — primary and preview payload examples both validate.

## Files changed

- `ports/memory.py`, `ports/__init__.py` — optional `FuzzCapableMemoryModel` and
  `supports_fuzz_draw`.
- `adapters/fsrs.py` — forward `fuzz_draw`, fail closed on older engines.
- `simulation/events.py` — `fuzz_seed`, independent draw RNG, provenance, run ID.
- `contracts/models.py`, `contracts/policy.py` — `fuzz_preview`/`fuzz_seed` fields.
- `evaluation/policy_runners.py`, `evaluation/policy_comparison.py`,
  `optimizers/monte_carlo.py` — seeded evaluators, preview metadata, warnings, fingerprints.
- `api.py`, `__init__.py` — `compare_policies_fuzz_preview` export.
- `docs/contracts/schemas/policy_comparison.schema.json`,
  `simulation_result.schema.json` and the regenerated examples.
- Architecture/contract docs, roadmap, `CLAUDE.md`, and indexes.

## Commands and actual results

```powershell
uv run ruff check .          # All checks passed!
uv run mypy src              # Success: no issues found in 50 source files
uv run pytest tests/parity/test_fsrs_adapter.py tests/unit/test_simulator.py tests/integration/test_policy_comparison.py -q
                             # passed
uv run pytest tests/unit tests/contract tests/parity tests/architecture tests/integration tests/property tests/statistical
                             # 542 passed
```

## Known limitations

- The preview is one seeded path per rollout, not a distribution; use `evaluation_rollouts` for
  spread.
- Only `compare_policies` has a preview entry point; scenario comparison, inverse workload, and
  rolling replan remain primary-only.
- The documented sibling pin is still `70d897e`/0.4.0; re-pinning to `5e3910e`/0.4.1 requires
  owner approval. The editable local dependency used for verification is 0.4.1.
- `pyproject.toml` keeps `fsrs-full>=0.4.0,<0.5`; a 0.4.0 environment can run the primary
  path, but the preview fails closed.

## Status

**Complete.** ADR-0012's remaining implementation item is delivered; only the pin decision and
app-side work remain.

**Correction (2026-11-23):** the owner approved the re-pin; `fsrs-full` is now pinned at
`5e3910e` (0.4.1) with a `>=0.4.1,<0.5` floor under ADR-0031 and
[`SIBLING-PIN-01`](2026-11-23-SIBLING-PIN-01-0-4-1.md). The statements above describe the state
at delivery time.
