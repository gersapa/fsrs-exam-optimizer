# Changelog

All notable changes to `revision-planner` are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the distribution uses semantic
versioning. Entries are added at each release as part of the docs rotation.

## [Unreleased]

### Fixed

- `user_priority` validation now rejects values outside the 1–3 tier contract at the same
  boundary the documentation describes.

## [0.2.1] — 2026-12-05

### Changed

- Normalized grade distributions are memoized per card and instant, reducing repeated work
  in scoring and search.

## [0.2.0] — 2026-12-05

### Added

- Optional follow-up branching in scheduler scoring (`Options.follow_up_depth`, 0–2; `0`
  keeps the Good-only tail).
- Public `MAX_FOLLOW_UP_DEPTH` constant so consumers can bound their own configuration.

### Changed

- License files are shipped in the wheel and checked by the CI packaging gate.

## [0.1.0] — 2026-11-30

### Added

- Import of the standalone Revision Planner 0.1.0 library as `revision_planner`.
- Tier C reassessment and target alignment, including
  `Forecast.joint_success_with_c_target` and `SearchPoint.minimum_joint_success`.
- Optional multicore scoring through `ParallelScoring`.

### Fixed

- Protected-tier floors are skipped when the tier has no existing cards.
