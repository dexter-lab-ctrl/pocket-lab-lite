# R01-001-E — Native filesystem and bounded pressure source implementation

## Disposition

`R01-001-E SOURCE IMPLEMENTATION COMPLETE — NATIVE FILESYSTEM AND PRESSURE CONVERGENCE REGRESSIONS AUTHORED — EXECUTION DEFERRED TO PACKAGE Q`

This is a source disposition. Native filesystem behavior, allocation accuracy,
pressure transitions and convergence have not been independently qualified in
this continuation. Newly authored regression source is labelled:

`IMPLEMENTED IN SOURCE — NOT EXECUTED — PACKAGE Q QUALIFICATION PENDING`

## Objective and starting source

Package E reconciles native identity, logical versus allocated storage,
hardlink and overlap handling, conservative coverage, independent capacity
dimensions, integer pressure hysteresis, bounded continuation, SQLite derived
projection, and admission/reservation relationships. The source baseline was
the Package C commit `871899a81`, followed by the Package D commit
`00667c8f4`. Package A and B evidence remains historical evidence and is
referenced rather than copied or rewritten.

The fixed policy remains 34,359,738,368 bytes (32 GiB), high pressure at the
integer 90% boundary, and low pressure at the integer 70% boundary. P5 still
has no lifecycle, deletion, archive, trust, qualification, approval or
filesystem-mutation authority.

## Source inspection and implementation

The current source already provides the core descriptor-bound model:

- `dev_storage_fs.measure` uses no-follow descriptor opens, device/inode/mount
  identity, stat rechecks, bounded entry/depth/time limits and native block
  allocation (`st_blocks * 512`). Logical bytes and allocated bytes remain
  separate.
- `dev_storage_tree.observe` rejects symlinks, special objects, mount
  crossings, non-private members and ambiguous hardlinks.
- `dev_storage_accounting.conflicts` and the SQLite `Ledger.project` path
  exclude duplicate identities and ancestor/descendant overlaps. Verified
  disjoint observations can remain a lower bound; a complete total requires a
  complete current proof sweep.
- `dev_storage_capacity` and `safe_capacity` retain source, guest, backing,
  destination and inode dimensions independently. NAS remains disabled in the
  product path.
- `dev_storage_pagination.batch` and `Ledger.project(..., after=...)` provide
  bounded continuation; the proof cursor and generation identity remain
  derived state rather than authority.

Two targeted source corrections were added:

1. Native allocation de-duplication in `dev_storage_fs.measure` now keys the
   descriptor observation by device, inode and native mount identity together.
   The existing hardlink ambiguity remains incomplete rather than being
   treated as reclaimable allocation.
2. `maintenance.bounded_pressure` makes coverage semantics explicit. A
   partial verified lower bound can establish high pressure at the exact high
   watermark, but a partial low observation cannot establish low pressure.
   Unknown, stale and invalidated observations remain unresolved. The existing
   `hysteresis` function and threshold values are preserved, and the runtime
   passes the accounting coverage state into pressure memory.

## Regression source

The machine-readable source manifest is
`scripts/dev/lite/r01_package_e_filesystem.py`; the future regression source is
`tests/dev/test_dev_storage_r01_package_e.py`. It covers native identity and
replacement, containment and unsafe objects, sparse/logical/allocation
semantics, hardlinks, nested overlap, all current coverage states, separate
capacity dimensions, exact boundaries and hysteresis, pagination,
source-change invalidation, SQLite projection, restart/recovery and
admission/reservation source relationships.

Fixtures are bounded and disposable. Native capability detection is explicit;
an unsupported native feature is not a passing qualification result. No test,
fixture or producer workload was executed in this session.

## Authority, findings and limitations

P2 still classifies and protects; P3 owns lifecycle effects; P4 owns exact
producer identity and artifact authority; P5 observes, accounts and
coordinates. SQLite remains a derived projection. Unknown, partial,
unsupported, unavailable, stale and conflicting observations do not become
zero bytes or lifecycle permission.

F001 remains represented by overlap/conflict exclusion. F003 remains tied to
exact owner/run and derived projection. F005 remains a Package C synthetic
fixture-isolation requirement and is not promoted by native accounting.

The source supports the intended behavior, but no claim is made that a native
filesystem, hardlink, sparse-file, SQLite interruption, pressure or
convergence case has passed. Package Q must qualify the exact final source
revision on an isolated native Linux/WSL2 filesystem.

## Gates and storage

E-G01 through E-G18 are recorded in
`contracts/dev-storage/audit/r01-001-e/filesystem-accounting.json` as
`source_implemented_not_executed`. That is not runtime validation.

No product maintenance, native qualification, operational database access,
Server Phone access, external trust activity, archive operation or destructive
housekeeping was performed. Existing tracked and useful evidence remains
preserved. Package-local storage checkpoints are recorded in the final
continuation housekeeping record rather than represented as P3 receipts.

## Rollback and Package F handover

Rollback, if separately authorized, should use ordinary reviewed reverts of
the E commit. Do not reset or rewrite the branch. Preserve Package A/B
history, Package C/D evidence, protected originals and any later qualification
evidence.

Package F must reconcile these source corrections and regression references
against A/B historical identities, F001–F005, CENSUS-001–005, the parent
requirements and the final Package Q handover.
