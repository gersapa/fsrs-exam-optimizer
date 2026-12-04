# Revision Planner 0.1.0 provenance

This is the first independently packaged release of the `revision_planner`
module from the workspace copy of `FSRS2000-standalone.zip`.
The archived `fsrs-exam-optimizer` 0.3.0 handoff is a separate distribution.

| Source | SHA-256 |
| --- | --- |
| `FSRS2000-standalone.zip` (1,283,062 bytes) | `c2f5f763ba641e8d6b873e57f75f6787bfb75da0c3d381a45ba9018d2d2aeac1` |
| `vendor/fsrs_core/_native.pyd` | `627f214ada8fcfa38ac4a04c61adeda889fcf0a2c7f9bbf7c0949afddff3217c` |

The source archive is the release reference. The ZIP includes working-tree
packaging and planner files that are not pinned by a Git commit alone.
The original planner implementation files match the source archive byte for
byte, with the package initializer adding the release version and FSRS version
check. The three planner regression modules use package-local fixtures. The
new example regression exercises forecast, policy comparison, workload search,
and an advisory review, with values first measured against the source archive.

The Windows x64 dependency wheels are local repacks of the source archive's
FSRS Full 0.4.1 and tzdata 2025.3 runtime files. They use the exact packaged
runtime bytes, including the native FSRS binary. The container metadata
identifies the runtime versions and dependencies. Their files are covered by
the upstream notices under `licenses/`, which are also shipped in this
package's wheel under `.dist-info/licenses/`. Simulator presentation and
simulator-specific regressions belong to the simulator distribution.
