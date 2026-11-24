---
title: "ADR-0035 — App pin corrected to fsrs_cards 7673faf"
status: "Accepted"
date: "2026-11-23"
---

# ADR-0035 — App pin corrected to `fsrs_cards` 7673faf

- **Status:** Accepted (2026-11-23)
- **Supersedes the app-pin value in:** ADR-0027, ADR-0031, ADR-0032, ADR-0033.
  Those records remain historical.

## Context

The application finished its exam-optimizer integration and moved its optimizer pin to
`7373c40`. Its new HEAD is `7673faf6872118e669eae194e7ede689e947b7b3`
(program `fb6ee56`, merge `5a7afe4`, pin `a42552b`, final merge `7673faf`).

APP-PIN-01E verified the integration read-only:

- app tree clean except the untracked workspace file;
- optimizer pin `7373c40` is an **ancestor** of this library's HEAD and includes SLICE-16/18 and
  the GATE-1B release evidence; only later docs/CI commits are outside it;
- `apps/api/uv.lock` passes `uv lock --check`;
- the six targeted adapter/planning/session/reset/import-boundary test files pass (25 tests);
- peer-reported: backend 1296 passed / 7 skipped, frontend pass, four Playwright specs, and the
  docs/ownership/help gates.

## Decision

Adopt `fsrs_cards` **`master` @ `7673faf`** as the current verified app pin. The previous
`c3781ed` pin becomes historical.

- No app source or data was modified from this repository.
- The app pins this library at `7373c40`, which is code-current for the release-candidate
  features but excludes later library docs/CI commits; the app may re-pin the optimizer
  separately when it wants those.
- Review-time caps remain hidden in the app per app ADR-0182 / optimizer ADR-0034; the compute
  deadline remains a separate mechanism.

## Evidence

- [`../tasks/slices/2026-11-23-APP-PIN-01E-optimizer-completion.md`](../tasks/slices/2026-11-23-APP-PIN-01E-optimizer-completion.md)
- APP-PIN-01E targeted run: 25 passed.

## Consequences

- Current-state pin documents now cite `7673faf`.
- APP-PIN-01D and earlier records keep `c3781ed` as their historical verification point.
- Any further app re-pin is a new ADR and requires owner approval.
