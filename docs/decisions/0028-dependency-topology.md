---
title: "ADR-0028 — Dependency topology and the shared fsrs-full diamond"
status: "Accepted"
date: "2026-11-22"
---

# ADR-0028 — Dependency topology and the shared `fsrs-full` diamond

- **Status:** Accepted (owner clarification, 2026-11-22)
- **Date:** 2026-11-22

## Context

The owner clarified the intended relationship:

- `fsrs_cards` uses `fsrs-full` as a library.
- `fsrs_cards` will use `fsrs-exam-optimizer` to schedule cards for an exam date.
- `fsrs-exam-optimizer` is itself a library and uses `fsrs-full` to deliver its functions.

The earlier architecture text described a one-way chain
`fsrs_cards → fsrs-exam-optimizer → fsrs_core`, which omitted the application's existing
direct dependency on `fsrs_core`. The real topology is a diamond.

## Decision

Adopt the topology in [`../architecture/11_DEPENDENCY_MAP.md`](../architecture/11_DEPENDENCY_MAP.md):

```text
fsrs_cards ──► fsrs-exam-optimizer ──► fsrs-full (fsrs_core)
     └──────────────────────────────────►
```

- The application owns DB, review submission, UI, adapters, plan persistence, and composition.
- The optimizer owns neutral DTOs, ports, simulation, objective, and policy search.
- `fsrs-full` is the shared engine dependency of both.
- `exam_revision` is retired and is not a dependency of the optimizer.

## Consequences

- One `fsrs-full` distribution per environment; never two versions of the native extension.
- One `RustFsrsEngine` instance per process is preferred; the app injects it into the
  optimizer.
- The optimizer declares a bounded `fsrs-full` range (`>=0.4.0,<0.5`); the app lockfile must
  resolve inside it.
- The optimizer's public API exposes neutral DTOs only; `fsrs_core` types stay in adapters.
- The app adapter lives in `fsrs_cards`; the optimizer never imports application modules.
- CI pins all three commits and runs import-boundary tests.
