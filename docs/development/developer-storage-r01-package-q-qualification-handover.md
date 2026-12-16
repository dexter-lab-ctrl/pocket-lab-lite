# R01-001 Package Q — independent qualification handover

## Status

`PREPARED — DEFERRED — NOT EXECUTED — SEPARATE USER AUTHORIZATION REQUIRED`

This handover is preparation only. It does not authorize tests, producer
workloads, native filesystem fixtures, external trust, migration, repair,
operational services, Server Phone access, maintenance or publication changes.
Every future result must use the exact final published source revision and
must retain the distinction between source implementation and qualification.

## Required execution order

1. Resolve the exact feature commit and tree, verify the repository, branch,
   remote and an unmodified `main`.
2. Create an isolated disposable checkout on native Linux/WSL2 ext4; verify
   the clean tree, Python environment, approved dependencies, SQLite/procfs,
   available bytes/inodes and bounded scratch budget.
3. Run the Package A source census consistency task and preserve its result as
   a current-source check, without rewriting historical A evidence.
4. Run the Package B authority matrix consistency task and its pure checker
   regressions, preserving the original B checkpoint result separately.
5. Run the pure A/B checker regressions.
6. Run `task lite:dev:storage:p5:r01:package-c` for actual producer and
   coordinator integration regressions.
7. Run synthetic fixture isolation and F005 negative paths within the C lane.
8. Run `task lite:dev:storage:p5:r01:package-d` for current proof, signed
   package review, migration/repair fencing, references, holds and retention.
9. Run migration/repair read-only fencing and reference/retention regressions
   only in the isolated fixture environment.
10. Run `task lite:dev:storage:p5:r01:package-e` for native identity,
    logical/allocation, hardlink and overlap cases.
11. Run pressure/hysteresis and bounded enumeration/convergence cases using
    `task lite:dev:storage:p5:r01:native` and
    `task lite:dev:storage:p5:r01:durability` where their prerequisites are
    satisfied.
12. Run accounting projection and admission/reservation cases with
    `task lite:dev:storage:p5:accounting`, `task lite:dev:storage:p5:policy`
    and `task lite:dev:storage:p5:admission`.
13. Run `task lite:dev:storage:p5:r01:package-f` for requirement and finding
    traceability consistency.
14. Run the existing deterministic, authority, durability and regression lanes
    after the new package lanes have produced isolated evidence.
15. Run the performance/stress lanes only with explicit resource authorization;
    a timeout or unsupported capability is not a pass.
16. Validate every captured result with the repository's result contract and
    `task lite:dev:storage:p5:r01:validate-result -- /path/to/result.json`.
17. Perform cumulative P5 qualification only if all prerequisites, evidence
    retention and stop conditions remain satisfied.
18. Re-resolve the exact final source commit/tree and reconcile every result
    against it; requalify after any relevant source change.
19. Preserve the complete evidence set and rollback/recovery instructions.
20. Obtain separate user authorization for any operational or external-service
    activity; no Package Q step implies that authorization.

## Environment and prerequisites

Use a fresh disposable checkout on a native Linux/WSL2 filesystem, not a
mounted Windows path, NAS, live producer workspace or Server Phone. Verify the
exact Git revision, clean state, Python version/environment, approved local
dependencies, Task and pytest availability, Linux descriptor/procfs support,
SQLite journaling, native mount/inode capabilities, bounded scratch capacity,
and a controlled browser environment for the browser/docs lanes. Use
controlled external-tool substitutes for security assurance and cache download
responses unless a separate authorization explicitly enables a real external
service.

Trust-anchor fixtures must be disposable and test-only; no production signing
key or operational trust database is permitted. Syft is required only for the
source-package cases that declare it in their current contract. Native fixture
capability checks must report unsupported rather than silently pass. Evidence
must be written to an authorized isolated destination with explicit retention;
no operational NAS or private credentials are prerequisites.

## Evidence record

Each case must emit a compact record containing: case ID, requirement ID,
package, finding where applicable, exact source commit/tree, command,
environment, prerequisites, start/end time, exit status, expected outcome,
actual outcome, evidence path, resource consumption, failure handling and
cleanup disposition. Unexecuted cases must use `not_executed`; no future result
may be backfilled from a historical report. Preserve original failed,
interrupted, cancelled, trust, review, migration, recovery, package and native
filesystem evidence even when a sanitized derivative is produced.

## Safety, budgets and recovery

Stop on source/tree mismatch, unexpected branch movement, missing dependency,
unavailable required capability, storage pressure, unbounded traversal,
unexpected external access, trust mismatch, protected-original mutation,
fixture escape, process leakage, database corruption outside the disposable
root, or any request to use operational services. Use bounded time, page,
record, child-output, RSS and scratch budgets from the active contracts.

On interruption, preserve the current evidence and durable continuation state,
record the failure, terminate only fixture-owned processes, and do not convert
an incomplete result into success. Recovery must use the existing source-owned
read-only/recovery paths and must not silently repair migration, trust or
lifecycle state. Archive only when a separately authorized evidence
destination is confirmed; otherwise retain evidence locally.

## Future task map

The implementation defines these future commands in `Taskfile.yml`:

- `lite:dev:storage:p5:r01:package-c` and `package-c:source`.
- `lite:dev:storage:p5:r01:package-d` and `package-d:source`.
- `lite:dev:storage:p5:r01:package-e` and `package-e:source`.
- `lite:dev:storage:p5:r01:package-f` and `package-f:source`.
- `lite:dev:storage:p5:r01:package-q:handover` only displays this prepared
  handover and does not execute qualification.

Existing deterministic, native, authority, durability, performance, stress,
result-validation, policy, admission, accounting and regression tasks remain
separately scoped. The source task definitions are not evidence that any task
has run.

## Q-R corrective continuation disposition

The Q-R continuation session `r01-001-qr-jHUJjT` executed against corrected
implementation commit `bc2230a874ce22695fddd1e050a1d9de6e4ca161`, tree
`3fc65dc0d2279d3ee0a376e72b30d5248390432d`, in one detached native-ext4
qualification worktree. It preserves the original Q session
`r01-001-q-BFo83Q`, including the failed 5000/mixed evidence and its source
identity.

The original failure was isolated to post-mutation dirty-generation
reconciliation: initial cold convergence had completed, then broad invalidation,
retained namespace state and stale continuation handling left 500 records
unresolved until the case budget. The corrective commits narrowed invalidation,
rebased retained observations, restored fair bounded refresh and reset invalid
dirty cursors safely. The corrected 5000/mixed workload passed under the
original 1800-second case budget.

The repository-declared 16-case performance matrix, exact 8192 ceiling,
8193 fail-closed cases, Taskfile performance/stress workloads, Syft-dependent
source-package case, C/D/E behavioral reconciliation and affected cumulative
regressions passed their applicable local gates. Q-R remains partial because
live external producer/download authority, live external trust-anchor
qualification and related full external-boundary regression remain outside the
authorized local boundary. This handover is therefore a truthful continuation
record, not a merge-readiness declaration.

See [`developer-storage-r01-package-q-residual-qualification.md`](developer-storage-r01-package-q-residual-qualification.md)
and the compact Q-R records under
`contracts/dev-storage/audit/r01-001-q/qr-*.json` for the exact requirement,
finding, gate, benchmark, coverage, resource and storage dispositions.
