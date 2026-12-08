# P4 C2 continuation — paired accounting and bounded qualification

Status: `C2 SOURCE CONTINUATION PARTIAL — FOCUSED DEVELOPMENT REGRESSION VALIDATED — ENFORCED ISOLATED AND OPERATIONAL QUALIFICATION OUTSTANDING`

This authored record reconciles the continuation from feature-branch HEAD
`9c2e6f5adf3837a800cb009271f2b61e0ef669cc` and tree
`991fe46b585c35201520728db7a0c7e2fad89491`. It does not replace the historical
Sections 1–22 of PR #667, the earlier C2-A/C2-B records, Q8-003 virtual
allocation semantics, or the historical Q8-012/Q8-013 sampled local-filesystem
results. It records source and development-fixture status separately from
independently administered operational qualification.

## 1. Scope and source reconciliation

The current repository catalog is authoritative: eight actual producer lanes,
twenty registered operation scopes, and fifty-nine case identities remain
present. The current lifecycle entries carry
`c2b_accounting: required-separate-evidence`. Current collection and signing
interpret that marker as a mandatory paired physical/service transaction. The
historical verifier explicitly uses predecessor semantics, so a historical
receipt does not acquire a new C2 requirement retroactively.

The previous partial increment correctly supplied signed transaction schemas,
binding checks, replay/conflict verification and an activation refusal. It did
not supply an authority-owned service, authenticated transport, durable journal,
exact generation finalization, paired evidence readback, or a capability-backed
enforcement adapter. This continuation adds those source paths and keeps all
unsupported mechanisms fail closed.

## 2. Authority topology

The case executor does not own accounting keys or journals. Development
fixtures use separate disposable identities, but they are not presented as
independent operational administration.

```mermaid
flowchart LR
    E[Reviewed case executor]
    P[Physical accounting authority\nproject-quota adapter]
    S[Service accounting authority\ncgroup-v2 adapter]
    J1[(Physical SQLite journal)]
    J2[(Service SQLite journal)]
    Q[Qualification authority\ndisposable development signer]
    A[Existing activation authority\nprotected operational store]
    E -->|signed bounded Unix request| P
    E -->|signed bounded Unix request| S
    P --> J1
    S --> J2
    P -->|signed reservation/begin/generation/terminal| E
    S -->|signed reservation/begin/generation/terminal| E
    E --> Q
    Q -->|case/bundle evidence only| A
    A -->|requires protected operational policy| E
```

The transport endpoint is protected by a private parent directory, a
0600 socket, endpoint-owner checks, bounded frames, signed request/response
messages, correlation IDs, nonces, time windows and durable exact-request
replay. Reachability alone never establishes authority trust.

## 3. Transaction and lifecycle integration

The integrated lifecycle is reservation-first. The producer generation remains
unresolved during admission and is finalized exactly after producer publication
readback, before P3 plan/approval execution.

```mermaid
sequenceDiagram
    participant C as Case runner
    participant P as Physical authority
    participant S as Service authority
    participant U as Producer publication
    participant L as Existing P3 manager
    participant V as Independent observer
    C->>P: reserve + begin(exact case/context/boundary/budget)
    C->>S: reserve + begin(exact case/context/boundary/budget)
    P-->>C: signed begin, durable journal state
    S-->>C: signed begin, durable journal state
    C->>U: execute reviewed producer publication
    U-->>C: exact run/generation readback
    C->>P: generation-finalize(exact run/generation/context)
    C->>S: generation-finalize(exact run/generation/context)
    C->>L: existing P3 plan, approval and lifecycle operation
    L-->>C: authoritative receipt
    C->>V: effect and preservation observation
    C->>P: finish-prepare(authority-owned physical measurement)
    C->>S: finish-prepare(authority-owned service counters)
    C->>C: verify pair, terminal/effect/preservation binding
    C->>P: finish-commit
    C->>S: finish-commit
    C->>C: immutable case and bundle readback
```

If either authority is unavailable, unsupported, mismatched, expired or
untrusted, the case fails before producer allocation. A failed or ambiguous
transaction remains unresolved or aborted; it is not converted into a passing
proof by executor cleanup.

## 4. Durable journal and recovery

`dev_storage_accounting_journal.py` owns a private SQLite file for each
authority. `BEGIN IMMEDIATE`, full synchronous mode, a protected parent,
identity metadata, monotonic message sequence, hash-linked messages and
conditional state transitions provide the development journal boundary.

Supported states include requested, reserved, begun, executing, interrupted,
recovering, finalizing, completed, aborted, recovery-required, expired and
revoked. Exact request retries return the persisted response. A conflicting
request ID, nonce or transaction binding is rejected. The executor cannot open
the authority journal through the client path.

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> reserved
    reserved --> begun
    begun --> executing
    executing --> interrupted
    interrupted --> recovering
    recovering --> executing
    executing --> finalizing
    recovering --> finalizing
    finalizing --> completed
    requested --> aborted
    reserved --> aborted
    executing --> recovery_required
    recovery_required --> recovering
    reserved --> expired
    executing --> expired
    finalizing --> expired
    executing --> revoked
    finalizing --> revoked
```

Paired recovery records are retained in the evidence object. The protocol
checks the finalized generation binding for recovery messages, the original
transaction ID, previous digest and sequence, and the same reservation and
limits. Ambiguous destructive outcomes remain fenced by the existing P3
recovery authority.

## 5. Enforcement semantics

| Claim | Implemented source boundary | What it can prove here | Current qualification |
|---|---|---|---|
| Virtual bytes | Existing Q8-003 allocator | Exact virtual fixed-block proof | Historical/synthetic semantics preserved |
| Local filesystem blocks | Existing C2-B observer | Bounded sampled transition high-water | Historical C2-B only; not physical authority |
| Physical allocation | `PhysicalQuotaAdapter` | Only a reviewed, kernel-observed project-quota boundary | `BLOCKED — ENVIRONMENT CAPABILITY` on ordinary ext4 |
| Service memory/process limits | `CgroupV2Adapter` | Authority-owned `memory.max`, `memory.swap.max`, `pids.max`, counters and events in a delegated scope | `BLOCKED — ENVIRONMENT CAPABILITY` without delegated writable scope |
| CPU consumption | cgroup `cpu.stat` counter | Counter delta, not CPU bandwidth quota | Source implemented; not exercised on a dedicated scope |
| Metadata, journal, open-unlinked and shared/COW allocation | No unsupported inference | Explicitly unavailable unless the authority mechanism covers it | Fail closed for mandatory claims |

The physical adapter accepts no ordinary directory as a quota. The service
adapter requires exact configured limit files; an unconfigured `max` value is
not treated as enforcement. `statvfs`, `st_blocks`, ordinary process sampling
and a reachable cgroup root remain observations unless the selected boundary
independently enforces the claim.

## 6. Exact binding and evidence construction

The accounting binding includes case/run/executor/source head/tree/workspace,
producer/class/profile/run/generation, registered scope, operation, contract
digest, resource scope, storage/mount/source/destination identities, authority
identity/type/key, reservation and limits. The generation reservation uses the
pre-publication binding digest; terminal evidence uses a stable non-circular
terminal digest over the P3 receipt, approval, effect and preservation
identities. Resource observation identity is added after accounting finalization
and is itself bound back into the lifecycle observation.

```mermaid
flowchart TD
    B[Begin binding and reservation]
    G[Exact producer generation reservation]
    R[P3 plan + authoritative approval + receipt]
    E[Effect and preservation observation]
    T[Authority-owned terminal measurements]
    M[Immutable case receipt]
    U[Bundle manifest and signer readback]
    B --> G --> R --> E --> T --> M --> U
    U -. protected operational trust required for activation .-> X[Existing activation path]
```

Case and bundle verification rejects missing mandatory pair evidence, wrong
authority type or key, wrong transaction/context/boundary, generation
substitution, changed approval or receipt, altered effect/preservation data,
cross-case evidence, mutated persisted content and incomplete cleanup.

Development signing remains test-only. The operational trust policy schema and
loader support separate physical, service and qualification identities, root
binding, validity, rotation and revocation semantics. No operational policy,
private key, operational signature or activation was created in this session.

## 7. Producer-lane matrix

The lane names below are read directly from `dev_storage_real_case.LANES`.

| Lane | Registered producer | Publication entry point | Lifecycle entry point | Source status | Actual qualification |
|---|---|---|---|---|---|
| `docs` | `pocketlab-lite.docs-playwright` | `dev_storage_real_case.py` | `dev_storage_real_lifecycle_case.py` | `IMPLEMENTED — SOURCE` | `UNVALIDATED` |
| `browser` | `browser-tests` | same | same | `IMPLEMENTED — SOURCE` | `UNVALIDATED` |
| `validation` | `security-assurance` | same | same | `IMPLEMENTED — SOURCE` | `HISTORICAL — PREDECESSOR C2-B ONLY` |
| `package` | `source-packaging` | same | same | `IMPLEMENTED — SOURCE` | `UNVALIDATED` |
| `cache-github` | `developer-tool-cache` | same | same | `IMPLEMENTED — SOURCE` | `UNVALIDATED; PROTECTED CACHE DOMAIN` |
| `cache-pypi` | `developer-tool-cache` | same | same | `IMPLEMENTED — SOURCE` | `UNVALIDATED; PROTECTED CACHE DOMAIN` |
| `controller` | `qualification-controller` | same | same | `IMPLEMENTED — SOURCE` | `UNVALIDATED; PROTECTED OPERATIONS` |
| `runtime` | `coordinated-runtime` | same | same | `IMPLEMENTED — SOURCE` | `UNVALIDATED; SERVER PHONE EXCLUDED` |

No lane is promoted to actual qualification by registration, a unit fixture,
or the generic lifecycle adapter. Each applicable current lifecycle case must
provide the paired authority configuration before producer allocation.

## 8. Registered-scope matrix

The twenty rows below are the exact current catalog scopes. All remain
`source_coverage: partial` and `AUTHORED — NOT EXECUTED` in the catalog.

| # | Producer | Artifact | Profile | Operations | Accounting / qualification status |
|---:|---|---|---|---|---|
| 1 | `pocketlab-lite.docs-playwright` | deterministic-completion-summary | small completion summary | archive/recover | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 2 | `pocketlab-lite.docs-playwright` | deterministic-completion-summary | small completion summary | recover/restore | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 3 | `pocketlab-lite.docs-playwright` | sanitized-test-report-tree | generated tree | archive/recover | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 4 | `pocketlab-lite.docs-playwright` | sanitized-test-report-tree | generated tree | recover/restore | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 5 | `browser-tests` | deterministic-completion-summary | small completion summary | archive/recover | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 6 | `browser-tests` | deterministic-completion-summary | small completion summary | recover/restore | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 7 | `browser-tests` | sanitized-test-report-tree | generated tree | archive/recover | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 8 | `browser-tests` | sanitized-test-report-tree | generated tree | recover/restore | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 9 | `security-assurance` | sanitized-validation-summary | small completion summary | archive/recover | `HISTORICAL — C2-B predecessor; current C2 unvalidated` |
| 10 | `security-assurance` | sanitized-validation-summary | small completion summary | recover/restore | `HISTORICAL — C2-B predecessor; current C2 unvalidated` |
| 11 | `qualification-controller` | controller-cleanup-summary | small completion summary | archive/recover | `PROTECTED — UNVALIDATED` |
| 12 | `qualification-controller` | controller-cleanup-summary | small completion summary | recover/restore | `PROTECTED — UNVALIDATED` |
| 13 | `coordinated-runtime` | runtime-cleanup-summary | small completion summary | archive/recover | `PROTECTED — UNVALIDATED` |
| 14 | `coordinated-runtime` | runtime-cleanup-summary | small completion summary | recover/restore | `PROTECTED — UNVALIDATED` |
| 15 | `source-packaging` | developer-source-package | managed compressed package | archive/recover | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 16 | `source-packaging` | developer-source-package | managed compressed package | recover/restore | `IMPLEMENTED — SOURCE; UNVALIDATED` |
| 17 | `developer-tool-cache` | managed-cache-generation-payload | managed cache payload | archive/recover | `PROTECTED — UNVALIDATED` |
| 18 | `developer-tool-cache` | managed-cache-generation-payload | managed cache payload | quarantine/recover | `PROTECTED — UNVALIDATED` |
| 19 | `developer-tool-cache` | managed-cache-generation-payload | managed cache payload | recover/retire | `PROTECTED — UNVALIDATED` |
| 20 | `developer-tool-cache` | managed-cache-generation-payload | managed cache payload | recover/restore | `PROTECTED — UNVALIDATED` |

## 9. Existing case matrix

The complete fifty-nine identities remain in
[`p4-qualification-cases.json`](../../contracts/dev-storage/p4-qualification-cases.json).
This compact matrix lists every identity and its current assurance category.

| Scenario | Case identities | Current status |
|---|---|---|
| Q0 | `Q0-001` | `AUTHORED — NOT EXECUTED` |
| Q1 | `Q1-001` | `AUTHORED — NOT EXECUTED` |
| Q2 | `Q2-001` | `AUTHORED — NOT EXECUTED` |
| Q3 | `Q3-001`, `Q3-002` | `AUTHORED — NOT EXECUTED` |
| Q4 | `Q4-001`–`Q4-008` | `AUTHORED — NOT EXECUTED` |
| Q5 | `Q5-001` | `AUTHORED — NOT EXECUTED` |
| Q6 | `Q6-001` | `AUTHORED — NOT EXECUTED` |
| Q7 | `Q7-001`, `Q7-002` | `AUTHORED — NOT EXECUTED` |
| Q8 | `Q8-001`–`Q8-027` | Current C2 source requires paired accounting; current execution `UNVALIDATED`; Q8-003 remains virtual-only; prior Q8-012/Q8-013 evidence is historical |
| Q9 | `Q9-001`–`Q9-011` | `IMPLEMENTED — SOURCE; INTERRUPTION EXECUTION UNVALIDATED` |
| Q10 | `Q10-001` | `AUTHORED — NOT EXECUTED; historical compatibility retained` |
| Q11 | `Q11-001`, `Q11-002` | `AUTHORED — NOT EXECUTED` |
| Q12 | `Q12-001` | `AUTHORED — NOT EXECUTED; broad docs/CI gate deferred` |

The ranges in the table are closed ranges; together they enumerate all
fifty-nine catalog IDs without renumbering or removing any predecessor case.

## 10. Interruption and recovery matrix

The repository's eleven interruption/recovery identities are the Q9 cases.
Q9-001 is the existing P3 recovery regression; Q9-002 through Q9-011 are the
ten producer-specific recovery cases. Their source entry points are preserved
and now have paired-accounting recovery support, but no actual fault-injected
producer execution was performed here.

| Case | Seam / producer | Source status | Qualification status |
|---|---|---|---|
| Q9-001 | Existing P3 recovery fixtures | `IMPLEMENTED — SOURCE` | `FOCUSED REGRESSION VALIDATED; not operational` |
| Q9-002 | docs lifecycle recovery | `IMPLEMENTED — SOURCE` | `UNVALIDATED` |
| Q9-003 | browser lifecycle recovery | `IMPLEMENTED — SOURCE` | `UNVALIDATED` |
| Q9-004 | validation lifecycle recovery | `IMPLEMENTED — SOURCE` | `UNVALIDATED; historical predecessor retained` |
| Q9-005 | package lifecycle recovery | `IMPLEMENTED — SOURCE` | `UNVALIDATED` |
| Q9-006 | GitHub cache recovery | `PROTECTED — SOURCE ADAPTER` | `UNVALIDATED` |
| Q9-007 | PyPI cache recovery | `PROTECTED — SOURCE ADAPTER` | `UNVALIDATED` |
| Q9-008 | controller recovery | `PROTECTED — SOURCE ADAPTER` | `UNVALIDATED` |
| Q9-009 | coordinated-runtime recovery | `PROTECTED — SOURCE ADAPTER` | `UNVALIDATED; Server Phone excluded` |
| Q9-010 | docs report-tree recovery | `IMPLEMENTED — SOURCE` | `UNVALIDATED` |
| Q9-011 | browser report-tree recovery | `IMPLEMENTED — SOURCE` | `UNVALIDATED` |

Authority disconnect, publication failure, journal restart, evidence-persistence
failure, proof-finalization interruption, expiry, conflicting retry and partial
authority response are represented by the durable state/transport source and
negative regressions. They are not claimed as actual lifecycle qualification
until a permitted isolated authority boundary executes them.

## 11. Immutable evidence, trust and activation

```mermaid
flowchart LR
    D[Development case evidence]
    H[Exact signed case receipt]
    B[Content-addressed bundle]
    V[Independent verifier readback]
    TP[Protected operational trust policy]
    X[Existing activation admission]
    D --> H --> B --> V
    V -->|development-only: no activation| D
    TP --> X
    V -->|only after protected policy and operational authority| X
```

The existing activation path now conditionally checks operational accounting
metadata, exact bundle/source identity, separate current non-development
authority identities, policy digest/root and qualification identity. Missing
policy, development identities, revoked/expired keys, wrong source/tree,
altered bundle or execution authorization all fail closed. The old blanket
refusal was not replaced by an allow flag; no development fixture can satisfy
the operational branch.

## 12. Dev-PC capability discovery and disposable provisioning

Read-only discovery found a WSL2 Linux environment with the repository on a
private ext4 filesystem. The current process could not observe a cgroup v2
mount or delegated controllers, so no service-enforcement boundary was
available. Project quota tooling/mount options were not available on the
repository filesystem. No mount, quota, kernel, cgroup, systemd, package or
Windows configuration was changed.

The source provides `capability_discovery(path)`, marker-owned
`provision_workspace(parent, run_id)`, non-mutating `provisioning_plan(path)`,
exact-owner `teardown_workspace`, `PhysicalQuotaAdapter` (project-quota-only),
and `CgroupV2Adapter` (pre-delegated-boundary-only). The only permitted
disposable resource is a session-created private workspace. No dedicated
filesystem image, mount, quota, cgroup scope or authority process was
provisioned because the required stronger capabilities were unavailable and no
privileged operation was authorized.

## 13. Focused qualification record

All results below are development/source qualification, bound to the eventual
final branch identity recorded in PR #667. They do not qualify the operational
path.

| Level | Command / scope | Result | Limitation |
|---|---|---|---|
| Q1 | Affected-module `py_compile`; changed JSON schemas through repository loader and Draft 2020-12 checker | `PASS` | Source/contract only |
| Q2 | C2 transport, journal, authority-service and protocol regressions | `PASS` | Disposable development fixture; no operational trust |
| Q3 | Capability discovery and ordinary ext4 physical adapter tests | `PASS` for fail-closed behavior | No project quota; no allocation denial claim |
| Q3 | Delegated cgroup enforcement | `BLOCKED — ENVIRONMENT CAPABILITY` | No writable delegated boundary; no host exhaustion attempted |
| Q4 | Actual producer lanes | `NOT RUN` | Requires exact paired authority config and isolated resource boundary |
| Q5 | Eleven interruption identities | `PARTIAL — SOURCE` | No actual fault-injected producer execution |
| Q6 | Trust rotation/revocation and immutable-readback source tests | `PASS` for development verifier branches | No operational signer or protected policy |
| Q7 | Existing activation verifier | `PASS` for fail-closed missing/invalid operational prerequisites | Operational activation deliberately not performed |

The final serial focused command is the Taskfile C2 source task (or its
reproducible direct command), which passed the compile and bounded regression
steps in `53 passed in 4.77s` on the source commit above. The complete direct
compatibility set passed `81 passed in 9.48s` on the same candidate:

```bash
task lite:dev:storage:p4:c2:source
```

The session deliberately did not run `task lite:check`,
`task lite:docs:check`, full repository tests, broad browser suites, heavy
security scans, live runtime/device tests, NAS tests or continuous GitHub polling.

## 14. Exit gates

| Gate | Status | Evidence-based disposition |
|---|---|---|
| A — repository-owned source completion | `PARTIAL` | Executable conditional integrations are present; actual quota-backed/service boundary source and complete all-lane interruption source/coverage remain outstanding |
| B — focused regression qualification | `PASS` | The bounded C2 and compatibility tests passed against the identified final candidate |
| C — actual isolated enforcement | `BLOCKED` | Project quota and delegated cgroup boundary unavailable; no weaker substitute was promoted |
| D — producer/interruption qualification | `PARTIAL` | Generic source paths and Q9 identities are present; applicable actual lanes and interruption seams were not executed |
| E — independent operational authority | `BLOCKED` | No independently administered operational authorities, trust root or signer were provisioned |
| F — C3 readiness | `NOT READY` | `C2 OPERATIONAL QUALIFICATION PREREQUISITES OUTSTANDING` |

## 15. Recovery, cleanup and next phase boundary

Only marker-owned disposable workspaces created by this session may be
removed, and only after exact ownership and residual-state checks. Journals,
socket endpoints, keys and evidence required for unresolved recovery must be
retained until their owner explicitly closes them. No live storage, cache,
Server Phone, NAS, production database or operational key is in scope.

Rollback is forward-only: use a reviewed `git revert` of the relevant
continuation commit after preserving its evidence, or restore the prior source
through a reviewed corrective commit. Do not reset, amend, squash or force-push
the published branch.

The next action is: **C2 source remains partial; provision the separately
authorized physical/service enforcement boundaries and complete bounded actual
producer/interruption qualification before considering C2 closure. Do not begin
C3.**
