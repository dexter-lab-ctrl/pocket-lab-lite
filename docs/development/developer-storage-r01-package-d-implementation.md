# R01-001-D external trust, current proof and preservation source implementation

## Disposition

R01-001-D SOURCE IMPLEMENTATION COMPLETE — EXTERNAL TRUST AND PRESERVATION REGRESSIONS AUTHORED — INDEPENDENT QUALIFICATION PENDING.

Qualification boundary: **IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q
QUALIFICATION PENDING**. No trust service, signing key, migration, repair,
external scanner or operational database was used in this implementation.

## Objective and source baseline

Package D continues the exact A/B producer and authority records without
rewriting them. It starts from C checkpoint commit `871899a81` and preserves
the historical A/B reviewed source identities. The machine-readable record is
[trust-preservation.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-d/trust-preservation.json),
the bounded source manifest is
[r01_package_d_trust.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/scripts/dev/lite/r01_package_d_trust.py), and
the future regression source is
[test_dev_storage_r01_package_d.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/tests/dev/test_dev_storage_r01_package_d.py).

## Actual implementation

`dev_storage_activation.current_proof` now performs a fresh external anchor
read through the existing trust client, checks the checkpoint chronology and
the canonical `policy.json` evidence age, and emits an exact invocation-bound
proof digest. It is read-only by default and never promotes a local timestamp,
SQLite row or retained signed review into current proof. The new
`p4-current-external-proof` contract makes the distinction explicit while
preserving `execution_authorization: false`.

The read-only `anchor_status`, `trust_status`, producer `admit` and historical
admission paths now pass `read_only=True` to the established migration fence.
An external checkpoint whose local migration reconciliation is incomplete is
reported conservatively; it cannot cause a receipt, lineage, approval or trust
record to be rewritten during observation.

`PackageAuthority` now requires current proof for the non-Standard signed
classification branch, uses the same proof for accounting owner readback, and
publishes the proof digest as derived evidence. The existing Standard
qualification context remains exact-run and non-operational; it is not widened
into a general trust bypass.

The existing dependency and reference paths remain fail closed. The source
manifest binds their actual endpoint, consumer-census, lease, reverse-hold and
protected-component symbols. Unknown readers, unavailable registries,
incomplete coverage, active/retained references, changed replacement payloads,
and explicit audit/investigation holds continue to prevent lifecycle
eligibility. Cache replacement records and reverse holds remain exact and
durable. Failed, interrupted and cancelled originals remain protected; a
sanitized derivative never replaces its source evidence.

## Regression source and negative paths

The regression source covers valid, missing, unavailable, stale, future,
replayed, malformed and contradictory external proof; wrong signer/anchor,
workspace/package/digest and chronology; tampered package review; migration and
repair fences; active, retained, unknown and incomplete consumer closure;
replacement substitution and reverse holds; protected originals; and the ten
Package B external boundary identifiers. Controlled future fixtures may
substitute external responses, but they do not replace the actual authority
adapter or package/reference source path.

## Authority boundaries and findings

P4 remains the owner of exact producer/provenance and external trust. P2 may
classify and protect but cannot authorize effects. P5 may observe/account and
project but cannot establish trust or lifecycle permission. P3 retains all
effect authority. SQLite remains derived state. F004 is source-reconciled here,
not independently qualified.

## Source closure gates

| Gate range | Source disposition | Runtime qualification |
| --- | --- | --- |
| D-G01–D-G05 | Current anchor, signature, identity, chronology and stale/unavailable proof source authored | Not executed |
| D-G06–D-G09 | Read-only migration fence, dependency/reference closure and cache reverse holds reconciled | Not executed |
| D-G10–D-G12 | Protected originals, SQLite non-authority and F004 continuity represented | Not executed |
| D-G13–D-G15 | Regression source, A/B boundary mapping and canonical evidence committed | Not executed |

These are source dispositions, not passed qualification gates.

## Storage, risks and rollback

No external evidence archive or cleanup was needed for D. Existing A/B evidence
is referenced compactly. The main unvalidated risks are external service
availability, cryptographic verification, migration interruption, and actual
consumer behavior; Package Q must execute those cases on an isolated exact
revision. Roll back with ordinary reviewed revert commits only, preserving
prior C/A/B history and protected evidence.

## Package E handover

Package E must reconcile descriptor-bound native filesystem identity, logical
versus allocated bytes, hardlink and overlapping-root accounting, conservative
coverage states, independent capacity dimensions, integer pressure hysteresis,
bounded continuation, SQLite projection and reservation admission. It must
keep D's current-proof and preservation boundary intact.
