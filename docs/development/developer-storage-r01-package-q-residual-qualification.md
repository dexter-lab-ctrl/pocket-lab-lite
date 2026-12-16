# Pocket Lab Lite R01-001 Package Q-R residual qualification

## Executive disposition

`R01-001 PACKAGE Q-R CORRECTIVE CONTINUATION COMPLETE — PACKAGE Q REMAINS PARTIALLY QUALIFIED`

The exact corrected implementation qualified by this continuation is:

- commit `bc2230a874ce22695fddd1e050a1d9de6e4ca161`
- tree `3fc65dc0d2279d3ee0a376e72b30d5248390432d`

The original 5,000/mixed failure is resolved under its original 1,800-second case budget. The complete repository-declared 16-case synthetic benchmark matrix passed applicable gates, both existing Taskfile performance/stress workloads passed, the Syft-dependent package case executed without the earlier skip, and the affected cumulative P2/P3/P4/P5 regression passed.

Package Q is not declared fully closed. R01-001, R01-016 and R01-026 remain `PARTIAL` because live external producer/download authority, live external trust-anchor qualification, and the corresponding full external-boundary regression are outside the authorized local qualification boundary. Local fixture success is not represented as production external-service qualification. PR #668 remains open, draft and unmerged; no merge, deployment, release or production activation was performed.

The compact machine-readable evidence is in the repository's [`contracts/dev-storage/audit/r01-001-q/`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/tree/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q) directory, especially:

- [`qr-qualification-summary.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-qualification-summary.json)
- [`qr-root-cause-analysis.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-root-cause-analysis.json)
- [`qr-before-after-performance.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-before-after-performance.json)
- [`qr-benchmark-phase-analysis.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-benchmark-phase-analysis.json)
- [`qr-behavioral-coverage.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-behavioral-coverage.json)
- [`qr-requirement-qualification.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-requirement-qualification.json)
- [`qr-finding-qualification.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-finding-qualification.json)
- [`qr-closure-gates.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-closure-gates.json)

## Exact-source and publication identities

| Identity | Commit | Tree | Meaning |
| --- | --- | --- | --- |
| Q-R starting published feature | `1edd758f31e44c02b04fabd0c19c3fe7bccdd9a7` | `ef4f5e11398e50f17c3f4c3aa50d6580a84d4764` | Published continuation baseline |
| Previous Q implementation tested | `ee6f6f67b325c484c8acfad46fe387fa7ed569d6` | `c8b14da813cae7a7f86aafd69efaeda90c5d0e37` | Historical failed benchmark source |
| Q-R final implementation tested | `bc2230a874ce22695fddd1e050a1d9de6e4ca161` | `3fc65dc0d2279d3ee0a376e72b30d5248390432d` | Exact source for corrected product qualification |
| Evidence publication | `422d56597d4816eb164587af918ed798ca0955e6` | `0725a77823c129f438d348e41167817842fa2dd3` | Pushed compact evidence/docs/test publication |

The five corrective implementation commits are source-bound in `qr-root-cause-analysis.json`. The final evidence publication must be read back externally after commit/push; it must not be confused with the exact implementation commit above.

## QR-0 — baseline, evidence recovery and isolation

The continuation used session `r01-001-qr-jHUJjT` and one detached worktree on native ext4 (`/dev/sdd`, device identity 2096). The primary checkout remained clean and the feature branch was aligned with its remote at the start. `main` remained unchanged at `d6815700eaad9ea829b48c7b60a762659264aabd` / `edbe75e36f6ac44e06076d951e537c8e0d3c72a2`.

The ten requested historical artifacts were found and digest-checked. The prior failed result was retained rather than overwritten. No live NATS, operational SQLite, PM2, Server Phone, GitHub/PyPI download endpoint or external trust service was accessed. No operational process or protected original was modified.

Environment and resource details are recorded in [`qr-resource-observations.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-resource-observations.json). The qualification used Python 3.14.4, pytest 9.1.0, SQLite 3.46.1, cryptography 49.0.0, Task 3.50.0 and Syft 1.50.0. The filesystem was native WSL2 ext4, with procfs, descriptor identity, hardlinks, sparse files, symlinks and SQLite WAL available.

Disposition: `PASS` for the isolated local prerequisite boundary.

## QR-1 — mixed 5,000 failure diagnosis

The historical benchmark had 1,343 samples and 1,062 invocations. Initial cold convergence completed at sample 1,061 with 5,000 verified and zero unresolved. The later payload/dirty-revision phase invalidated `browser-summaries`; the first dirty sample showed 2,500 verified and 2,500 unresolved, and the run ended at 4,500 verified and 500 unresolved with `R01_CASE_BUDGET`. The historical result reported null `convergence_seconds` because the later failure reset that field. It did not prove that cold convergence had failed.

The bounded profile identified `Ledger.project`, `Ledger.probe`, `ProofReader.probe`, ledger row reconstruction and pagination scope stamping as the material product costs. SQLite, policy validation, fixture/oracle calculation and sample serialization were measured separately as harness contributors. The failure was therefore not reclassified as harness-only and no acceptance phase was removed.

Root cause: dirty-generation invalidation was too broad, retained namespace observations could be stale relative to current membership, and an invalid retained continuation path could repeat or starve bounded work. This combination produced repeated reducer/proof work and incomplete post-mutation coverage. The exact hypotheses and source symbols are in [`qr-root-cause-analysis.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-root-cause-analysis.json).

Disposition: `PASS` for diagnosis and reproduction.

## QR-2 — corrective implementation

The targeted corrections were:

1. fair current-generation refresh scheduling to prevent stale refresh starvation;
2. narrower dirty-generation invalidation;
3. rebasing retained namespace observations against current membership;
4. safe reset of an invalid dirty continuation cursor, while preserving fail-closed behavior for an invalid cursor in the same generation;
5. overflow benchmark result disposition that evaluates capacity-specific gates without fabricating convergence measurements.

The corrections preserve exact source generation, owner, device/inode/mount identity, artifact identity, proof, policy, reservation and projection bindings. The minimal diagnostic and focused accounting/convergence regressions passed before escalation.

Disposition: `PASS`.

## QR-3 — behavioral coverage reconciliation

The original C/D/E manifests contained 119 records previously classified static-only. The current matrix individually reconciles all of them:

| Disposition | Count |
| --- | ---: |
| Behaviorally reused from wider actual regression corpus | 111 |
| Behaviorally added in the QR fixture | 6 |
| Bounded fault-model evidence | 1 |
| Explicitly unsupported privileged-device capability | 1 |
| Remaining partial records | 0 |

The source-guard tests remain identified as source/static evidence; they were not silently relabeled as runtime behavior. The targeted QR fixture exercises a real local wheelhouse/package-manifest/offline proof path, unsafe native objects, permission-denied behavior and failure propagation. The route matrix covers docs summary/tree, browser summary/tree, security, controller, runtime, managed source package, GitHub cache and PyPI cache. GitHub/PyPI live downloads remain substituted by controlled local responses under the explicit boundary.

Disposition: `PASS` for the local and bounded record universe; external-service limitations remain in F002/F004.

## QR-4 — residual authority, trust and Syft

The approved Syft 1.50.0 binary was available at the pre-existing approved tool location. Its version, Git commit and SHA-256 were recorded. `test_r01_real_reviewed_package_accounting` executed as part of an 83-test focused P4 trust/authority/package lane and passed; the earlier Syft-dependent skip is closed for this source.

Local disposable cryptographic fixtures exercised Ed25519 verification, anchor/request/response identity, chronology, replay, stale/future/malformed proof, package/review/manifest mismatch, migration fencing, current-proof invalidation and protected evidence behavior. This is local trust-fixture qualification, not live external trust-anchor qualification.

F002, F003 and F004 therefore remain partially qualified at their explicitly named live boundaries. F001 and F005 remain bounded PASS.

Disposition: `PARTIAL` for the complete authority/trust scope; local qualification passed.

## QR-5 — complete performance matrix and stress

All 16 repository-declared scale/profile cases passed under the existing limits. Compatible benchmark JSON results and their result-contract validators both exited zero. The 8,193 cases passed the explicit overflow/capacity-fail-closed gates; convergence, routine latency, cached Status and independent oracle were correctly `not_applicable` for an intentionally rejected above-ceiling workload, not treated as fabricated passes.

| Scale | Stable | Mixed | Maximum peak RSS |
| ---: | --- | --- | ---: |
| 100 | pass, 1.741 s convergence | pass, 1.704 s convergence | 46,505,984 |
| 256 | pass, 5.129 s | pass, 5.706 s | 48,214,016 |
| 544 | pass, 14.214 s | pass, 14.164 s | 49,836,032 |
| 1,000 | pass, 34.500 s | pass, 35.204 s | 51,961,856 |
| 2,500 | pass, 163.404 s | pass, 165.432 s | 57,798,656 |
| 5,000 | pass, 593.401 s | pass, 570.357 s | 67,383,296 |
| 8,192 | pass, 1,506.442 s | pass, 1,505.450 s | 80,187,392 |
| 8,193 | pass capacity-fail-closed | pass capacity-fail-closed | 76,021,760 |

The corrected 5,000/mixed result completed in 606.787 seconds wall time and 600.845 seconds CPU time, with 500 invocations, 4,999 verified and zero unresolved at confirmed absence. Cached Status median was 0.0333 seconds and routine median 2.1005 seconds. The prior result consumed the full 1,800-second case budget, ended at 4,500/500 and used 1,062 invocations. The before/after details are in [`qr-before-after-performance.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-before-after-performance.json).

The existing Taskfile performance workload passed at scale 100/mixed. The existing stress workload passed at scale 8,192/stable in 1,541.833 seconds wall time, converging in 1,519.727 seconds with peak RSS 76,042,240 bytes. It completed on convergence before its 3,600-second case allowance; this report makes no sustained one-hour endurance claim because the current benchmark contract did not require an additional sustained phase.

Disposition: `PASS` for the repository-declared synthetic matrix and authorized Taskfile workloads. This does not claim uncontracted tree, live-authority, crash-endurance or Windows physical-backing performance.

## QR-6 — exact-source cumulative requalification

The current source census, authority matrix, pure A/B regressions, C/D/E/F lanes, focused Syft/P4 lanes, P5 deterministic/native/authority/durability lanes, P5 cumulative lanes, P3 regression, P4 static and P4 regression all completed at the corrected implementation source. Representative results:

| Lane | Result |
| --- | --- |
| Package C | 53 passed |
| Package D | 46 passed |
| Package E | 57 passed |
| Package F | 24 passed |
| P5 accounting | 38 passed |
| P5 regression | 87 passed |
| P3 regression | 176 passed |
| P4 regression | 241 passed, 1 explicit skip |
| Focused P4 trust/authority/package | 83 passed, no Syft skip |

The one P4 regression skip is an already-scoped environmental/fixture case and is not converted to pass. No operational effect was executed.

Disposition: `PASS` for affected cumulative local regressions.

## QR-7 — requirements, findings and gates

The complete requirement and gate records are machine-readable in [`qr-requirement-qualification.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-requirement-qualification.json), [`qr-finding-qualification.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-finding-qualification.json) and [`qr-closure-gates.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-closure-gates.json).

### R01-001 through R01-030

| Requirement | Previous | QR-R result | Evidence / limitation |
| --- | --- | --- | --- |
| R01-001 | PARTIAL | PARTIAL | Local coordinator/profile/trust qualified; live external authority remains open |
| R01-002 | PARTIAL | PASS | Corrected reducer and matrix convergence |
| R01-003 | PASS | PASS | Exact disposable binding and cumulative regression |
| R01-004 | PASS | PASS | Native identity/proof; privileged mount/device cases bounded |
| R01-005 | PARTIAL | PASS | Continuation and dirty-cursor correction |
| R01-006 | PASS | PASS | Oversized/multi-namespace fixtures |
| R01-007 | PASS | PASS | SQLite durability/recovery |
| R01-008 | PARTIAL | PASS | Current cross-cycle reduction through supported ceiling |
| R01-009 | PASS | PASS | Identity/ancestor conflict exclusion |
| R01-010 | PASS | PASS | Conservative ambiguity behavior |
| R01-011 | PASS | PASS | Dirty generation and nested proof behavior |
| R01-012 | PASS | PASS | Stat/temporal/Status behavior |
| R01-013 | PARTIAL | PASS | Replacement and confirmed absence |
| R01-014 | PARTIAL | PASS | Nonempty supported aggregates complete; 8,193 remains overflow-incomplete by contract |
| R01-015 | PASS | PASS | P2 protection/policy boundary |
| R01-016 | PARTIAL | PARTIAL | Local signed review/current proof passes; live external trust remains open |
| R01-017 | PARTIAL | PASS | Exact threshold/hysteresis/overflow behavior |
| R01-018 | PASS | PASS | Independent dimensions retained; Windows/NAS physical capacity not measured |
| R01-019 | PASS | PASS | Private bounded SQLite/proof storage |
| R01-020 | PASS | PASS | Legacy isolation and derived quarantine |
| R01-021 | PASS | PASS | Atomic publication and recovery |
| R01-022 | FAILED | PASS | 5,000/mixed, 8,192, 8,193 and Taskfile stress requalified |
| R01-023 | PASS | PASS | Existing coordinator modes |
| R01-024 | PASS | PASS | Read-only Status and Preview |
| R01-025 | PASS | PASS | State/result binding and diagnostics |
| R01-026 | PARTIAL | PARTIAL | 119 C/D/E records reconciled; full external/privileged boundary remains open |
| R01-027 | FAILED | PASS | Complete repository-declared 16-case matrix plus Taskfile workloads |
| R01-028 | PASS | PASS | Taskfile integration |
| R01-029 | PARTIAL | PASS | Current docs/source/evidence identity reconciliation |
| R01-030 | PARTIAL | PASS | Independent handover, exact-source records and rollback guidance |

The previous 17 passing requirements did not regress. Two previous failures were corrected. Three requirements remain partial; this is why the package is not called complete.

### Findings and census continuity

- F001: bounded PASS; canonical nested ownership and conflict handling requalified.
- F002: PARTIAL; exact local producer/class/profile authority passes, live producer endpoints remain outside scope.
- F003: PARTIAL; corrected accounting/convergence and identity binding pass in native/disposable fixtures, but full live producer dispatch remains open.
- F004: PARTIAL; local cryptographic/current-proof/package-review behavior passes, live external anchor remains open.
- F005: bounded PASS; synthetic fixture admission remains isolated.
- CENSUS-001 through CENSUS-005: preserved as historical source census findings; no finding was renumbered or erased.

## QR-8 — evidence, storage and publication

Tracked evidence is compact and sanitized. Raw benchmark logs, profiles, fixture databases and historical failure artifacts remain session-owned outside the commit. No private key, token, operational database, live endpoint or private NAS path is committed.

The qualification root peaked at approximately 724 MiB logical usage, with approximately 43 MiB of evidence, 507 MiB of worktree and 174 MiB of temporary fixture data. After process-drain verification, the exact session-owned worktree and temporary fixture directory were removed; approximately 681 MiB logical was removed and the retained evidence root is approximately 43 MiB. The final host measurement was `/dev/sdd` ext4, 1007G total, 104G used, 853G available, and 65,484,667 free inodes. Physical allocation reclamation is not claimed from rounded `df` output. Existing developer scratch collections were not broadly deleted; unknown, historical or disputed material was retained. No authorized NAS destination was available, so no NAS mount or archival claim was made.

The evidence publication commit and tree above were pushed and read back from the remote feature ref. A subsequent metadata-only commit may update this report's publication ledger; neither publication commit changes the qualified implementation source. The implementation qualification remains bound to `bc2230a874ce22695fddd1e050a1d9de6e4ca161` / `3fc65dc0d2279d3ee0a376e72b30d5248390432d`.

## Closure gate summary

`Q-G01`–`Q-G07`, `Q-G09`–`Q-G12`, `Q-G14`–`Q-G27` and `Q-G29` are satisfied for their bounded local definitions. `Q-G08`, `Q-G13`, `Q-G28` and the publication-dependent `Q-G30` retain the limitations described above. `QR-G01`–`QR-G10`, `QR-G12`–`QR-G16` and `QR-G18` are satisfied; `QR-G11`, `QR-G17`, `QR-G19` and `QR-G20` retain the named partial/publication boundaries. The authoritative individual records, including commands and evidence references, are in [`qr-closure-gates.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p5-automated-maintenance/contracts/dev-storage/audit/r01-001-q/qr-closure-gates.json).

## Corrective commit inventory

| Commit | Message | Scope |
| --- | --- | --- |
| `246ed7c8fc849fd212a991218298f36b278ba43d` | `fix(storage): prevent stale refresh starvation in bounded discovery` | fair current-generation refresh |
| `c4668214faf24280feddaf9871ca80565a3da175` | `fix(storage): narrow dirty-generation invalidation` | changed-scope invalidation |
| `5415a346e11a95aedeb2db6163f3c777f0fa3886` | `fix(storage): rebase retained namespace observations` | current namespace rebasing |
| `17b11a54f32879e2cd17e663a7611181591d90c5` | `fix(storage): disposition bounded overflow benchmarks correctly` | overflow gate semantics |
| `bc2230a874ce22695fddd1e050a1d9de6e4ca161` | `fix(storage): reset invalid dirty continuation safely` | invalid dirty cursor reset |

The evidence/test publication commit is separate and is not listed as a directly tested implementation revision until its source-equivalence is read back.

## Risks, limitations and rollback

Remaining limitations are the explicitly named live external producer/download authority, live external trust-anchor service, privileged native device/mount behavior, Windows physical-backing attribution and broader external-boundary regression. None is represented as a pass. The local benchmark does not claim sustained one-hour endurance merely because the stress timeout allowed it.

Rollback guidance is to revert the five corrective commits in reverse order only after a reviewed impact check, preserving all qualification evidence and the historical failed source. Do not use hard reset, force-push or destructive cleanup. If the feature branch must be synchronized locally, use the fast-forward-only commands below.

```bash
cd ~/pocket-lab-lite
git status --short --branch
git fetch origin --prune
git switch feat/dev-storage-p5-automated-maintenance
git merge --ff-only origin/feat/dev-storage-p5-automated-maintenance
git status --short --branch
git rev-parse HEAD
git rev-parse 'HEAD^{tree}'
```

This report intentionally stops at Package Q-R. It does not authorize P5 Stage 2, P6, P7, deployment, release, production maintenance, PR merge or marking PR #668 ready for review.
