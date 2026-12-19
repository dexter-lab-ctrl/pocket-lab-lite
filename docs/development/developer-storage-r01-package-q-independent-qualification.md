# R01-001 Package Q — independent qualification and corrective reconciliation

## Executive disposition

**R01-001 PACKAGE Q QUALIFICATION FAILED — REPRODUCED OUTSTANDING DEFECTS IDENTIFIED**

The exact final implementation revision qualified by this campaign is
ee6f6f67b325c484c8acfad46fe387fa7ed569d6 with tree
c8b14da813cae7a7f86aafd69efaeda90c5d0e37. The campaign independently
qualified the bounded source, fixture, trust, native, durability and cumulative
regression behavior that was safe to execute. It did not establish complete
R01 closure.

The decisive open result is the mandatory performance/convergence case at scale
5000 with the mixed profile. It reached the declared 1,800-second case budget
with 4,500 verified records and 500 unresolved records, emitted
R01_CASE_BUDGET, and returned benchmark disposition failed. The benchmark JSON
schema validator passed, but schema validity is not behavioral success. The
required stop condition therefore prevented scale 8192, scale 8193 and the
Taskfile stress workload from starting.

The final source is not ready for separate merge approval. PR #668 remains open,
draft and unmerged. No production activation, deployment, release, merge, Server
Phone access, operational database access, live NATS access or live external
producer download occurred.

## Repository and exact-source identity

| Field | Result |
|---|---|
| Repository | dexter-lab-ctrl/pocket-lab-lite |
| Feature branch | feat/dev-storage-p5-automated-maintenance |
| PR | #668, open, draft, unmerged |
| Q0 feature SHA/tree | 44f7d7b73394af3febaaa181e25490dfc51f99a6 / 8a5ce947a262d4b6deb91708a27fbca0ba3fb672 |
| Q0 main SHA/tree | d6815700eaad9ea829b48c7b60a762659264aabd / edbe75e36f6ac44e06076d951e537c8e0d3c72a2 |
| Final tested SHA/tree | ee6f6f67b325c484c8acfad46fe387fa7ed569d6 / c8b14da813cae7a7f86aafd69efaeda90c5d0e37 |
| Publication SHA/tree | Read back externally after the evidence-only commit; not self-embedded |
| Main modified | No |
| Source equivalence | The evidence/report publication changes only Q records and documentation; qualification-relevant source remains bound to the final tested SHA/tree |

Historical Package A and B source identities, including their original
checkpoints, remain historical. Package F remains a source-reconciliation
contract whose package_q.execution is intentionally not_executed; this report
and the Q audit records are the superseding execution evidence.

## Q0 — exact-source preflight

**Disposition: passed.**

The primary checkout was clean, the remote feature branch matched the expected
starting SHA, origin/main was unchanged, and PR metadata was read from GitHub.
A detached worktree was created at the exact feature SHA and later advanced only
through the three corrective/evidence source commits listed below. The worktree
was native ext4 on /dev/sdd, not a Windows-mounted path, NAS, or operational
directory.

Python 3.14.4, pytest 9.1.0, SQLite 3.46.1, cryptography 49.0.0, Task 3.50.0
and Chrome 149.0.7827.102 were available. Syft was unavailable and remains an
explicit unsupported dependency. HOME, TMP, XDG, state, validation and
development scratch roots were isolated to the session. NATS was pointed at an
unused loopback endpoint and no operational service was contacted.

The pre-existing repository-local temporary collection was classified as
protected or unknown and was not recursively inventoried, deleted or changed.

## Q1 — source consistency

**Disposition: passed.**

- Current source census: passed; 14 producers, 31 namespaces, 74 relationships,
  2,591 source files, 9,609 symbols, 12,200 regions, 54 entrypoints, 28,111
  forward/reverse edges, 30,502 predicates, 17 selectors, 9 real profiles,
  2 synthetic profiles, 2,248 regression definitions, 10 external boundaries,
  0 unresolved edges/errors/open items.
- Current authority matrix: passed; 9 real combinations, 2 synthetic
  combinations, 481 unsupported real combinations, 36 negative cases.
- Pure A/B regression: 22 passed, 6 subtests passed.
- Package F source task: source errors empty; 24 passed.

An initial wrapper mistake attempted to execute pytest files as shell commands
and returned permission denied. That invocation is retained as a wrapper
diagnostic, not a qualification result. The mandated pytest command was then
run correctly and passed.

## Q2 — behavioral coverage adequacy

**Disposition: partial.**

Collection found 180 C/D/E/F nodes:

| Class | Collected | Actual behavioral nodes | Static/source-only nodes |
|---|---:|---:|---:|
| C | 53 | 20 | 33 |
| D | 46 | 5 | 41 |
| E | 57 | 12 | 45 |
| F | 24 | structural/source reconciliation | 24 |

The 119 static-only C-E cases were not counted as runtime coverage. The source
manifests therefore do not close the 33 C negative cases, 41 D trust cases or
45 E filesystem/convergence cases by themselves. The separate
behavioral-coverage.json record maps the executed fixture routes, identifies
mocked boundaries, and lists the additional runtime parameterization still
needed.

## Q3 — producer and coordinator qualification

**Disposition: partial.**

The C source task and all 53 C regression nodes passed. Supplemental actual
fixture behavior passed for eight P4 real-route cases plus one cache-generation
case. These are controlled local producer/coordinator fixtures, not live
producer qualification.

| Route | Exercised interface | Result |
|---|---|---|
| Docs completion summary | disposable docs run, terminal receipt, summary publication | Passed in fixture |
| Docs report tree | report publication and tree/accounting readback | Passed in fixture |
| Browser completion summary | managed browser fixture and summary accounting | Passed in fixture |
| Browser report tree | browser report publication and accounting | Passed in fixture |
| Security summary | controlled security component derivative | Passed in fixture |
| Controller summary | controlled controller derivative | Passed in fixture |
| Runtime summary | controlled runtime provenance derivative | Passed in fixture |
| Managed source package | package review/accounting case | Unsupported: Syft unavailable |
| GitHub cache generation | controlled GitHub response and replacement lineage | Passed in fixture |
| PyPI cache generation | controlled wheelhouse/offline fixture in cumulative P4 regression | Passed in fixture |

Admission, exact producer/class/profile binding, reservation identity,
terminal proof, derivative publication and nonauthorizing accounting were
exercised in the bounded fixtures. The 481 unsupported real combinations
remain a declared matrix denominator, not 481 fabricated runtime tests.

## Q4 — trust and preservation

**Disposition: partial.**

The D source task and all 46 D nodes passed, with the static-only limitation
recorded above. A separate short-path native-ext4 rerun executed 31 local
cryptographic/trust/transport/package/migration cases and passed all 31. It
covered ephemeral Ed25519 signing and verification, request/response identity,
idempotent transport, local anchor chronology, migration lineage, package
review binding and read-only fencing.

The first run failed before transport startup because the long qualification
root made the Unix socket path 105 bytes; the source correctly rejects paths
of 104 bytes or more. That failure is preserved and classified as an
environment/path fixture limitation. The same test passed with a short,
session-owned native-ext4 pytest base.

No live external trust anchor, production signing key, operational trust
database or external service was accessed. F004 is therefore only qualified
within the local fixture boundary.

## Q5 — native filesystem, accounting and pressure

**Disposition: partial.**

The E source task and all 57 E nodes passed. The native task passed 4 selected
cases with 51 deselected, covering native cookies, oversized inventory and
nonempty cross-cycle convergence. Native ext4, device/inode identity, bounded
continuation, hardlink/overlap conservatism, sparse files and SQLite journaling
were available in the environment.

The benchmark used an independent fixture allocation oracle rather than
calling the production measurement function as its oracle. Passed benchmark
gates included independent oracle agreement, no false low pressure, bounded
RSS, no unauthorized effects and fixture/effect preservation where applicable.
The full E manifest still contains static-only future cases, and no claim is
made for Windows physical backing, NAS capacity, privileged mount relations or
unreproducible inode reuse.

## Q6 — durability and cumulative regression

**Disposition: passed for the applicable isolated lanes.**

| Lane | Result |
|---|---|
| deterministic | 38 passed, 1 deselected |
| authority | 38 passed, 1 skipped, 174 deselected; migration continuity 2 passed |
| durability | 15 passed, 19 deselected |
| accounting | 38 passed |
| policy | 18 passed |
| admission | 7 passed |
| scheduler | 4 passed |
| validate | 1 passed, 17 deselected |
| P5 regression | 84 passed |
| P3 regression | 176 passed |
| P4 static qualification | 8 passed |
| P4 regression | 241 passed, 1 Syft-dependent skip |

All databases and lifecycle fixtures were disposable. No production
migration, repair, activation or archive effect ran.

## Q7 — performance and stress

**Disposition: failed; escalation stopped by the required safety rule.**

The source-declared targets were cached Status median <=1 second, routine
median <=5 seconds, cooperative samples <=30 seconds and peak RSS <100 MiB.
The final-source benchmark matrix produced the following results. Status and
routine p95, CPU, I/O, invocation and gate details are retained in each JSON
artifact.

| Scale | Profile | Status median | Routine median | Peak RSS | Convergence | Result |
|---:|---|---:|---:|---:|---:|---|
| 100 | stable | 0.032s | 0.133s | 46.7 MiB | 3.00s | Passed |
| 100 | mixed | 0.033s | 0.131s | 46.9 MiB | 2.97s | Passed |
| 256 | stable | 0.033s | 0.191s | 48.1 MiB | 9.77s | Passed |
| 256 | mixed | 0.033s | 0.186s | 48.5 MiB | 9.53s | Passed |
| 544 | stable | 0.034s | 0.299s | 49.8 MiB | 26.77s | Passed |
| 544 | mixed | 0.033s | 0.299s | 50.7 MiB | 26.76s | Passed |
| 1000 | stable | 0.032s | 0.459s | 51.9 MiB | 65.45s | Passed |
| 1000 | mixed | 0.034s | 0.466s | 53.2 MiB | 66.16s | Passed |
| 2500 | stable | 0.038s | 1.127s | 55.0 MiB | 317.48s | Passed |
| 2500 | mixed | 0.033s | 1.048s | 57.6 MiB | 321.58s | Passed |
| 5000 | stable | 0.035s | 2.208s | 63.3 MiB | 1262.50s | Passed |
| 5000 | mixed | 0.035s | 2.263s | 64.4 MiB | not reached | Failed: R01_CASE_BUDGET |

The failed mixed run used 1,800 seconds of the declared case budget, 1,860
seconds of outer timeout, 1,787.531 CPU seconds, 67,567,616-byte peak RSS,
1,062 invocations and no unauthorized effects. The final accounting state was
partial with 4,500 verified and 500 unresolved records. The result validator
returned 0 because the JSON structure was valid; the benchmark itself returned
1 because the acceptance disposition was failed.

The Taskfile performance target was rerun separately at scale 100/mixed and
passed: task exit 0, validator exit 0, convergence 3.15 seconds and peak RSS
47,181,824 bytes. The Taskfile stress target and all 8192/8193 matrix cases
were not executed after the material scale-5000 mixed failure. They are not
passes.

## Q8 — corrections and requalification

The following corrections were implemented and requalified:

1. dev_storage_summary_authority.py and dev_storage_report_authority.py now
   permit documented shared namespace parents while requiring the exact owned
   run leaf to be private. This corrected the reproduced
   P3_PRIVATE_OWNERSHIP_REQUIRED fixture failure.
2. dev_storage_maintenance.py no longer consumes the bounded forward
   discovery page with advisory review refreshes; this corrected the reproduced
   assisted-mode starvation/nonconvergence.
3. C/D/E/P4 fixture tests were corrected where their setup contradicted the
   no-clobber, read-only migration, valid-path or full-policy contracts.
4. The benchmark fixture now uses the controlled TMPDIR, removes its
   fixture-owned empty namespace when absence is being proven, and scales its
   bounded reconciliation attempt cap with the declared workload size. The
   latter corrected the reproduced scale-256 mixed harness-only cap failure.

The original failures remain in the local evidence manifest. Requalification
passed for the corrected cases, but the independent scale-5000 mixed failure
remains after those corrections and is not hidden by a later pass.

## All R01 requirements

The authoritative acceptance source remains the F traceability artifact. The
following dispositions are summarized from
contracts/dev-storage/audit/r01-001-q/requirement-qualification.json.

| ID | Final status | Main evidence |
|---|---|---|
| R01-001 | PARTIAL | authority, producer, trust, native and cumulative fixtures |
| R01-002 | PARTIAL | accounting/native/benchmark; mixed 5000 incomplete |
| R01-003 | PASS | exact fixture binding and authority |
| R01-004 | PASS | descendant/native and derivative fixtures |
| R01-005 | PARTIAL | selected native continuation |
| R01-006 | PASS | oversized/native selected cases |
| R01-007 | PASS | SQLite durability/accounting |
| R01-008 | PARTIAL | mixed 5000 nonconvergence |
| R01-009 | PASS | identity/overlap selected cases |
| R01-010 | PASS | ambiguity conservatism |
| R01-011 | PASS | dirty-generation reproduction and requalification |
| R01-012 | PASS | Status/stat/refresh regressions |
| R01-013 | PARTIAL | replacement/absence bounded cases |
| R01-014 | PARTIAL | nonempty convergence not complete at mixed 5000 |
| R01-015 | PASS | P2 and policy regression |
| R01-016 | PARTIAL | local P4/read-only proof; external proof pending |
| R01-017 | PARTIAL | pressure gates pass where measured; high-scale partial remains |
| R01-018 | PASS | independent dimensions and fail-closed projections |
| R01-019 | PASS | private bounded SQLite and proof storage |
| R01-020 | PASS | legacy/schema/quarantine regression |
| R01-021 | PASS | publication/lease/savepoint recovery |
| R01-022 | FAILED | mixed 5000 case budget |
| R01-023 | PASS | coordinator modes and corrected assisted case |
| R01-024 | PASS | read-only Status and Preview |
| R01-025 | PASS | state/result binding and diagnostics |
| R01-026 | PARTIAL | 119 C-E static-only nodes remain |
| R01-027 | FAILED | incomplete matrix and mixed 5000 failure |
| R01-028 | PASS | Taskfile lanes executed and read back |
| R01-029 | PARTIAL | canonical Q report published; external publication identity read back separately |
| R01-030 | PARTIAL | exact-source evidence/rollback retained; closure failed |

## Findings and census continuity

F001 passed in the executed bounded ownership/identity cases; F002 is partial
because exact local profiles passed but live producer routes were not run; F003
is partial because the mixed scale-5000 reducer remained incomplete; F004 is
partial because only local trust was authorized; F005 passed within the
synthetic fixture boundary.

CENSUS-001 through CENSUS-005 were preserved. Their historical source
associations were not rewritten into runtime claims. Current source drift was
reconciled in Package F and the final Q report binds current results to the
exact tested source.

## Q-G01 through Q-G30 closure gates

| Gate | Disposition | Evidence/limitation |
|---|---|---|
| Q-G01 | PASS | exact repository, source SHA and tree |
| Q-G02 | PASS | native ext4 isolated worktree |
| Q-G03 | PASS | dependencies, limits and boundaries established |
| Q-G04 | PASS | current A census |
| Q-G05 | PASS | current B authority matrix |
| Q-G06 | PASS | pure A/B regression |
| Q-G07 | PARTIAL | 119 static-only C-E nodes |
| Q-G08 | PARTIAL | fixture routes passed; live producers not authorized |
| Q-G09 | PASS | bounded coordinator/admission/reservation fixtures |
| Q-G10 | PARTIAL | negative manifest not fully runtime parameterized |
| Q-G11 | PASS | synthetic isolation/F005 |
| Q-G12 | PASS | exact profiles and unsupported matrix rule |
| Q-G13 | PARTIAL | local current-proof only |
| Q-G14 | PARTIAL | local review identity; Syft unavailable |
| Q-G15 | PASS | read-only migration/repair fences in local fixtures |
| Q-G16 | PASS | bounded references, consumers and holds |
| Q-G17 | PASS | protected originals preserved in executed fixtures |
| Q-G18 | PASS | native identity/containment selected cases |
| Q-G19 | PASS | logical versus allocated oracle |
| Q-G20 | PARTIAL | hardlink/overlap selected; full E matrix incomplete |
| Q-G21 | PARTIAL | pressure behavior measured; high-scale mixed incomplete |
| Q-G22 | PASS | bounded continuation selected cases |
| Q-G23 | PARTIAL | nonempty convergence fails at mixed 5000 |
| Q-G24 | PASS | SQLite durability/interruption/recovery |
| Q-G25 | PASS | applicable cumulative P2/P3/P4/P5 lanes |
| Q-G26 | FAILED | R01-027 failure and escalation stop |
| Q-G27 | PASS | corrections requalified at exact source |
| Q-G28 | PARTIAL | requirements/findings reconciled but open items remain |
| Q-G29 | PARTIAL | evidence retained; no trusted archive destination used |
| Q-G30 | PARTIAL | final evidence publication identity is read back externally |

A mandatory failed or partial gate prevents complete Package Q closure.

## Storage and evidence disposition

Q0 measured approximately 853G available, 65,497,068 free inodes, 1.1G Git
storage, 99M tracked audit evidence and approximately 11G of pre-existing
repository-local temporary state. Before publication, the session root was
576M, its detached worktree 508M, raw evidence 14M and session scratch 55M;
the filesystem still measured approximately 853G available and 65,478,329
free inodes.

| Measurement | Initial | Peak where measured | Final |
|---|---:|---:|---:|
| WSL guest used capacity | 104G | 104G | 104G |
| Available capacity | 853G | 853G | 853G |
| Available inodes | 65,497,068 | 65,478,329 | 65,485,274 |
| Git storage | 1.1G | 1.1G | 1.1G |
| Tracked audit evidence | 99M | 99M | 99M |
| Repository-local temporary usage | approximately 11G | approximately 11G | approximately 11G |
| Qualification workspace | 526M | 576M | 68M |
| Qualification evidence | not separately split | 14M | 14M |

The detached qualification worktree was removed after publication and final
readback. The 68M retained session root consists of raw evidence and bounded
session state; no active fixture process remained.

No pre-existing temporary collection was deleted. No broad cleanup, Git
pruning, NAS configuration change, archive copy, secret archival or physical
disk-reclamation claim was made. Ephemeral trust private keys were not
committed. Raw success/failure evidence remains in the session-owned evidence
root, with compact sanitized records committed under
contracts/dev-storage/audit/r01-001-q/.

## Commit inventory

| Commit | Message | Scope | Requalification |
|---|---|---|---|
| 0fceb1d423976f33fab5c78dc98482f823692c45 | fix(storage): correct bounded review scheduling and qualification fixtures | product authority/scheduling correction plus C/D/E/P4 fixture corrections | C/D/E/P4 and cumulative lanes rerun |
| 947374a8ce55f3f1373408b4543fcd841c9667a9 | audit(storage): reconcile current R01 source associations | F current source blob/SHA-256 reconciliation | F source and tests rerun |
| ee6f6f67b325c484c8acfad46fe387fa7ed569d6 | fix(storage): scale bounded R01 benchmark reconciliation | benchmark fixture bounded attempt scaling | full final benchmark matrix through stopped scale rerun |
| publication commit | evidence/report only | compact Q records and canonical report | source-equivalence readback required |

## Remaining risks and final recommendation

Remaining mandatory work is concrete:

- diagnose and correct or explicitly re-contract the mixed scale-5000
  convergence/resource failure without weakening the acceptance criteria;
- rerun the remaining 8192/8193 performance matrix and Taskfile stress target
  under the existing limits;
- complete the missing behavioral C/D/E cases rather than relying on static
  source assertions;
- qualify live external producer/trust boundaries only under separate
  authorization;
- supply Syft for the package review case.

**Final recommendation: qualification failed; corrective work and exact-source
requalification are required. Do not merge or mark PR #668 ready.**

The compact machine-readable records are:

- contracts/dev-storage/audit/r01-001-q/qualification-summary.json
- contracts/dev-storage/audit/r01-001-q/qualification-case-results.json
- contracts/dev-storage/audit/r01-001-q/behavioral-coverage.json
- contracts/dev-storage/audit/r01-001-q/requirement-qualification.json
- contracts/dev-storage/audit/r01-001-q/finding-qualification.json
- contracts/dev-storage/audit/r01-001-q/resource-observations.json
- contracts/dev-storage/audit/r01-001-q/evidence-manifest.json

## Safe synchronization after publication

Use only fast-forward synchronization after reviewing the final remote state:

~~~
cd ~/pocket-lab-lite
git status --short --branch
git fetch origin --prune
git switch feat/dev-storage-p5-automated-maintenance
git merge --ff-only origin/feat/dev-storage-p5-automated-maintenance
git status --short --branch
git rev-parse HEAD
git rev-parse 'HEAD^{tree}'
~~~

The tested source expected before the evidence-only publication is
ee6f6f67b325c484c8acfad46fe387fa7ed569d6 /
c8b14da813cae7a7f86aafd69efaeda90c5d0e37. The evidence-only publication
must be read back separately and must not be described as directly benchmarked
unless its qualification-relevant source equivalence is verified.
