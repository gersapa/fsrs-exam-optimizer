---
title: "ADR-0043 — License choice (open)"
status: "Open"
date: "2026-11-24"
---

# ADR-0043 — License choice

- **Status:** Open — owner decision required.
- **Context:** the repository has no `LICENSE` file; `README.md` states this. The app treats
  the library as an internal, undistributed editable dependency.

## Why this blocks distribution

Without a license, default copyright applies: the code may not be redistributed, bundled into
a shipped desktop build, or offered as a hosted service without the owner's permission. The
0.2.0 wheel/sdist are build artifacts for internal validation, not a distribution grant.

## Options

1. **MIT** — simplest permissive license; compatible with private and commercial use, minimal
   patent language. Recommended if the goal is broad reuse with low friction.
2. **Apache-2.0** — permissive with an explicit patent grant and notice requirements; better
   if downstream corporate use or patent clarity matters.
3. **Proprietary / all rights reserved** — no `LICENSE` grant; keep the library internal and
   do not publish wheels/sdists. Requires a short `LICENSE`/`NOTICE` stating the restriction.
4. **Dual license** — e.g. MIT for open use plus a commercial option; requires owner terms and
   is outside the current engineering scope.

## Owner inputs needed

- Whether the library will be published to a package index or only consumed as an editable
  local dependency.
- Whether the desktop app will ship the wheel/sdist to end users.
- Whether patent language or commercial dual licensing matters.

## Consequences once chosen

- Add the chosen `LICENSE` (and `NOTICE` if Apache-2.0), update `README.md`, `pyproject.toml`
  license metadata, and the build/wheel checks.
- Keep the license out of the 0.2.0 release claim until the owner records the choice.
