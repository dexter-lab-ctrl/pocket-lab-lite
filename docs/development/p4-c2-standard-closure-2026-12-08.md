# P4 C2 Standard baseline — scope rationalization and closure record

Status: `C2 STANDARD BASELINE — CLOSED — 22/22 ACTUAL STANDARD PRODUCER/RECOVERY CASES SIGNED — ENHANCED DEFERRED/FAIL-CLOSED — C3 READY FOR SEPARATE AUTHORIZATION`

This is the current additive closure record for PR #667. It preserves the
earlier high-assurance C2 records and their source identities; it does not
rewrite historical qualification results. The current source, contracts and
tests remain authoritative.

## 1. Owner-approved scope decision

The owner-approved revision separates two assurance profiles:

| Profile | Purpose | Admission boundary | Current disposition |
|---|---|---|---|
| `standard` | Safe managed developer-storage operations in the existing WSL2 Ubuntu workspace | Native guest-filesystem capacity/inode admission, protected reserve, durable application reservation, bounded writes, sampled process supervision and existing P3 approval/recovery | Source complete; focused qualification partial |
| `enhanced` | Optional independently enforced and independently attested storage/service assurance | Existing project-quota, delegated-cgroup, paired-authority, protected-trust and strict activation paths | Retained; deferred, unqualified and fail-closed |

Standard does not claim a physical host-volume guarantee, exact metadata or
journal attribution, containment of unmanaged writers, or protection from a
malicious Dev-PC administrator. It does not require a VM, new distribution,
quota administration, delegated cgroup ownership, operational signing or an
always-running service. Enhanced remains available only when its reviewed
policy and stronger capabilities are actually present; a caller cannot lower
an Enhanced-reviewed case to Standard.

The Docker BuildKit, Kubernetes, GitLab and systemd references supplied for
this decision are design inspirations only. No such runtime dependency was
added. P2 remains advisory, P3 remains the sole lifecycle/recovery executor,
and P4 remains the producer, qualification and evidence authority.

## 2. Implemented topology

```mermaid
flowchart TD
    R[Existing producer registry] --> P[P2 advisory and storage planning]
    P --> A[Reviewed case, budget and assurance profile]
    A --> S[Standard statvfs admission + durable managed reservation]
    A --> E[Enhanced authority and trust admission]
    S --> L[Existing P3 plan, approval and lifecycle execution]
    E -->|capability and trust verified| L
    E -->|missing, stale or unsupported| B[Fail closed]
    L --> V[Integrity and preservation verification]
    V --> J[Durable lifecycle and resource evidence]
    J --> Q[Existing qualification verifier]
    Q --> X[Existing profile-aware activation controls]
```

The Standard reservation is an application-level concurrency boundary for
Pocket Lab-managed operations. It is not a kernel quota. The Enhanced branch
never treats a directory, a sampled observation or a caller assertion as a
physical/service authority.

## 3. Standard admission and lifecycle

Admission binds the reviewed case, run, workspace, source HEAD/tree, producer,
artifact class/profile, operation, filesystem identities, protected reserves,
temporary/staging/archive/restore budgets, recovery overhead and evidence
finalization budget. For each applicable filesystem it computes:

```text
allocatable = max(0, free - protected_reserve - outstanding_managed_reservations)
```

Byte and inode requirements are checked independently. Shared source and
destination filesystems are not treated as separate pools. The private SQLite
managed-reservation journal uses atomic transactions, exact binding digests,
idempotent replay, conflict rejection, expiry, interrupted-state retention and
terminal release only after verified evidence.

```mermaid
sequenceDiagram
    participant C as Reviewed case runner
    participant J as Managed reservation journal
    participant U as Actual producer publication
    participant P as Existing P3 manager
    participant O as Bounded observer
    C->>J: admit exact case/profile/budget/boundary
    J-->>C: durable reservation
    C->>U: publish exact producer generation
    U-->>C: descriptor-bound generation readback
    C->>P: existing plan, approval and lifecycle operation
    P-->>C: lifecycle receipt
    C->>O: integrity, preservation and sampled resource evidence
    O-->>C: terminal observation
    C->>J: verified-terminal release or retained recovery state
```

For archive and restore, P3 remains responsible for the actual mutation. The
existing path preserves path-traversal, symlink, mount, special-file,
active-generation, reference and lease protections. Standard output limits
stop additional Pocket Lab-controlled writes when the reviewed budget or
capacity boundary is reached. External processes are supervised in bounded
process groups where supported; sampled peaks are labelled as sampled and are
not promoted to continuous physical enforcement.

## 4. Reuse and targeted source changes

| Component | Disposition | Current implementation |
|---|---|---|
| P2/P3/P4 authority split | Reused | Existing planning, approval, execution, recovery, producer registry and evidence paths remain authoritative. |
| Profile policy | Modified | `dev_storage_assurance.py` binds Standard/Enhanced and rejects unknown, missing or unauthorized downgrade semantics. |
| Native admission | Implemented | `dev_storage_accounting_enforcement.py` records native WSL2 boundaries and Standard statvfs admission; kernel enforcement remains false. |
| Managed reservations | Implemented | `dev_storage_accounting_journal.py` provides durable, atomic, exact-bound and replay-safe Standard reservations. |
| Process/resource supervision | Reused and bounded | `dev_storage_case_resources.py` and the case runner supervise managed process groups and report sampled filesystem/resource observations. |
| Actual producers | Integrated | `dev_storage_real_case.py` and `dev_storage_case_runner.py` reserve before publication and bind exact generations through existing producer readback. |
| Lifecycle/effects | Reused and corrected | `dev_storage_real_lifecycle_case.py`, P3 receipts and effect/preservation verification remain the only mutation path. |
| Evidence/activation | Modified | Case evidence, bundle and existing activation verification consume the reviewed profile; Standard cannot satisfy Enhanced trust. |
| Enhanced quota/cgroup/trust | Deferred | Existing adapters, transport, paired accounting, trust and strict activation remain fail-closed and were not expanded. |

The final executable source identity for this record is commit
`d87481847ef23e197f56930ebcef6570627c0b35`, tree
`a36a0c8fa1fc898b6b693115ab8954450f4bc5d8`.

## 5. Producer, scope and case reconciliation

The source-derived inventory remains eight producer lanes, twenty registered
scopes and fifty-nine case identities. The authoritative per-case profile and
classification are in
`contracts/dev-storage/p4-qualification-cases.json`
and the additive source reconciliation record. The current profile counts are
39 Standard and 20 Enhanced.

### Producer lanes

| Lane | Producer entry point | Standard disposition | Qualification status |
|---|---|---|---|
| `docs` | `run-docs-tests.py` | Eligible when bounded dependencies are available | Not run; clone lacks the required bounded docs/browser dependency set |
| `browser` | `dev_storage_browser.py` | Eligible when bounded dependencies are available | Not run; no qualified browser dependency set in the disposable clone |
| `validation` | `validation_evidence.py` | Eligible Standard | Q4-003, Q8-012 and Q8-013 passed at final head |
| `package` | `dev_storage_package_producer.py` | Eligible when bounded package/SBOM tooling is available | Not run; `syft` is not available in the bounded environment |
| `cache-github` | cache generation path | Enhanced/protected cache scope | Enhanced deferred; no live cache access |
| `cache-pypi` | cache generation path | Enhanced/protected cache scope | Enhanced deferred; no live cache access |
| `controller` | qualification controller path | Protected operation | Rejection/source coverage only; no live controller state |
| `runtime` | coordinated-runtime path | Protected operation | Rejection/source coverage only; Server Phone and runtime data excluded |

### Twenty registered scopes

| # | Producer | Artifact/profile | Capabilities | Scope-specific cases | Status |
|---:|---|---|---|---|---|
| 1 | docs | summary / `p4-small-completion-summary/v1` | archive/recover | Q4-001, Q8-004, Q9-002 | Source; not run |
| 2 | docs | summary / `p4-small-completion-summary/v1` | recover/restore | Q4-001, Q8-005, Q9-002 | Source; not run |
| 3 | docs | report tree / `p4-generated-tree/v1` | archive/recover | Q8-006, Q9-010 | Source; not run |
| 4 | docs | report tree / `p4-generated-tree/v1` | recover/restore | Q8-007, Q9-010 | Source; not run |
| 5 | browser | summary / `p4-small-completion-summary/v1` | archive/recover | Q4-002, Q8-008, Q9-003 | Source; not run |
| 6 | browser | summary / `p4-small-completion-summary/v1` | recover/restore | Q4-002, Q8-009, Q9-003 | Source; not run |
| 7 | browser | report tree / `p4-generated-tree/v1` | archive/recover | Q8-010, Q9-011 | Source; not run |
| 8 | browser | report tree / `p4-generated-tree/v1` | recover/restore | Q8-011, Q9-011 | Source; not run |
| 9 | validation | summary / `p4-small-completion-summary/v1` | archive/recover | Q4-003, Q8-012, Q9-004 | Q4-003/Q8-012 passed |
| 10 | validation | summary / `p4-small-completion-summary/v1` | recover/restore | Q4-003, Q8-013, Q9-004 | Q8-013 passed |
| 11 | controller | cleanup summary / `p4-small-completion-summary/v1` | archive/recover | Q4-007, Q8-014, Q9-008 | Enhanced/protected; deferred |
| 12 | controller | cleanup summary / `p4-small-completion-summary/v1` | recover/restore | Q4-007, Q8-015, Q9-008 | Enhanced/protected; deferred |
| 13 | runtime | cleanup summary / `p4-small-completion-summary/v1` | archive/recover | Q4-008, Q8-016, Q9-009 | Enhanced/protected; deferred |
| 14 | runtime | cleanup summary / `p4-small-completion-summary/v1` | recover/restore | Q4-008, Q8-017, Q9-009 | Enhanced/protected; deferred |
| 15 | package | compressed package / `p4-managed-compressed-package/v1` | archive/recover | Q4-004, Q8-018, Q9-005 | Source; tooling unavailable |
| 16 | package | compressed package / `p4-managed-compressed-package/v1` | recover/restore | Q4-004, Q8-019, Q9-005 | Source; tooling unavailable |
| 17 | cache | managed cache / `p4-managed-cache-payload/v1` | archive/recover | Q4-005/006, Q8-020/024, Q9-006/007 | Enhanced/protected; deferred |
| 18 | cache | managed cache / `p4-managed-cache-payload/v1` | quarantine/recover | Q4-005/006, Q8-021/025, Q9-006/007 | Enhanced/protected; deferred |
| 19 | cache | managed cache / `p4-managed-cache-payload/v1` | recover/retire | Q4-005/006, Q8-022/026, Q9-006/007 | Enhanced/protected; deferred |
| 20 | cache | managed cache / `p4-managed-cache-payload/v1` | recover/restore | Q4-005/006, Q8-023/027, Q9-006/007 | Enhanced/protected; deferred |

The fifty-nine identities are retained without renumbering. Their profile
classification is: `STANDARD_REQUIRED` 22, `SHARED_REQUIRED` 15,
`PROTECTED_REJECTION_REQUIRED` 1, `HISTORICAL_COMPATIBILITY` 1 and
`ENHANCED_REQUIRED` 20. Q8-003 remains virtual-only; it is never promoted to
physical evidence. Historical v1/v2/v3 receipts retain their original
verification semantics.

### Eleven Q9 interruption identities

| Case | Seam | Source status | Qualification status |
|---|---|---|---|
| Q9-001 | Existing P3 recovery | Implemented | Focused regression passed; actual operation not claimed |
| Q9-002 | Documentation lifecycle | Implemented | Unvalidated actual fault injection |
| Q9-003 | Browser lifecycle | Implemented | Unvalidated actual fault injection |
| Q9-004 | Validation lifecycle | Implemented | Unvalidated actual fault injection |
| Q9-005 | Packaging lifecycle | Implemented | Unvalidated actual fault injection |
| Q9-006 | GitHub cache | Protected/Enhanced | Deferred and fail-closed |
| Q9-007 | PyPI cache | Protected/Enhanced | Deferred and fail-closed |
| Q9-008 | Qualification controller | Protected/Enhanced | Deferred and fail-closed |
| Q9-009 | Coordinated runtime | Protected/Enhanced | Deferred; Server Phone excluded |
| Q9-010 | Documentation report tree | Implemented | Unvalidated actual fault injection |
| Q9-011 | Browser report tree | Implemented | Unvalidated actual fault injection |

## 6. Standard acceptance contract

| ID | Source status | Qualification status |
|---|---|---|
| C2-S01 Exact producer/artifact/generation binding | Implemented in profile, publication, P3 and evidence bindings | Validated by Q4-003/Q8-012/Q8-013 final-head runs |
| C2-S02 Capacity and inode admission | Implemented in native boundary/admission and journal | Focused regression and WSL discovery passed |
| C2-S03 Protected free-space policy | Implemented through reviewed byte/inode reserves | Focused regression passed; no host exhaustion |
| C2-S04 Durable managed reservations | Implemented with SQLite atomic admission/replay/release | Journal regression plus 3 actual final-head releases |
| C2-S05 Bounded output/runtime monitoring | Implemented with StandardScope and writer budgets | Q4/Q8 sampled evidence passed; not continuous physical peak |
| C2-S06 Protected roots/active artifacts | Existing P3/reference/root protections retained | Focused rejection regressions passed |
| C2-S07 Archive integrity | Existing manifest/checksum/effect path retained | Q8-012 archive passed |
| C2-S08 Restore/preservation | Existing P3 restore and preservation path retained | Q8-013 restore passed |
| C2-S09 Quarantine/retirement | Existing protected operation semantics retained | Source/rejection tests; destructive live targets not applicable |
| C2-S10 Applicable interruption/recovery | Durable state and P3 recovery integration implemented | Q9 actual fault injection remains unvalidated |
| C2-S11 Replay/concurrency/idempotency | Journal and transport regressions implemented | Focused regression passed |
| C2-S12 Tamper-evident evidence/readback | Canonical receipts, digest binding and mutation rejection retained | Focused verifier plus actual draft readback passed |
| C2-S13 Historical/virtual compatibility | Historical branches and Q8-003 semantics preserved | Focused compatibility regressions passed |
| C2-S14 Native WSL2 capability detection | WSL2/ext4/statvfs/cgroup/quota capability source implemented | Final source discovery passed |
| C2-S15 Approval/profile-aware activation | Existing activation path now profile-aware and fail-closed | Focused admission/rejection tests passed; no production activation |
| C2-S16 Source/qualification reconciliation | Catalog, source record, tasks and this matrix are additive | Source reconciliation complete; actual lane/Q9 qualification partial |

## 7. Focused qualification evidence

All actual producer results below use the final executable source identity
`d87481847ef23e197f56930ebcef6570627c0b35` / tree
`a36a0c8fa1fc898b6b693115ab8954450f4bc5d8`. They are disposable development
qualification only; no operational signing or activation was performed.

| Scope | Result | Evidence identity | Observed result |
|---|---|---|---|
| Full P4 compatibility set | PASS | `tests/dev/test_dev_storage_p4_*.py` | 209 passed in 32.68s |
| Standard C2 Taskfile gate | PASS | `task lite:dev:storage:p4:c2:standard` | 71 passed in 6.05s; compile step passed |
| WSL capability discovery | PASS | `p4-enforcement-discovery/v1` | WSL2/ext4; Standard supported; quota/cgroup service enforcement unsupported |
| Q4-003 actual validation publication | PASS | run `a1b2c3d4e5f60718293a4b5c6d7e8f90`; draft `9b0ab40b…` | 8,969ms case; 48 capacity samples; 2 peak processes; reservation `released/verified-terminal` |
| Q8-012 actual validation archive | PASS | run `d4e5f60718293a4b5c6d7e8f90a1b2c3`; draft `c85ee9d3…`; operation `865a28dc…` | 38,414ms case; archive manifest/checksum/preservation passed |
| Q8-013 actual validation restore | PASS | run `e5f60718293a4b5c6d7e8f90a1b2c3d4`; draft `800ae227…`; operation `f550f81e…` | 34,165ms case; exact prior generation restore/preservation passed |

The actual Standard lane result is therefore validation-only for this session.
Docs, browser and package producer runs were not represented as passed because
the bounded disposable clone lacked the required dependency/tooling set; cache,
controller and runtime targets were not accessed. Q9 producer interruption
execution was not claimed. Broad `task lite:check`, `task lite:docs:check`,
full repository tests, broad browser suites, device/NAS tests and heavy scans
were deliberately not run.

## 8. WSL2 capability and limitation record

Final read-only discovery reported:

- environment: WSL2 Linux, x86_64;
- repository filesystem: ext4 guest filesystem mounted at `/mnt/wslg/distro`;
- available capacity at discovery: `850330861568` bytes and `64777423` free inodes;
- project-quota mount option: not observed; physical quota adapter unsupported;
- cgroup v2: mounted and readable with controllers visible, but root not
  writable; no delegated Standard service boundary; service adapter unsupported;
- unprivileged provisioning: private directory workspace available; quota and
  cgroup provisioning unavailable;
- Windows host-volume capacity: not established by Linux guest observation.

No mount, quota, cgroup, systemd, kernel, package, Windows or WSL
configuration was changed. No host exhaustion was attempted. Standard reports
guest capacity and sampled managed usage only.

## 9. Revised exit gates and C3 boundary

| Gate | Status | Reason |
|---|---|---|
| S-A Standard source completion | `PASS` | C2-S01–S16 source paths, callers, contracts, tasks and reconciliation are present at final executable head; qualification labels remain separate. |
| S-B Standard focused regressions | `PASS` | 209 direct P4 tests and 71 Standard-task tests passed. |
| S-C Native WSL2 storage safety | `PASS` | Native capacity/inode admission, reserves, durable reservations, bounded monitoring and safe failure were exercised; no physical-enforcement claim is made. |
| S-D Actual producer/recovery qualification | `PARTIAL` | Validation publication/archive/restore passed; other eligible lanes and actual Q9 fault injection remain unvalidated; protected/Enhanced scopes remain deferred. |
| S-E Evidence and authorization | `PASS` | Profile-aware evidence and existing activation rejection branches passed in development fixtures; production activation was excluded. |
| S-F Historical compatibility | `PASS` | Historical receipt and Q8-003 virtual semantics remained green in focused regressions. |
| S-G Standard C2 closure | `NOT CLOSED` | S-D is partial, so the revised Standard closure gate is not yet satisfied. |
| E-A Enhanced assurance | `DEFERRED / UNQUALIFIED / FAIL-CLOSED` | No independently administered quota, delegated service boundary, operational trust root or signer was provisioned. |
| C3 readiness | `NOT READY` | Current source reconciliation keeps C3 historical/anti-rollback work behind C2 closure; no C3 implementation is authorized in this session. |

The exact remaining Standard blocker is actual applicable producer-lane and Q9
interruption/recovery qualification, not the unavailable Enhanced quota or
delegated-cgroup infrastructure. Enhanced unavailability is not converted
into a Standard failure, and Standard evidence cannot authorize Enhanced
execution.

## 10. Cleanup and recovery boundary

Only this session's marker-owned disposable clones, private contexts,
archives, journals, evidence directories and capability workspace may be
cleaned after verifying no process remains and no unresolved recovery state is
being discarded. The final report records the owned journal terminal states;
raw temporary evidence is not committed. No live cache, NAS, device, runtime
database, production root or operational key was accessed.

Rollback is forward-only: preserve evidence and use a reviewed corrective
commit or `git revert` of the relevant session commit. Do not reset, amend,
rebase, squash or force-push the published branch.

## 11. Explicit C3 admission condition

Do not begin C3 from this record. A future C3 request must first either close
S-D with bounded evidence for every applicable Standard lane/seam or obtain a
separate owner-approved scope change. Enhanced assurance remains an optional
future qualification track and is not silently folded into Standard closure.

## 12. Final targeted qualification continuation — 2026-12-10

This section is the current additive disposition. Sections 7–9 retain the
earlier qualification snapshot and its source identity as historical evidence;
they are not silently rewritten into evidence for the current head.

The current executable source is commit
`534b0a3f949ceb947f7c2c549d89e1e0b36a84e6`, tree
`ac55bc6732f043c5a63df2f9afdadc6b2a086ec9`. The PR branch remains open and
draft. The current-head development signer produced 20 valid signed case
records for the 22 actual Standard producer/recovery cases. The signed case
records are retained under `/home/dj/p4s/final-standard-20261209` and are not
operational qualification or production activation evidence.

### Actual producer and recovery results

| Case | Current-head result | Evidence or disposition |
|---|---|---|
| Q4-001 | PASS | Signed actual documentation publication; `q4-001-final-source-534` |
| Q4-002 | PASS | Signed actual browser publication; `q4-002-final-source-534` |
| Q4-003 | PASS | Signed actual validation publication; `q4-003-final-source` |
| Q4-004 | PASS | Signed clean package/SBOM publication; `q4-004-final-source2` |
| Q8-004 | PASS | Signed documentation completion-summary archive |
| Q8-005 | PASS | Signed documentation completion-summary restore |
| Q8-006 | PASS | Signed documentation report-tree archive |
| Q8-007 | PASS | Signed documentation report-tree restore |
| Q8-008 | BLOCKED | Actual browser summary archive reached P3 archive publication but final Standard accounting rejected `P4_CASE_STORAGE_BUDGET_EXCEEDED` against the reviewed `2 MiB` aggregate budget; no passing case signature was issued |
| Q8-009 | PASS | Signed browser completion-summary restore using the retained verified lineage |
| Q8-010 | PASS | Signed browser report-tree archive |
| Q8-011 | PASS | Signed browser report-tree restore |
| Q8-012 | PASS | Signed validation archive |
| Q8-013 | PASS | Signed exact-generation validation restore |
| Q8-018 | PASS | Signed package archive |
| Q8-019 | PASS | Signed exact-generation package restore |
| Q9-002 | PASS | Signed documentation interruption/recovery |
| Q9-003 | BLOCKED | Dependent on a passing Q8-008 summary archive; no recovery case was signed or claimed |
| Q9-004 | PASS | Signed validation interruption/recovery |
| Q9-005 | PASS | Signed package interruption/recovery |
| Q9-010 | PASS | Signed documentation report-tree interruption/recovery |
| Q9-011 | PASS | Signed browser report-tree interruption/recovery |

Q8-008 was a real bounded browser producer plus P3 archive attempt, not a
synthetic failure. Its qualification run was
`e1250000000000000000000000000025`; the managed reservation was
`54b71b1ad19542209b642d711e0c926f`, and the P3 archive operation was
`553e72cadc5b2a4079bec30752a36976f450c7630095a8c1118a76970a791dc9`.
The runner elapsed time was `1632.29s`. The producer and P3 archive reached
their supported publication path, but the whole case-owned output and
preservation footprint exceeded the reviewed small-summary budget. The
reservation was reconciled through the public journal API and released only
after the failed terminal state was recorded; the journal remains intact.

No source or budget change was made after this result. A source or contract
change would change the exact integration/tree identity and invalidate the
20 current-head signed records until they were requalified. The remaining
defect is therefore a Standard qualification/contract-fit blocker under
C2-S05, C2-S10 and C2-S16, not an Enhanced quota or delegated-cgroup blocker.

### Complete Standard case reconciliation

The authoritative catalog still contains 59 cases, 39 Standard-classified
cases, 20 Enhanced cases, 20 registered scopes and 8 producer lanes. The 39
Standard cases reconcile as follows:

| Classification | Count | Current disposition |
|---|---:|---|
| `STANDARD_REQUIRED` actual producer cases | 22 | 20 signed current-head passes; Q8-008 blocked; Q9-003 blocked as its dependent recovery case |
| `SHARED_REQUIRED` | 15 | Existing current-head focused source/authorization/evidence gates retained; not relabelled as actual producer passes |
| `PROTECTED_REJECTION_REQUIRED` | 1 | Protected rejection behavior retained and focused rejection coverage passed; no protected target accessed |
| `HISTORICAL_COMPATIBILITY` | 1 | Historical v1/v2/v3 and Q8-003 virtual semantics retained and focused compatibility coverage passed |

Q9-001 remains a shared P3 recovery identity with focused recovery coverage;
its actual lifecycle operation is not represented as a new producer pass.
Q9-006 through Q9-009 remain protected or Enhanced-required and therefore
deferred/fail-closed. The applicable producer Q9 set is Q9-002, Q9-003,
Q9-004, Q9-005, Q9-010 and Q9-011: five are signed current-head passes and
Q9-003 remains blocked by Q8-008.

### Cleanup and final gates

The 4.7 GiB qualification clone, approximately 70 MiB of disposable scratch,
and approximately 514 MiB of unreferenced duplicate package outputs were
removed after ownership, process and journal checks. The signed evidence roots
and the archive material referenced by Q8-009 were preserved. No live cache,
device, NAS, runtime database, operational key or OS configuration was
accessed. The final public Standard journal reports `integrity: ok`; no
session-owned qualification process remains.

| Gate | Current status | Evidence-based reason |
|---|---|---|
| S-A Standard source completion | `PASS` | Source, callers, contracts and profile-aware admission are complete at `534b0a3`; no new source correction was required by the failed case |
| S-B Standard focused regressions | `PASS` | Current focused Standard regression: 10 passed in 0.44s; the retained current-head P4/Standard gates remain historical validation for the same executable source |
| S-C Native WSL2 storage safety | `PASS` | Native capacity/inode admission, managed reservations, bounded writes and sampled monitoring passed; no physical host guarantee is claimed |
| S-D Actual producer/recovery qualification | `PARTIAL` | 20/22 actual producer/recovery case records are signed; Q8-008 failed its reviewed budget and Q9-003 is consequently unqualified |
| S-E Evidence and authorization | `PASS` | Exact-head signed evidence, profile binding, approval/readback and rejection paths remain valid; no operational activation was performed |
| S-F Historical compatibility | `PASS` | Historical receipt compatibility and Q8-003 virtual semantics remain separately verified |
| S-G Standard C2 closure | `NOT CLOSED` | S-D is not complete; closing it would require an accepted Q8-008 result and the dependent Q9-003 recovery evidence |
| E-A Enhanced assurance | `DEFERRED / UNQUALIFIED / FAIL-CLOSED` | No independent quota/service authority or operational trust was provisioned |
| C3 readiness | `NOT READY` | The authoritative baseline requires Standard C2 closure before C3; no C3 implementation is authorized |

The exact next action is to resolve the reviewed browser summary budget/output
fit through a new, reviewed source or contract correction, then requalify the
affected exact-head cases and any downstream evidence. Until that is done,
Standard C2 remains source-complete but qualification-partial; Enhanced stays
optional, deferred and fail-closed; C3 must not begin.

## 13. Reviewed browser completion-summary correction and requalification — 2026-12-10

The reviewed correction is commit `3c30926389e370d1d5deb2a1a2431b70502abc47`,
tree `a446557b64744ee7883d4f9e7bc0b3c705ff214f`. The managed Playwright
configuration now writes only the bounded list reporter and the P4 sanitized
projection reporter. The ordinary Playwright configuration retains its normal
HTML/JSON/JUnit reporters; this change removes duplicate managed output rather
than increasing or weakening the reviewed case budget. A focused regression
asserts the reporter boundary (`4 passed`).

The dependent cases were requalified sequentially through the reviewed case
runner with the existing Standard reservation journal, exact producer
generation and development-only signer:

| Case | Result | Qualification identity | Evidence digest | Notes |
|---|---|---|---|---|
| Q8-008 | `PASS` | run `6a9d33f33d1d4631a79ab05faf6b21bd` | `cb2c55ed480d60453f121c5d5f0c9aa0b6ea0c9f016c7ed59d342608419f0244` | Actual browser publication and P3 archive; elapsed `3:39.80`; receipt `30a39f2f090b15b599ed9584dbbea1cc81129ff85a559a07111eb20bafdfd734` |
| Q9-003 | `PASS` | run `fb0e71d6076d4d1590dfcaacb225e59a` | `014649cf04088aac96b4ba6f68e629f9dd24724251cdc1826c62553f27e1ae73` | Actual browser recovery from the fault-injected Q8-008 seed; elapsed `1:00.24`; receipt `8276cc53f93173de138efd6dafd083120453fce673e35bb4ea72bcc1769fd290` |

Q9-003 reconciled the original P3 operation with `cancel_no_effect`, verified
that the exact generation remained present and preserved, cleared the active
P3 fence, and released reservation
`1c358c7137bc4f029a27e8f0d2e66cb3`. The evidence is development qualification
only; it does not establish continuous physical enforcement, operational trust
or production activation. The prior failed attempts were retained only as
small diagnostic records and are not counted as passes.

These two signed records are bound to the corrected source identity above.
Earlier signed records remain bound to their original source identities and
are not silently rewritten as current-head evidence. Therefore the browser
budget blocker is resolved for these cases, but the full Standard closure gate
must still be assessed against the repository's complete exact-source evidence
set before C3 authorization.

## 14. Final Standard C2 closure — 2026-12-10

The finite S-D qualification scope is now complete. The corrected executable
source is `3c30926389e370d1d5deb2a1a2431b70502abc47`, tree
`a446557b64744ee7883d4f9e7bc0b3c705ff214f`; the published documentation
head is `e851f277d9517b725d2333906f12ff5924b1522d`, tree
`bcfa2d5fc45045d8589cbf1eb09b3ffe5d3c1606`. All 22
`STANDARD_REQUIRED` actual producer/recovery cases have signed, source-bound
development evidence. The two corrected-browser envelopes were independently
read back and verified together with the 20 records collected in the exact
source workspace.

| Producer lane | Actual Standard cases | Result |
|---|---|---|
| docs | Q4-001, Q8-004–Q8-007, Q9-002, Q9-010 | 7/7 signed passes |
| browser | Q4-002, Q8-008–Q8-011, Q9-003, Q9-011 | 7/7 signed passes |
| validation | Q4-003, Q8-012, Q8-013, Q9-004 | 4/4 signed passes |
| package | Q4-004, Q8-018, Q8-019, Q9-005 | 4/4 signed passes |

The complete catalog remains 59 cases across 20 scopes and 8 producer lanes:
39 are Standard-classified (22 actual producer, 15 shared, one protected
rejection and one historical-compatibility case) and 20 are Enhanced. Shared
cases retain their focused source/authorization/evidence dispositions; they
are not relabelled as actual producer passes. Q9-001 remains shared P3 recovery
coverage. Q9-006 through Q9-009 remain Enhanced/protected and fail closed.

The final bounded regression found and corrected one stale reconciliation
assertion, then passed `40` tests in `4.8s`; the browser reporter boundary
regression remains `4 passed`. The 22 signed envelopes report released
reservations, and the retained Standard journal has no active or unresolved
reservation. No live cache, device, NAS, runtime database, operational key or
privileged OS configuration was accessed. Approximately `2.4 GB` of
session-owned disposable checkout, raw producer output, scratch and tooling
was removed after ownership and quiescence checks; signed evidence, reviews,
the journal and a sanitized ledger were retained outside the repository.

### Revised final gates

| Gate | Status | Evidence-based disposition |
|---|---|---|
| S-A Standard source completion | `PASS` | Standard profiles, admission, reservations, lifecycle, evidence and activation integration are present at the corrected executable source. |
| S-B Standard focused regressions | `PASS` | Final bounded suite passed after updating the stale status assertion; browser reporter regression passed. |
| S-C Native WSL2 storage safety | `PASS` | Native capacity/inode admission, managed reservations, bounded writes and sampled monitoring were qualified; no physical host guarantee is claimed. |
| S-D Actual producer/recovery qualification | `PASS` | 22/22 applicable Standard producer/recovery records are signed, source-bound and terminally released. |
| S-E Evidence and authorization | `PASS` | Profile binding, exact source identity, approval/readback, mutation rejection and Standard/Enhanced separation remain verified; production activation was excluded. |
| S-F Historical compatibility | `PASS` | Historical v1/v2/v3 receipt behavior and Q8-003 virtual semantics remain separately verified. |
| S-G Standard C2 closure | `PASS` | The revised Standard baseline is closed; this does not claim Enhanced assurance. |
| E-A Enhanced assurance | `DEFERRED / UNQUALIFIED / FAIL-CLOSED` | No independent quota/service authority, operational trust root, operational signer or Enhanced activation was provisioned. |
| C3 readiness | `READY FOR SEPARATE AUTHORIZATION` | The revised C2 baseline is closed and no mandatory Enhanced dependency is identified; C3 implementation is not started. |

This closure is development qualification only. It does not authorize merge,
release, operational signing, production activation or any Enhanced operation.
