# P4 Stage 2B — C4–C6 implementation and targeted validation

Date: 2026-12-11. **SOURCE ENGINEERING COMPLETE FOR THE AUTHORIZED BOUNDED SCOPE; FORMAL QUALIFICATION PENDING.** No production activation, operational signing, or operational trust was enabled.

## Executive disposition

Stage 2B took over the live feature branch at source `11c13fea9066b9afad830cecabc87c4dd6ba6848`, tree `aa60f71dfd60b7c15b363150b113011d3f31a5da`. The executable source candidate produced by this session is commit `20cdb05174479e193c79854daff23fcf5458d3d3`, tree `934121fc5f3fbbf141501d908045b8b242b4717f`.

| Workstream | Stage 2B disposition |
| --- | --- |
| C4 controller | Applicable bounded source engineering complete; targeted synthetic regression validated; actual Enhanced qualification deferred and fail-closed. |
| C4 coordinated runtime | Applicable bounded source engineering complete; targeted synthetic regression validated; actual Enhanced qualification deferred and fail-closed. |
| C5 documentation/browser/assurance | Source engineering complete for the supported bounded paths; targeted development validation complete; formal Standard qualification pending. |
| C6A managed packages | Source engineering complete for classification, consumer protection, alias checks and recovery seams; targeted validation complete; formal Standard qualification pending. |
| C6B managed caches | Applicable source engineering complete; targeted synthetic validation complete; actual Enhanced qualification deferred and fail-closed. |
| Qualification preparation | Exact current-source Standard selection and read-only preflight implemented. The formal autonomous qualification was not executed. |
| Archival | Not run. Formal C4–C6 qualification is not complete, so the conditional evidence-archive gate fails closed. Originals were not moved or deleted. |

The authority flags remain `execution_authorization=false` and `operational_trust=false`. C7–C8 and Enhanced qualification remain outside this session. The final published documentation HEAD/tree is `b6d93c7c2f5fd68b6db6d7b71f1f86bb82b1f887` / `979b233f2749cd39e48748c21523b08fa35b6cd0`; the executable qualification identity remains the separate source commit/tree above.

Before replacing PR #667, the exact prior PR body was preserved at [the SHA-associated PR history record](p4-pr-667-history-at-11c13fea.md). The PR remains open, Draft and unmerged.

## Preserved historical foundations

The original C1, C2, additive C2-to-C3 and C3 evidence remains separately traceable at its recorded executable identities. No historical evidence, signature, receipt, or retained archive was rewritten or substituted for current-source evidence. The existing P2/P3 lifecycle authority, C1 dependency/lease authority, C2 effect/resource observers, C3 trust boundary and automated development reviewer were reused.

## Inherited defects corrected

| Defect | Correction and evidence |
| --- | --- |
| Explicit qualification scratch configuration was shadowed by the general developer scratch setting. | `dev_storage_browser.py` now gives `POCKETLAB_P4_QUALIFICATION_TMPDIR` precedence. The C5 regression passed. |
| Component inventory represented pre-removal observations without a terminal reconciliation contract. | Added schema-validated terminal inventory reconciliation, exact retained-root re-observation, removed-root absence checks and immutable controller source publication before projection. C4 component/controller regressions passed. |
| Controller cleanup could project without a schema-valid producer-owned source record. | Added the controller source publication boundary and exact retry/no-clobber behavior. The disposable controller source-publication regression passed. |
| Runtime cleanup had the same pre-removal limitation. | Added terminal reconciliation and retained-root identity checks to the coordinated-runtime path; protected and unresolved states remain ineligible. C4 regressions passed. |
| Assurance and cache subprocess consumers were not represented for their full read lifetime. | Added assurance readback/compare consumer participation and a managed cache process scope around supported subprocess consumption. Consumer-census, dependency and cache regressions passed. |
| Direct import of `release_source_package.py` could not resolve the repository archive observer. | Added a bounded repository-local import fallback and descriptor/mount identity checks. The focused release-package suite passed `23/23`. |

## Implemented integration

The source changes connect the producer-owned observations to the existing authority chain rather than introducing a new lifecycle manager:

- C4 controller and runtime paths now publish terminal component state, verify exact source/run/root identity, preserve protected and unresolved roles, and reject changed or ambiguous retained roots.
- C5 report, browser and assurance paths now re-read terminal/projection pairs, bind source and validation identity, participate in C1 reader leases, preserve raw/protected evidence, and keep interrupted publication fail-closed.
- C6A package classification now performs post-write review readback while the existing writer lease is held; release output validation checks descriptor and mount identity as well as the reserved namespace.
- C6B supported cache subprocesses now hold the managed process scope for the actual child lifetime; replacement publication retains exact forward/reverse lineage and the permanent reverse hold.
- `dev_storage_p4_qualification.py` provides exact current-source case selection and bounded preflight for `c4`, `c5`, `c6`, and `c4-c6`. It does not execute producer publication, lifecycle mutation, recovery, or Enhanced cases.

## Current catalog and Stage 2C selection

The authoritative catalog remains unchanged: 59 qualification cases, 20 registered operation scopes, 39 Standard cases and 20 Enhanced cases. The read-only current-source selectors produced:

| Selection | Cases | Expected receipts | Disposition |
| --- | ---: | ---: | --- |
| C4 | 17 | 17 | Prepared; not executed |
| C5 | 35 | 35 | Prepared; not executed |
| C6 | 21 | 21 | Prepared; not executed |
| C4–C6 Standard | 39 | 39 | Prepared; not executed |

The complete current Standard inventory is the 17 shared/protected/historical rows `Q0-001`, `Q1-001`, `Q2-001`, `Q3-001`, `Q3-002`, `Q5-001`, `Q6-001`, `Q7-001`, `Q7-002`, `Q8-001`, `Q8-002`, `Q8-003`, `Q9-001`, `Q10-001`, `Q11-001`, `Q11-002`, `Q12-001`, plus the 22 producer rows `Q4-001`–`Q4-004`, `Q8-004`–`Q8-013`, `Q8-018`–`Q8-019`, `Q9-002`–`Q9-005`, and `Q9-010`–`Q9-011`. Enhanced actual cases remain `Q4-005`–`Q4-008`, `Q8-014`–`Q8-027`, and `Q9-006`–`Q9-009`; none was executed.

## Bounded validation evidence

All checks below were run serially against the clean executable candidate before documentation reconciliation.

| Command or scope | Result |
| --- | --- |
| Affected Python compilation, JSON/schema preflight | PASS; 71 schemas parsed/validated |
| `task lite:dev:storage:p4:c4:regression` | PASS; 17 passed in 0.48s |
| `task lite:dev:storage:p4:c5:regression` | PASS; 33 passed in 1.96s |
| `task lite:dev:storage:p4:c6:regression` | PASS; 35 passed in 0.97s |
| `tests/dev/test_release_source_package.py` | PASS; 23 passed in 0.63s |
| Package/cache/dependency focused set | PASS; 76 passed in 2.73s |
| `task lite:dev:storage:p4:c1:regression` | PASS; 74 passed in 7.51s |
| `task lite:dev:storage:p4:c2:authority:regression` | PASS; 17 passed in 0.55s |
| `task lite:dev:storage:p4:c3:regression` | PASS; 60 passed in 8.63s |
| Authority/current-source/historical/qualification compatibility set | PASS; 54 passed in 9.76s |
| P4 selection tests | PASS; 8 passed in 1.44s |
| Focused source identity, package, browser, recovery and protected-domain regressions | Included in the bounded lanes above; no prohibited Enhanced operation was invoked. |

The source integration digest is `a74e017a6c13e5e4ae20557d50ba50ad7571972cf24c6b1dbf67f82f4ee9b275`; the contract fingerprint is `448a4bb37cdfb1d43debc006fed5a4bfafb0ddb64d8bceb3859e56fa87b2a7ef`; the Stage 2C selection-schema digest is `70674474ed380e90e5d68a3f53270b0740c175023313ac2788ad1f03e5df64a3`.

No broad `task lite:check`, `task lite:docs:check`, full C3 qualification, full 22-case historical rerun, broad browser suite, heavy scan, actual Enhanced case, production fixture, device mutation, NAS mutation, or operational signing was performed. No isolated actual Standard producer/lifecycle qualification fixture was promoted to evidence; the formal Standard runner remains a Stage 2C activity.

## Stage 2C and archival boundary

The exact commands and prerequisites are in [the Stage 2C handover](p4-stage-2c-standard-qualification-handover-2026-12-11.md). The current preparation tasks are read-only selectors and intentionally report `PREPARED_FOR_STAGE2C_NOT_EXECUTED`; they are not formal qualification commands.

The requested qualification-evidence archive was **not run**. The required precondition—fully complete applicable C4–C6 qualification, including formal Standard execution and required review/recovery evidence—does not hold. Therefore no NAS mount was used, no archive path or digest exists, no archive copy was created, and no local evidence was deleted. Any future archival run must first perform the read-only verification and fail closed for incomplete, active, partial, blocked, quarantined, unknown, or unreferenced artifacts.

The bounded read-only archive gate inspected the repository contract, Taskfile targets and repository-owned qualification manifests without reading secret files. It found 54 historical run manifests: 7 `PASS`, 21 `AWAITING_OPERATOR`, 23 `BLOCKED`, 2 `RUNNING` and 1 `PREPARED`. No manifest was bound to the Stage 2B executable source or published head. Active Playwright MCP processes were also present. These active/resumable and non-complete states independently fail the archive gate; no process or evidence cleanup was attempted. NAS `findmnt`/`df`, archive creation, manifest hashing and tar extraction comparison were deliberately not run because the prerequisite failed before destination access.

## Rollback and forward boundary

Rollback is source-only and should use reviewed forward revert commits in dependency order: qualification-selector/documentation reconciliation, producer integration, then the shared source correction only if its affected compatibility regressions are also reviewed. Do not alter historical evidence, external trust, runtime/device state, or retained archives. The branch remains open, Draft and unmerged.
