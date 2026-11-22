---
title: "ADR-0011 — Baseline definitions"
status: "Proposed"
date: "2026-11-22"
---

# ADR-0011 — Baseline definitions

- **Status:** Proposed
- **Date:** 2026-11-22

## Context

"Improvement" is meaningless unless the baseline is explicit. Two distinct baselines are
possible: doing nothing extra, or continuing the normal application schedule.

## Recommendation

- `NO_EXTRA_REVIEWS` — no new attempts between snapshot and exam.
- `CONTINUE_STANDARD_POLICY` — simulate normal review selection under the specified capacity.

Never conflate them. Report which baseline produced the percentage denominator.

## Open questions

- Which baseline is prominent in the consumer UI.
- Whether a supplied reference policy is also accepted as a baseline.
