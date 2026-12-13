# P4 Stage 2C Continuation — Q8-003 Allocation and C4–C6 Standard Closure

Date: 2026-12-13
Branch: `feat/dev-storage-p4-producer-integration`
PR: [#667](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/667)

## Executive disposition

The owner-approved Option B continuation completed the missing Standard allocation boundary and closed the applicable C4–C6 Standard development profile.

| Area | Disposition |
|---|---|
| Q8-003 allocation infrastructure | VERIFIED |
| Standalone Q8-003 | `Q8_003_STANDARD_QUALIFIED` |
| C4 controller/runtime | Standard compatibility/shared scope qualified; actual Enhanced cases deferred |
| C5 documentation/browser/assurance | STANDARD — CLOSED — DEVELOPMENT QUALIFIED |
| C6A managed compressed packages | STANDARD — CLOSED — DEVELOPMENT QUALIFIED |
| C6B managed GitHub/PyPI caches | Source and synthetic validation preserved; actual Enhanced cases deferred |
| Aggregate C4–C6 Standard profile | `STANDARD_DEVELOPMENT_QUALIFIED`, 39/39 |
| Read-only aggregate replay | PASSED; no mutation and no re-signing |
| Enhanced | 20 excluded, zero executed, deferred and fail-closed |
| Execution authorization | false |
| Operational trust | false |
| Qualification grant | false |
| NAS/external archival | NOT PERFORMED |
| P4-C7/P4-C8 | NOT STARTED |

This is development qualification under the existing machine-administered technical-separation model. The automated reviewer is not an independent human or operational authority.

## Exact source and contract identity

The previous blocked publication was `0cac25cc2af749ccbb71c678e17439bb68703ad2` / tree `6b042081355d4015e6500da1a895f9bcd276c44a`.

The executable candidate used for both standalone and aggregate qualification was:

- HEAD: `f7e8bca0c63c10ccf4bfd67d91c73a4e232d9e24`
- tree: `cca72be6a01ed6087d99d18aeb0c366bce15f17e`
- contract digest: `6475e671fe2f38c9a254ca147d4b7ab42b8e6a25ab7fadbe9a4b8bc219e0e41f`
- catalog digest: `4bc1bc9991e8dba7c12e51ad6add682793426dc5383bcdcd16200c862315dce9`
- integration digest: `a74e017a6c13e5e4ae20557d50ba50ad7571972cf24c6b1dbf67f82f4ee9b275`

The candidate was tracked-clean during qualification. The additive ledger record is [increment 21](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p4-producer-integration/contracts/dev-storage/p4-source-reconciliation.json).

## Why the previous run stopped

Run `80c1221ce11b431bb4d843b8a3697e91` stopped at Q8-003 with `P4_ALLOCATION_INDEPENDENT_REVIEW_REQUIRED`. The missing item was not a generic test fixture: the review context lacked the descriptor binding the actual fresh FUSE mount, allocation socket, service public key and exact Q8-003 scope.

The prior evidence root, checkout and scratch remain preserved:

- `/home/dj/p4s/stage2c-standard-20261211T212000Z`
- `/home/dj/p4s/pocketlab-p4-qualification-80c1221ce11b431bb4d843b8a3697e91`
- `/home/dj/p4/p4-80c1221c`

No prior receipts, journals, private keys or failure metadata were modified.

## Option B provisioning

The continuation reused the existing C3 machine-administered model and the existing allocation service, case runner, receipt authority, resource checks and aggregate verifier. It did not create a generic privileged execution platform or a second lifecycle/evidence authority.

The bounded Q8-003 service used:

- separate non-root allocation service identity: UID 999 / GID 986;
- non-root qualification executor: UID/GID 1000;
- fresh state, socket, key, mount and evidence roots;
- fresh Ed25519 allocation-service key, with public-key fingerprint bound to the reviewed Q8-003 scope;
- socket peer-identity checks and exact mount identity;
- signed baseline and terminal-frozen allocation observations;
- administrator-controlled service stop and exact mount teardown.

The host FUSE policy was temporarily adjusted for the owned run because the existing service requires `allow_other`; the original policy content and mode were restored during cleanup. No persistent host security configuration, sudoers entry, service, kernel setting, Windows setting or unrelated mount policy was left changed.

## Standalone Q8-003

Run: `c7df099d8d3c4231900670eb4cd006d3`
Evidence: `/home/dj/p4s/stage2c-q8-003-20261212T235128Z-r6`

Disposition: `Q8_003_STANDARD_QUALIFIED`.

- allocation public-key fingerprint: `319c5209e95e48948764e37312120859985281e3404a3dbb98eb9e6ed7e7a3c1`
- proof digest: `937392b724015988fc3bad86e2e3416d1b66f1f1058dba05903b9e4262a6784b`
- receipt digest: `86c5831cb34f79bf02bea31c7b02a0e4e8b1a694446bb7e341380393f5c1f361`
- virtual aggregate result summary: 507,904 bytes
- signed proof aggregate peak: 520,192 bytes
- archive/restore peak: 28,672 bytes
- staging peak: 20,480 bytes
- terminal readback: passed
- source preservation, archive integrity, restore equivalence and resource constraints: passed
- host physical backing allocation: not measured

The standalone service, mount, temporary identity and run-owned resources were reconciled. The standalone receipt was not reused in the aggregate run.

## Aggregate Standard qualification

Run: `ec914ff3c03f42d293621134921537f5`
Evidence: `/home/dj/p4s/stage2c-standard-20261212T235258Z-r9`

The aggregate runner produced:

- Standard required: 39
- Standard completed: 39
- Standard failed: 0
- Standard missing: 0
- Enhanced excluded: 20
- Enhanced executed: 0
- verified receipts: 39
- review: `cc6f0582019bbf4422604abd18004eb7bb99d422fd453b45591d5f3ccb78d558`
- reviewer: `automated-development-reviewer`
- independent human review: false
- journal reservations: 22 released, 0 reserved, no other states
- cleanup: 0 active processes, 0 active reservations, terminal fixture state

### Standard case inventory

All of the following were executed and verified in the aggregate run:

- Shared/protected/historical: Q0-001, Q1-001, Q2-001, Q3-001, Q3-002, Q5-001, Q6-001, Q7-001, Q7-002, Q8-001, Q8-002, Q8-003, Q9-001, Q10-001, Q11-001, Q11-002, Q12-001.
- Producer publication: Q4-001, Q4-002, Q4-003, Q4-004.
- Standard lifecycle: Q8-004, Q8-005, Q8-006, Q8-007, Q8-008, Q8-009, Q8-010, Q8-011, Q8-012, Q8-013, Q8-018, Q8-019.
- Standard recovery: Q9-002, Q9-003, Q9-004, Q9-005, Q9-010, Q9-011.

The excluded Enhanced inventory was Q4-005, Q4-006, Q4-007, Q4-008, Q8-014–Q8-017, Q8-020–Q8-027 and Q9-006–Q9-009. No equivalent actual Enhanced operation was invoked outside the runner.

## Aggregate Q8-003 proof

The aggregate Q8-003 evidence is distinct from the standalone run:

- allocation public-key fingerprint: `56e7c2c8ef861a8081f734ab081a1aa1d3f04de3aa02f48a543b523d5bcaa479`
- mount identity: `b42561e8feb88bb16007989625c7f9dd9dcccec7ae0fc19d5368fb0872e39338`
- receipt digest: `355fd0febeb59692d8c6b6425db7ae5154e535e7fd7c649c9a6ef18f64193f3e`
- proof digest: `58428e07b90846ffa03f4ce93e91d0e889476452e535ba5cad8aea04a6c6c951`
- metric: `committed-virtual-filesystem-allocation`
- block size: 4,096 bytes
- virtual capacity: 4,294,967,296 bytes
- baseline/final free virtual bytes: 4,294,955,008 / 4,294,455,296
- inode capacity: 8,192
- baseline/final free inodes: 8,189 / 8,117
- peaks: aggregate 520,192; archive 20,480; archive/restore 28,672; staging 20,480; metadata 462,848; restore 8,192; source 24,576; temporary 4,096
- configured limits: aggregate 268,435,456; archive/restore 134,217,728; staging 67,108,864; temporary 67,108,864
- allocation mutations: 192
- terminal disposition: terminal-frozen
- host physical backing allocation measured: false

## Defects corrected during qualification

1. The aggregate cleanup snapshot included fields outside the signed Standard result contract. The cleanup result therefore failed schema validation after all cases had passed. Commit `f7e8bca` restricted the cleanup snapshot to the schema-owned fields and added a regression; the fresh aggregate then passed.
2. Earlier continuation corrections preserved the actual accounting binding context, prevented interrupted-recovery seed authority from inheriting a same-case receipt, and bound recovery probing to the active store. These fixes were retained in the executable candidate and covered by the focused regression set.
3. The prior late-discovery pattern was corrected operationally: Q8-003 was executed and replayed standalone before the fresh aggregate run, and the Standard preflight reported all 15 readiness checks true.

## Verification and replay

The first repository replay command completed successfully:

```text
POCKETLAB_P4_STAGE2C_EVIDENCE_ROOT=/home/dj/p4s/stage2c-standard-20261212T235258Z-r9 \
task lite:dev:storage:p4:c4-c6:standard:replay
status=passed
mutated=false
re_signed=false
```

A subsequent direct verifier invocation was read-only and returned `write_performed=false`, `matches_retained_result=true`, 39/39 complete and 20/20 Enhanced excluded. A second normal replay attempt was correctly rejected by the no-clobber guard because the passing `read-only-replay.json` already existed; it did not indicate evidence corruption.

The final aggregate checks were all true: case inventory, cleanup, contract identity, Enhanced exclusion, independent effects, journal, protected domains, receipt integrity, recovery lineage, reservations, resources, review completeness and source identity.

## Storage and cleanup

The final aggregate evidence root was sanitized to approximately 261 MiB before reporting. Run-scoped npm/browser/home/scratch caches and private executor material were removed from that current aggregate evidence root only; signed receipts, observations, reviews, journal database, authoritative lifecycle archives, result and replay records were retained.

To recover host storage, the following were removed only after exact process/mount checks:

- 34 inactive, rebuildable failed qualification checkout trees under `/home/dj/p4s/pocketlab-p4-*`, excluding the explicitly preserved `80c1221c…` checkout;
- 33 inactive failed-run scratch roots under `/home/dj/p4/p4-*`, excluding `p4-80c1221c` and the separate FUSE probe scratch;
- the current successful aggregate and standalone checkouts/scratch had already been removed after their own cleanup checks.

Failed evidence roots, historical C1–C3 evidence, the prior blocked checkout/scratch, and local qualified evidence were not deleted. No unrelated processes or mounts were terminated. No NAS access or external archive was performed.

## Validation ledger

| Check | Result |
|---|---|
| Python compilation | PASS |
| `git diff --check` | PASS |
| focused Stage 2C/C2B/case-runner tests | 42 passed |
| Standard readiness preflight | READY, 15/15 |
| standalone Q8-003 execution | PASS |
| standalone Q8-003 replay | PASS, read-only |
| aggregate Standard qualification | PASS, 39/39 |
| aggregate read-only replay | PASS |
| direct no-write aggregate verification | PASS |
| `task lite:check` | Deferred by session scope |
| `task lite:docs:check` | Deferred by session scope |
| Enhanced actual qualification | Not executed |
| operational signing/activation | Not performed |
| NAS archival | Not performed |

## Qualification gate and deliverable reconciliation

The complete 36-deliverable and 51-gate reconciliation is in [increment 21](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-p4-producer-integration/contracts/dev-storage/p4-source-reconciliation.json).

- C4 gates: applicable Standard compatibility/shared gates passed; actual controller/runtime lifecycle and recovery gates remain Enhanced-deferred.
- C5 gates: all ten Standard gates passed for the current source.
- C6A gates: all nine Standard gates passed for the current source.
- C6B gates: all ten actual-cache gates remain Enhanced-deferred with zero execution.
- Shared S2 gates: Standard source, authority, resource/effect, review, cleanup and authority-flag checks passed; Enhanced exclusion is independently recorded.

The 36 S2B backlog associations remain exact and unmatched count is zero. The original P4 requirements and blocker identities remain preserved; global P4 closure is not asserted.

## Repeatable commands

Read-only preflight:

```bash
POCKETLAB_P4_SYFT=/home/dj/pocket-lab-lite/.pocketlab-dev/tools/documentation-security/bin/syft \
task lite:dev:storage:p4:standard:preflight
```

Standalone Q8-003 requires a new evidence root for a new run:

```bash
POCKETLAB_P4_Q8_003_EVIDENCE_ROOT=/home/dj/p4s/<new-run-root> \
task lite:dev:storage:p4:q8-003:standard:qualify
```

Full Standard qualification requires a new evidence root and fresh run:

```bash
POCKETLAB_P4_SYFT=/home/dj/pocket-lab-lite/.pocketlab-dev/tools/documentation-security/bin/syft \
POCKETLAB_P4_STAGE2C_EVIDENCE_ROOT=/home/dj/p4s/<new-run-root> \
timeout 9000 task lite:dev:storage:p4:c4-c6:standard:qualify
```

Read-only replay:

```bash
POCKETLAB_P4_STAGE2C_EVIDENCE_ROOT=/home/dj/p4s/<completed-run-root> \
task lite:dev:storage:p4:c4-c6:standard:replay
```

Replay is safe against a completed immutable evidence root; a new qualification run must never reuse an existing evidence root.

## Remaining boundaries

Enhanced actual qualification, operational trust/activation, external archival, P4-C7/P4-C8 and broad repository gates remain outside this closure. The next review is Stage 2D read-only qualification review. Historical evidence remains source-bound and separate.
