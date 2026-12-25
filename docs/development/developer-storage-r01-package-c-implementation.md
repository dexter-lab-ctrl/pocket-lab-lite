# R01-001-C producer and coordinator integration source implementation

## Disposition

R01-001-C SOURCE IMPLEMENTATION COMPLETE — PRODUCER AND COORDINATOR REGRESSIONS AUTHORED — INDEPENDENT QUALIFICATION PENDING.

This is source implementation evidence only. The actual producer workloads,
integration regressions, external-tool substitutes, native filesystem work and
qualification commands were not executed in this continuation.

Qualification boundary: **IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q
QUALIFICATION PENDING**.

## Objective and source baseline

The package extends R01-001-B's exact producer/class/profile matrix into
producer-owned integration regression source. The baseline was feature commit
`d0b7f4c22615975bf2d478c0fe74083422faffba` (tree
`f8202928a19aa00ac5efa37658e3c0c772df6171`). Historical A/B validation
results remain bound to their original reviewed commits and are not claims
about this source revision.

The route manifest is [r01_package_c_integration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/scripts/dev/lite/r01_package_c_integration.py)
and the future regression source is
[test_dev_storage_r01_package_c.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/tests/dev/test_dev_storage_r01_package_c.py).
The compact machine-readable record is
[producer-integration.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-c/producer-integration.json).

## Actual implementation

The nine exact real producer/class/profile combinations are represented as ten
route variants so GitHub-backed and PyPI-backed cache generation remain
distinct. The source manifest binds each route to its actual entrypoint and
actual authority seams:

| Route family | Producer identity | Profile coverage |
| --- | --- | --- |
| Docs | `pocketlab-lite.docs-playwright` | deterministic summary and sanitized report tree |
| Browser | `browser-tests` | deterministic summary and sanitized report tree |
| Security | `security-assurance` | sanitized validation summary |
| Controller | `qualification-controller` | controller cleanup summary |
| Runtime | `coordinated-runtime` | runtime cleanup summary |
| Source package | `source-packaging` | managed compressed package |
| Cache | `developer-tool-cache` | GitHub and PyPI managed payload routes |

Recognition-only identities remain recognition-only: `production-release`,
`release-evidence`, `historical-archive`, `p3-lifecycle-evidence`,
`developer-storage-maintenance` and `unknown`. The two
`p3-qualification-fixture` shapes remain fixture-only and are not admitted as
real producer authority.

One verified coordinator defect was corrected. P5 reservations previously
persisted only the short compatibility alias (`docs`, `browser`, and so on).
They now persist and verify the canonical producer identity in
`dev_storage_reservation.py`, while retaining the alias for existing entrypoint
calls. A missing or inconsistent identity fails closed; it does not repair or
release a reservation. This is an exact binding correction, not a lifecycle or
qualification grant.

## Regression source and failure coverage

The regression source binds to the real P5 reservation, admission and profile
interfaces, the P4 real-case lane map, and the producer/component source
symbols. It covers admission denial, missing capacity, wrong producer, wrong
selector/class/profile, owner/workspace/run binding, terminal settlement,
synthetic isolation and recognition-only producer behavior. The route manifest
maps workload failure, cancellation, timeout, interruption, undrained child,
incomplete report, missing terminal proof, derivative publication failure,
source identity change, accounting unavailability, partial accounting,
duplicate settlement and coordinator interruption to future cases.

Future external substitutions are limited to genuinely external boundaries:
controlled GitHub release responses, controlled PyPI/wheel responses and the
security assurance tool result. The actual Pocket Lab Lite producer entrypoint,
owner publication, terminal proof, authority readback and accounting seam stay
under test. Disposable repositories and bounded temporary roots are required;
the operational repository and live services are not test fixtures.

## Authority boundaries and findings

P2 remains classification/protection only. P3 remains lifecycle approval and
effect authority. P4 remains exact producer execution and provenance. P5 owns
admission, reservation, observation and derived coordination only. No new path
grants deletion, archive, trust, activation, approval or qualification.

F003 is current-source reconciled through the canonical reservation owner
field. F005 is carried forward through explicit synthetic route and
non-repository admission assertions. F001, F002 and F004 remain preserved;
F004 is handed to Package D for current external proof.

## Source closure gates

| Gate | Source disposition | Runtime qualification |
| --- | --- | --- |
| C-G01 through C-G06 | Entrypoints and all real route variants mapped | Not executed |
| C-G07 through C-G11 | Admission, reservation, binding, terminal, readback and protection assertions authored | Not executed |
| C-G12 through C-G14 | Synthetic/recognition-only isolation and the canonical reservation correction authored | Not executed |
| C-G15 | Regression source, machine-readable coverage and this handover committed | Not executed |

The table records source completion, not passed tests. Package Q must execute
the future task against the exact final source revision.

## Storage, limitations and rollback

No package-specific evidence archive or disposable cleanup was required while
authoring C. Existing A/B evidence is referenced rather than copied. Protected
producer originals, historical evidence and unknown artifacts remain outside
the package source changes. Actual storage measurements are recorded in the
final continuation report. Safe rollback is an ordinary revert of the C
implementation and evidence commits; do not reset or rewrite the feature
history.

## Package D handover

Package D must inspect the actual trust-anchor/current-proof call path, make
read-only status and admission paths unable to repair migration lineage, bind
package classification to fresh current proof, and reconcile references,
replacement holds and protected originals. It must preserve the C reservation
identity correction and add trust/preservation regression source without
executing the workloads.
