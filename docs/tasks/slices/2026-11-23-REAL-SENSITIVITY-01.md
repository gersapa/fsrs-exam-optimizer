---
title: "REAL-SENSITIVITY-01 — fallback versus real fitted grade model"
summary: "Labeled four-policy sensitivity check using the real per-user grade model and the app snapshot."
status: "Complete"
date: "2026-11-23"
---

# REAL-SENSITIVITY-01 — fallback versus real fitted grade model

- **Date:** 2026-11-23
- **Objective:** Measure whether the four-policy comparison changes when the
  `personalized_calibration` grade model replaces the generic fallback, on the same snapshot,
  scenario, seeds, rollouts, and pairing.
- **Requirement IDs / ADRs:** REQ-BEH-001, REQ-OBJ-001, ADR-0029, ADR-0037.
- **Out of scope:** any policy-superiority claim, population-level inference, FSRS transition
  calibration, or a new primary result.

## Method

1. Fitted `calibrate_grade_model(observations, source="real")` from the active app database,
   read-only (`195` observations at this run; ADR-0037).
2. Exported the app's read-only `MemorySnapshot` and `ExamScenario` through the app adapter
   (176 cards; 14-day horizon; daily attempt cap 500). The export stayed in git-ignored
   `local/real_sensitivity/`; no card IDs or personal fields are recorded here.
3. Ran `compare_policies` twice with identical `PolicyComparisonOptions`
   (`evaluation_rollouts=20`, `search_rollouts=1`, both seeds `0`, `paired_index`):
   once with `ProfileGradeModel()` and once with the fitted model.
4. Wrapped the two runs in `personalized_model_sensitivity/1` output with the model label,
   artifact hash, warnings, and an explicit disclaimer. The summary omits schedules, cards,
   and per-card recall.

## Provenance fix

`PolicyComparison.run_id` previously included the snapshot, scenario, policies, options, and
memory model but **not the grade model**, so the fallback and fitted runs shared an ID. The run
ID now includes the first available grade-model id/version; the two runs below have distinct IDs.
This changes `cmp-` values for every comparison (a provenance correction, not a new policy).

## Results (aggregate only)

Snapshot: 176 cards. Scenario: 14 days, 500 attempts/day. 20 evaluation rollouts.

| Policy | Fallback model E[recall] | Real fitted model E[recall] |
|---|---|---|
| `NO_REVIEWS` | 32.9577 | 32.9577 |
| `REGULAR_FSRS` | 37.8847 | 37.9358 |
| `FSRS_PLUS_OPTIMIZED` | 39.7088 | 38.1496 |
| `FULLY_OPTIMIZED` | 39.6841 | 38.1439 |

Attempts used (fallback / real): `REGULAR_FSRS` 78 / 71; `FSRS_PLUS_OPTIMIZED` 567 / 664;
`FULLY_OPTIMIZED` 568 / 664.

Primary difference `E_D − E_B`:

| Model | Difference | 95% paired CI | Relative |
|---|---|---|---|
| Fallback | **+1.7995** | +1.7104 to +1.8885 | +4.75% |
| Real fitted | **+0.2082** | +0.0319 to +0.3845 | +0.55% |

Run IDs: fallback `cmp-9e1a4455027707aa`; real fitted `cmp-133d2021bdad2df5`.
Real model artifact hash: `8c8b6f18e4d8f14e712039d5d649bf626e83d2d0d07ff786aadcef1081f2d37e`.

## Interpretation

The model choice materially changes the apparent incremental value of Policy D over Policy B
on this snapshot: the fallback reports roughly +1.80 cards, the real fitted model roughly
+0.21. That is the point of a sensitivity check, not a result to promote:

- The real fit is single-user and sample-size limited (39 test observations). Its probabilities
  are noisier than the generic profile and can move both selection and attempt use.
- `FSRS_PLUS_OPTIMIZED` exceeded `FULLY_OPTIMIZED` under both models, so this run does not
  support a claim that D is the best policy. The primary `optimized_vs_regular` remains
  positive but much smaller under the fitted model.
- 20 rollouts and a 176-card snapshot are pilot settings. Re-run with the release rollout count
  before treating the magnitude as stable.
- The fallback and fitted runs are **not** a paired model comparison; they are two policy
  comparisons under different grade models with the same seeds.

## Privacy and handling

- The app database was opened read-only; snapshot/scenario exports and the sensitivity JSON
  stayed in git-ignored `local/real_sensitivity/`.
- No note text, tags, deck names, display names, emails, password hashes, card IDs, or
  per-card recall appear in this record.
- The library's public result schema is unchanged; the sensitivity wrapper is a script-level
  analysis label, not a new primary contract.

## Commands executed

```powershell
# export snapshot/scenario through the app adapter (app venv, our src first on PYTHONPATH)
python scripts/export_app_plan_inputs.py --database <app db> --output-dir local/real_sensitivity

# fit the real model and run both comparisons
uv run python scripts/real_model_sensitivity.py --database <app db> \
  --snapshot local/real_sensitivity/snapshot.json \
  --scenario local/real_sensitivity/scenario.json \
  --evaluation-rollouts 20 --search-rollouts 1 \
  --output local/real_sensitivity/sensitivity.json
# wrote local\real_sensitivity\sensitivity.json
```

## Status

**Complete.** A labelled sensitivity result exists; the official primary comparison and all
policy-superiority claims remain unchanged, and the small-sample caveat still governs.
