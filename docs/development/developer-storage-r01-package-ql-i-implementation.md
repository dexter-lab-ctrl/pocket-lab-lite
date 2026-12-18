# Package QL-I — source implementation completion report

**PACKAGE QL-I — SOURCE IMPLEMENTATION COMPLETE**  
**QUALIFICATION DEFERRED — UNVALIDATED**

This report records source implementation only. It is not a qualification
result, grant, setup observation, live producer result, runtime promotion,
external-anchor proof or independent signature. The historical checkpoint
sections below are retained as provenance; the final continuation at the end
of this document is the current source disposition.

## Exact starting source and authority reconciliation

The final implementation session started from feature
e8dedfeb62ea8248dddbf43dc9a812070bf92bc4, tree
f74091e9bb78b9e9c653bb2f34719911bf2649f1; main
d6815700eaad9ea829b48c7b60a762659264aabd. Historical Q-R tested
0626dd8647e0ef058ab0022ba57b2ab1310a3873 /
a72768282ae5dcdbfbf1f3b32edffa7d7ce2fa29. Publication identity
must be established by remote readback, not self-embedded in this source.

R01-001 requires exact producer/coordinator, P2/P4/profile and state authority;
R01-016 requires independently reviewed current P4 proof; R01-026 requires
behavioral regression across the applicable real boundaries. The Q-R ledger
explicitly retains Owner-authorized cutover as an open dimension of R01-001,
F002/F003, Q-G08 and QR-G11. F004/Q-G13 require external current-proof
qualification. Q-G28/QR-G17 retain all three partial requirements.
Neither a synthetic machine session nor a local anchor fixture closes these
historical obligations. A reviewed contract evolution must distinguish machine
qualification from the separate human-specific assurance lane; it has not been
approved or implemented here.

## Historical partial source checkpoint retained for provenance

The source inventory, command contract, gate table and handover below describe
the earlier partial checkpoint. The current implementation is recorded in the
final continuation section at the end of this document.

## Actual source changes at the historical checkpoint

- dev_storage_r01_live_status.py: read-only committed identity and historical
  reconciliation, safe blocked status, bounded JSON and terminal rendering.
  Historical evidence is read at its publication revision, never treated as
  current. No host readiness, run state, network or authority is inferred.
- dev_storage_r01_live_scope.py: pure exact producer scope resolver with
  externally supplied SHA-256 pins for both existing contracts, fixed
  Q4-005/Syft and Q4-006/Semgrep routes, pinned versions from tool metadata,
  architecture and declared budget. Both cases are Enhanced-required, not
  Standard. No self-authorization, network, download or effect.
- test_dev_storage_r01_live_source.py: authored behavioral tests of the above
  status and scope helpers; not executed.
- Taskfile: read-only status and deferred focused regression task.

## Source owners and remaining boundaries

The existing harness client signs Ed25519 backend challenges; reuse principal,
session, challenge, profile, expiry and revocation mechanisms rather than
a test-auth bypass. The existing release execution service's claim_cutover
checks persisted human Owner and service claim decisions, including action,
actor, revision and target binding. The coordinated runtime runner currently
reports BLOCKED/human_owner_authorization_required after local preflight.
Do not remove the human check. Machine admission, independent authority,
one-shot grant, cutover and recovery integration are still missing.

Existing real-case collection uses reviewed(), exact catalog scope,
preflight, resource limits, producer observation and separate signing.
dev_storage_real_case.observe uses the fixed Syft/Semgrep lanes and fresh
dev_storage_cache_generation.regenerate; the latter already uses unique
generation IDs, reservation, upstream/offline verification and owner/terminal
records. The new scope helper is not yet wired to an independently controlled
runner or egress enforcement. Do not compute trusted pins from candidate
metadata at execution time or treat a returned scope as authorization.
Live case dispatch, Enhanced resources, independent egress enforcement and
independent signing remain missing. Existing managed HTTP source now has
bounded transient retry for GitHub metadata/assets and PyPI digest metadata;
this is not external policy custody or subprocess-wide egress enforcement.

C3 has cross-UID provisioning, separate service/reviewer identities, protected
copies, socket authentication and custody. Its qualify command invokes WSL
root with a script path from the candidate checkout, and protected_copy copies
candidate source. That is not a safe QL-I independent administrative trust
bootstrap without an independently reviewed protected entry point and exact
source/policy pins. Do not run it as a substitute for QL-I or broaden C3 scope.

## Public command and exit contract

    task lite:dev:storage:p5:r01:live:status
    task lite:dev:storage:p5:r01:live:status -- --json

Status exits 2 (blocked) while mandatory source is absent. Invalid CLI arguments
also exit 2 using argparse. Host readiness and current run identity remain
unknown. The JSON payload has no ANSI sequences, credentials or private paths.
Task may wrap a child exit code; use the Python CLI directly if its exact code
or a clean JSON-only stream is needed. The Taskfile suppresses command echo.

Future focused regression, not executed:

    task lite:dev:storage:p5:r01:live:regression

At that historical checkpoint, the requested qualify, resume, setup, rotate and
revoke commands were **not implemented**. Publishing placeholder effectful
tasks would have misrepresented the security boundary. No new privileged entry
point, scheduler, runtime/UI change, credential material, production grant or
evidence database had been introduced at that time.

## Source acceptance ledger

| Gate | Status | Boundary |
| --- | --- | --- |
| QLI-G01 | PARTIAL_SOURCE | Historical reconciliation and source status; full transitive audit outstanding |
| QLI-G02 | BLOCKED_SOURCE | Machine authority absent |
| QLI-G03 | EXISTING_REUSED | Human check unchanged; new machine coexistence absent |
| QLI-G04 | PARTIAL_SOURCE | Pin comparison only; protected custody absent |
| QLI-G05 | BLOCKED_SOURCE | QL-I isolated execution enforcement absent |
| QLI-G06 | BLOCKED_SOURCE | Ephemeral bootstrap absent |
| QLI-G07 | BLOCKED_SOURCE | One-shot machine claim absent |
| QLI-G08 | BLOCKED_SOURCE | Actual runtime integration absent |
| QLI-G09 | BLOCKED_SOURCE | Recovery integration absent |
| QLI-G10 | PARTIAL_SOURCE | Fixed GitHub planning; live dispatch absent |
| QLI-G11 | PARTIAL_SOURCE | Fixed PyPI planning; live dispatch absent |
| QLI-G12 | PARTIAL_SOURCE | Contract pins and managed HTTP retry/redirect restrictions; independent egress and pip download boundary remain |
| QLI-G13 | PARTIAL_SOURCE | C3 reuse analysis only |
| QLI-G14 | BLOCKED_SOURCE | External anchor integration absent |
| QLI-G15 | BLOCKED_SOURCE | Independent programmable authority absent |
| QLI-G16 | BLOCKED_SOURCE | Host setup absent |
| QLI-G17 | BLOCKED_SOURCE | Rotation/revocation absent |
| QLI-G18 | BLOCKED_SOURCE | Unified qualify absent |
| QLI-G19 | PARTIAL_SOURCE | Read-only source status; live run state absent |
| QLI-G20 | BLOCKED_SOURCE | Resume absent |
| QLI-G21 | PARTIAL_SOURCE | Status renderer only |
| QLI-G22 | PARTIAL_SOURCE | Status JSON/noninteractive and explicit schema only |
| QLI-G23 | PARTIAL_SOURCE | Status/scope regression source only |
| QLI-G24 | BLOCKED_SOURCE | Run resource and cleanup integration absent |
| QLI-G25 | PARTIAL_SOURCE | Historical evidence preserved; live evidence absent |
| QLI-G26 | PARTIAL_SOURCE | This checkpoint documents actual limited implementation |
| QLI-G27 | PARTIAL_SOURCE | Dedicated QL-V handover; full workflow remains blocked on source |
| QLI-G28 | DEFERRED_EXECUTION | External GitHub publication readback required |
| QLI-G29 | SOURCE_IMPLEMENTED | No production path modified or expanded |
| QLI-G30 | SOURCE_IMPLEMENTED_UNVALIDATED | Historical source-only execution boundary is tracked separately from future QL-V qualification |

## Handover and rollback

Complete the missing QL-I source before initiating QL-V. QL-V01 must verify
exact source and independently approved administrator policy, native isolated
environment, Enhanced resource availability and trust custody. QL-V02 must
exercise actual authority/bootstrap and isolation negatives. QL-V03 must use
the real fresh producer paths with current reviewed contracts. QL-V04 must
exercise actual distinct-UID independent external proof and reviewer custody.
QL-V05 must exercise the real coordinated-runtime transition and separately
authorized recovery through existing owners; preserve human assurance.
QL-V06 must reconcile exact-source requirements, regressions, evidence and
cleanup before any merge decision. Do not execute the full workflow from this
partial checkpoint; no qualified live command exists yet.

Rollback via reviewed revert of the additive QL-I checkpoint; preserve all
historical Q/Q-R evidence, reservations and protected state. No cleanup is
required for these read-only source changes. Do not merge, deploy, release,
or mark PR #668 ready.


## Managed HTTP source continuation

The existing documentation_security_tools.request and download_file owners
now accept a managed deadline. Managed GitHub release retrieval shares one
300-second cooperative budget; managed PyPI digest metadata uses its existing
generation deadline. Three attempts, transient 429/502/503/504 and narrowly
classified network failures only, bounded Retry-After (reject if greater
than 30 seconds), no retry on invalid destinations, integrity checks or size
violations. Managed release asset and checksum URLs must match repository,
tag and asset name; redirects are limited to the two recognized GitHub release
CDN hosts, metadata redirects are denied, no proxy or bearer is inherited.
Fresh managed partials are exclusively created and restarted on transport
retry. The asset file is renamed only after exact length; the existing digest
check precedes the verified manifest and generation eligibility. Nonmanaged
installer behavior is unchanged.

The child pip resolver/download still needs an independently enforced egress
boundary; network deadlines are cooperative within the existing case process
budget, not hard real-time guarantees. Release-CDN compatibility, HTTP
classification, partial file behavior, PyPI metadata and existing producer
regressions are unvalidated. The added
test_dev_storage_r01_managed_http.py exercises controlled transport behavior,
not live GitHub/PyPI qualification. No network requests were performed.

## Status contract and handover

The JSON source-status contract is `contracts/dev-storage/r01-ql-i-source-status.schema.json`.
The deferred focused regressions include a schema-based negative test against
false readiness/authority claims. The dedicated [QL-V handover](developer-storage-r01-package-ql-v-qualification-handover.md)
records source blockers and the future QL-V01–QL-V06 execution sequence.


## Historical continuation after c26d2352 — superseded source disposition

The historical ledger above describes an earlier source checkpoint and is not
the current inventory. All historical Q and Q-R dispositions remain unchanged.

| Workstream | New implementation source | Residual source boundary |
| --- | --- | --- |
| QL-I01 | Protected fixed host policy, exact candidate/baseline/artifact/trust pins, native WSL and namespace prerequisites, dedicated runtime-qualifier profile, persisted synthetic OPA grant and existing worker claim | Effective isolation/egress attestation, full negative regression coverage, independently reviewed authority semantics |
| QL-I02 | In-memory bootstrap, candidate API restart through existing controller, real worker handoff, native checkpoint, separately signed native activation, independent recovery key pin | Independently administered automatic promotion/recovery signer and automatic recovery reconciliation; exact runtime/lease behavior unqualified |
| QL-I03 | Real existing Q4-005 and Q4-006 dispatch with Enhanced case resource owner, durable draft, native P4 signed receipt and independent signature import | Separate reviewer live artifact/readback custody and automated signing; effective pip egress enforcement |
| QL-I04 | Fresh current signed anchor read and independently pinned peer UID, public key and checkpoint | C3 service start/reuse, independent transition/rotation matrix and custody automation |
| QL-I05 | Actual qualify/resume and live status, atomic stage records, uncertain-effect stop, read-only setup discovery | Unified end-to-end orchestration, automatic recovery and source-complete readiness |
| QL-I06 | Added policy, driver, machine controller and backend regression source | Complete behavioral tests and R01 closure evidence; none executed |
| QL-I07 | Per-run in-memory Ed25519 credential; existing one-use bootstrap, synthetic session and one-shot grant; scoped terminal revoke command | Independent consolidated host setup/install, automatically mediated renewal, terminal cleanup and supported persistent role rotation/revocation |

### Commands authored, not executed

- task lite:dev:qualification:setup -- --json (read-only discovery; administrator policy required).
- task lite:dev:storage:p5:r01:live:status -- --json (current observations, historical dispositions distinct).
- task lite:dev:storage:p5:r01:live:qualify / resume (real Enhanced collection and current anchor read; exit 2 while overall source remains incomplete).
- task lite:dev:qualification:runtime:machine-prepare -- --run-root RUN_ROOT (requires an independently pinned, already prepared candidate-review runtime with actual policy and trust convergence).
- task lite:dev:qualification:runtime:machine-activate -- --run-root RUN_ROOT --authorization FILE --promotion-public-key FILE --recovery-authorization FILE --recovery-public-key FILE (native owner, independent signatures; never replays an uncertain cutover).
- task lite:dev:qualification:credentials:revoke -- --run-root RUN_ROOT --confirm-recovery-disposed (only after actual committed terminal and separate recovery obligation disposal; no arbitrary principal selection).
- task lite:dev:storage:p5:r01:live:regression (deferred).

The original source-status schema remains available via live:source-status; do not use it as a live readiness record. Machine preparation and activation are deliberately separate at the independent signing boundary; this is not zero-touch closure.

### Administrator boundary

The fixed /etc/pocketlab-lite/r01-live-qualification.json must be independently installed and protected; no candidate-root invocation, sudo rule, account change or automatic self-approval is implemented. The strict policy parser lists exact required fields; an optional runtime scope additionally requires baseline_sha and independent artifact, policy, trust-root and promotion/recovery key file SHA-256 pins. No keys, credentials, trust pins or host configuration were provisioned. Namespace identity alone does not prove effective network filtering, and a signature alone does not prove independent live artifact readback. Both remain explicit outstanding requirements. The legacy controller's disposable local signing mode is not independent QL-I signing authority.

### Safety and qualification status

The machine lane adds production-shipped source behind qualification-only gates, not production authority. Actual source compatibility, OPA rules, capability/catalog binding, runtime migration/claim, source-pinned producer execution, independent key custody, recovery and cleanup are all unvalidated. Preserve genuine human Owner admission and recovery semantics; never substitute machine provenance for human evidence. Do not execute full QL-V or merge from this checkpoint. Complete the remaining source boundaries, then independently qualify the exact final SHA/tree. Review revert of additive continuation commits if necessary; no destructive cleanup or rollback was executed.

## Final source implementation continuation — current truth

This section supersedes the historical “partial” dispositions above. It is
bound to the predecessor source `e8dedfeb62ea8248dddbf43dc9a812070bf92bc4 /
f74091e9bb78b9e9c653bb2f34719911bf2649f1` while the final commit is published
through the PR continuation report. The document intentionally does not embed
the SHA of the commit that contains it.

### Executive disposition

Package QL-I source implementation is complete for the authorized source
boundary. Qualification remains explicitly deferred and unvalidated. Tests,
builds, schema checks, application checks, live producers, external signer
requests, host preparation, runtime cutover, recovery and credential
operations were not executed in the implementation session.

The session-provided complete Package QL-I specification was the normative
requirement input. No separately tracked complete specification attachment was
found in the repository; the source ledger therefore records the requirements
from that session input and does not invent historical gate results.

### Integrated architecture and source owners

```text
protected QL-I policy and host observation
        -> qualification_host_setup / qualification_egress
        -> ephemeral harness principal and persisted OPA admission
        -> run-scoped evidence authority
        -> Q4-005/Q4-006 Enhanced generation and independent evidence review
        -> C3 current proof readback
        -> existing release preparation grant and worker handoff
        -> qualification_controller / qualification_machine_controller
        -> native checkpoint and protected independent runtime readback
        -> independently verified authority response
        -> C3 transition reconciliation
        -> coordinated_runtime_promotion cutover or separately authorized recovery
        -> durable RunState terminal readback, revocation and cleanup
```

The unified command composes existing owners; it does not create a second
release engine, generic signing oracle, storage lifecycle manager or frontend
execution path. The executor receives only signed public responses. Private
promotion, recovery and evidence keys remain service-owned.

### Workstream disposition

| Workstream | Current implementation | Integrated path | Source disposition | Qualification boundary |
| --- | --- | --- | --- | --- |
| QL-I01 authority | Complete source binding across policy, principal, session, grant, runtime, target, artifact, revisions, resources, pins, expiry, one-shot operation and revocation | `qualification_machine_controller` -> `lite_lifecycle_release_machine` -> persisted OPA decision -> existing grant/worker owners | `SOURCE_IMPLEMENTED_UNVALIDATED` | QL-V02 |
| QL-I02 runtime | Complete unattended signer request, protected checkpoint/journal/state readback, native authorization materialization, cutover, recovery journal reconciliation and terminal revocation path | `qualification_controller` -> `qualification_machine_controller` -> `qualification_runtime_readback` -> `backend_runtime_promotion` / `coordinated_runtime_promotion` | `SOURCE_IMPLEMENTED_UNVALIDATED` | QL-V05 |
| QL-I03 producers | Complete Q4-005/Q4-006 Enhanced collection, host egress routing, existing P4 signed-case receipt verification, independent draft readback and evidence review under a run-scoped evidence authority | `run-r01-live-qualification` -> existing P4 case runner/generation/signing -> `qualification_producer_review.p4_receipt_readback` -> native P4 verifier -> independent authority -> runtime grant admission | `SOURCE_IMPLEMENTED_UNVALIDATED` | QL-V03 |
| QL-I04 external trust | Complete C3 discovery, current signed checkpoint readback, transition/reconcile path and candidate privileged-entrypoint rejection | `qualification_anchor` -> existing C3 client/ledger/socket owners | `SOURCE_IMPLEMENTED_UNVALIDATED` | QL-V04 |
| QL-I05 unified workflow | Complete setup, qualify, status, resume, stage fencing, evidence-first producer ordering, runtime-grant ordering, terminal JSON/human state and cleanup sequencing | `run-r01-live-qualification.py` -> `qualification_ql_i.RunState` | `SOURCE_IMPLEMENTED_UNVALIDATED` | QL-V01/QL-V05/QL-V06 |
| QL-I06 regressions/evidence | Complete behavioral regression source, deferred Taskfile lanes, contracts and traceability | `tests/dev/test_dev_storage_qli_*.py`, `Taskfile.yml`, `contracts/dev-storage/qli-*` | `SOURCE_IMPLEMENTED_UNVALIDATED` | QL-V02–QL-V06 |
| QL-I07 setup/credentials | Complete discovery-first host setup result, effective egress observation, ephemeral lifecycle integration and role-specific custodian rotate/revoke interfaces | `qualification_host_setup.py`, `qualification_egress.py`, `qualification_credentials.py` | `SOURCE_IMPLEMENTED_UNVALIDATED` | QL-V01/QL-V04 |

### Corrections to previous partial source

- The coordinator now owns the complete stage sequence: host and authority
  observation, GitHub and PyPI under a run-scoped evidence authority, anchor
  readback, runtime preparation and short-lived release-grant admission,
  anchor transition, runtime promotion, recovery, reconciliation, credential
  cleanup and final cleanup. The runtime grant is deliberately admitted after
  the potentially longer Enhanced producer lanes; it is not stretched to
  cover producer generation.
- The previous signer client integration defect was corrected by placing its
  request method on `SignerClient`; promotion, recovery and evidence methods
  now all use the same verified request/response path.
- Native authorization materialization now preserves the existing native
  verifier contract (`signature`, `authorization_digest` and pinned base64
  public-key file) while retaining the full independently signed QL-I receipt.
- The independent signer no longer relies only on executor-declared checkpoint
  digests. `qualification_runtime_readback.py` is a purpose-limited observer
  with a distinct service identity and public-key pin; it derives the runtime
  root from the protected policy, re-reads the exact checkpoint/preflight,
  deterministic grant journal and active-state projection, and reads the
  backend-owned SQLite grant, policy decision, machine principal/session and
  durable QL-I stage attempts in one read-only snapshot. It signs a short-lived
  observation for the signer. Promotion and recovery receipts carry the
  readback, journal and state digests. The native owner still revalidates all
  files immediately before cutover or recovery.
- The coordinated live owner now names its journal by the one-shot grant
  (`state/backend-runtime/promotions/<grant>/journal.json`), matching the
  recovery owner and independent observer rather than using an unresolvable
  random directory.
- C3 current proof now carries the exact checkpoint into the transition owner;
  the unified pipeline no longer has to reconstruct a checkpoint from a digest.
- OPA machine admission now receives and checks the extended QL-I binding,
  including source shape, identity digests, session/principal, expiry, purpose,
  one-shot operation and `production_access == false`.
- The prior partial producer path now routes non-offline child work through a
  pinned host launcher when QL-I mode is active. Application URL checks remain
  supplementary validation and are not treated as egress enforcement.
- The former runtime-only credential revoke task is retained as an internal
  diagnostic owner; the mandatory public rotate/revoke interfaces now target
  role-specific independent credential custody.
- Durable JSON run state and the backend migration/service contract now fence
  duplicate runs, changed source/policy, started-but-uncertain stages and
  terminal readback without adding production authority.
- The coordinator now calls the existing P4 collection owner directly; the
  independent producer-review module is limited to reviewer-side readback and
  signature binding rather than an unused or competing collection helper.
- Evidence claims are validated through their evidence-specific source/run/
  artifact branch, while promotion and recovery retain their checkpoint and
  production-state bindings. This prevents the shared claim binder from
  rejecting valid evidence requests or weakening runtime claims.
- Expired authority is accepted only by persisted owner-reconciliation and
  terminal-cleanup paths; revoked authority and unobserved effect stages remain
  fail-closed. Enhanced P4 resource observations are durably bound to the run
  and cannot be replaced after readback.
- Independent signer operations now persist the exact request digest and
  verified response before returning it. Runtime authority and producer
  evidence requests persist retry-stable intent before exchange, so a dropped
  response can return the same signed response while a changed nonce, claims
  or operation remains a replay failure. Native authorization files are
  idempotent only when their existing bytes exactly match the verified result.

The initial durable binding is explicitly an evidence-purpose binding whose
one-shot grant identity is the QL-I run identity. After the producer and
current-anchor read stages, `runtime_prepare` replaces it with the actual
short-lived backend release-grant binding. Subsequent C3 transition,
promotion, recovery and terminal cleanup stages use that runtime binding; a
producer review cannot accidentally consume or extend the runtime grant.

### Durable state, recovery and cleanup

`qualification_ql_i.RunState` uses a private lock, atomic `O_NOFOLLOW`
replacement and directory fsync. A started stage cannot be run again without
owner reconciliation. Observed stages are immutable; changed terminal
readback fails closed. The persisted backend companion is
`lite_qli_run_state.py` with schema `0070_qli_independent_run_state.sql`.
The coordinator treats ambiguous promotion as recovery-required and invokes
the existing native recovery owner only after obtaining a purpose-specific
recovery authorization. Credentials are revoked only after committed or
recovered terminal state. Run-owned cleanup preserves the runtime root and
protected evidence until the existing lifecycle owner proves a safe
disposition.

### Contracts, regressions and traceability

The source contracts are:

- `contracts/dev-storage/qli-run-state.schema.json`
- `contracts/dev-storage/qli-independent-authority.schema.json`
- `contracts/dev-storage/qli-egress-attestation.schema.json`
- `contracts/dev-storage/qli-host-readiness.schema.json`
- `contracts/dev-storage/qli-runtime-readback.schema.json`
- `contracts/dev-storage/qli-source-traceability.schema.json`
- `contracts/dev-storage/qli-source-traceability.json`

The deferred regression source is split into authority, producer, external
trust and orchestration modules under `tests/dev/test_dev_storage_qli_*.py`.
Taskfile lanes cover backend/OPA authority, producer/egress, signer, C3,
runtime, recovery, orchestration, CLI/schema and the aggregate QL-I suite.
The traceability JSON records every QLI-G01 through QLI-G30 gate individually,
including the original requirement, previous disposition, reused infrastructure,
corrected implementation paths and symbols, integrated execution path,
regression source, source disposition, deferred activity, blocker and
explanation.

### Host preparation and credential boundaries

`qualification_host_setup.py` discovers native WSL2/ext4, source identity,
capacity/inodes, protected policy, machine/signer/runtime-observer identities,
signer and observer sockets, ledger custody, egress, C3 and credential custody
before returning readiness.
The signer observation is implemented by
`qualification_independent_authority.discover`; it checks the service UID,
client UID, observer UID, protected socket parents and ledger without opening
private keys. The purpose-limited runtime observer derives its paths from the
protected runtime parent and run identity, and never accepts caller-supplied
state paths. It
performs no implicit sudo, account,
firewall, namespace, service or key installation. If administrator work is
required, it emits one consolidated source-controlled action with no broad
sudo rule or root shell. `qualification_credentials.py` supports only the
role-specific roles declared by the protected policy and requires current
public-key identity, independent review digest, replacement continuity and a
custodian response. Unsupported roles remain blocked.

### Storage-management disposition

The implementation reused the existing developer-storage owners and did not
create a clone, worktree, build bundle or qualification evidence set. The
native repository remained on ext4 with a large free-space and inode reserve.
The existing managed qualification roots, historical evidence, caches,
unknown artifacts, runtime state, keys and recovery materials were preserved.
No local artifact was removed and no archive was written. The authorized
existing NAS destination was inspected read-only only; no archive publication
or local deletion was authorized by an identified eligible artifact. Final
capacity and inode observations are reported in the session continuation and
must not be inferred as virtual-disk reclamation.

### Validation deferral and QL-V binding

The exact future interfaces are:

    task lite:dev:qualification:setup -- --json
    task lite:dev:storage:p5:r01:live:qualify -- --json
    task lite:dev:storage:p5:r01:live:status -- --json
    task lite:dev:storage:p5:r01:live:resume -- --json
    task lite:dev:qualification:credentials:rotate -- --role ROLE --current-public-key KEY --replacement-public-key KEY --review-digest DIGEST --review-attestation PATH
    task lite:dev:qualification:credentials:revoke -- --role ROLE --current-public-key KEY --review-digest DIGEST --review-attestation PATH

These commands were authored, not executed. The detailed QL-V01 through
QL-V06 preconditions, exact-source identity rule, commands, expected state
transitions, evidence requirements, negative cases, recovery and cleanup are
in [the QL-V handover](developer-storage-r01-package-ql-v-qualification-handover.md).
The final immutable commit/tree is deliberately bound by the PR continuation
readback rather than embedded recursively in this document.

### Risks and rollback

The remaining risks are unvalidated compatibility with the actual protected
administrator policy, external signer/C3/credential-custodian services, host egress launcher,
current producer metadata and native coordinated-runtime state. Source
completion does not establish effective isolation, independent custody,
successful producer generation, runtime convergence or qualification success.
Rollback is a reviewed revert of the additive source commits on the existing
feature branch. Preserve all historical Q/Q-R/R01 evidence and any future
run-owned unresolved state; do not reset, merge, release, deploy or delete
feature history as part of rollback.

### Enterprise value

The source now gives Pocket Lab Lite one coherent, auditable developer
qualification control plane with independent machine authority, bounded
external producers, purpose-limited signatures, durable uncertain-effect
handling, explicit Human Owner separation, C3 continuity, role-aware
credential custody and a complete future QL-V execution contract. It reduces
manual routine coordination without weakening production or operational
boundaries.

## P5 Stage 1C — QTC corrective continuation

The QTC continuation is documented in
[developer-qualification-trust-capsule.md](developer-qualification-trust-capsule.md).
It is part of Package QL-I and does not create a second qualification or
storage platform. The source owners are the existing QL-I coordinator,
independent authority, runtime observer, C3/resource owners and storage
lifecycle, with the following additive protected boundary:

- `qualification_trust_capsule.py` loads the external signed QTC policy and
  approved-bundle record, verifies protected software/file/dependency/source
  identities, evaluates exact candidate eligibility and performs bounded
  discovery-first reconciliation.
- `qualification_host_admin.py` exposes only the protected fixed-purpose
  administrator request/serve entrypoints. It never accepts a shell,
  executable path, destination, environment or candidate-selected policy.
- `qualification_containment_launcher.py` and
  `qualification_containment_observer.py` bind the producer boundary to fresh
  run, host, namespace, cgroup, launcher, policy, destination and resource
  observations.
- `qualification_service_entrypoints.py` and the native unit definitions
  connect the existing signer, runtime observer, producer reviewer, C3 and
  credential owners under separate policy-pinned identities.
- `qualification_host_enrollment.py` and the fixed `qli-enroll` wrapper add
  the Stage Zero Owner-authorized enrollment handoff. The unprivileged
  `prepare` path records only a reviewable plan; the protected no-argument
  path requires root-owned staging, the pinned QL-I administrator root and a
  sanitized environment before publishing QTC state. A fresh authorized host
  materializes the exact checkout, establishes native containment, initializes
  role ledgers and then constructs the complete QL-I policy; an existing host
  must already have a complete, source-bound policy and valid trust state.
- `qualification_delegated_authority.py` provides the narrow candidate-
  eligibility issuer with its own key, scope digest, expiry and replay ledger;
  it cannot install software, alter policy or issue a privileged command. Its
  artifact claims are obtained through the fixed producer-reviewer observation
  operation and signed manifest, never accepted from the candidate alone.
- `qualification_containment_enforcement.py` contains the administrator-only
  native namespace, nftables, DNS and cgroup-v2 establishment path. The
  socket-activated systemd launcher owns namespace placement, verifies the
  executor peer, drops to the executor UID, and attaches before child
  creation so descendants remain in the delegated resource boundary; actual
  establishment remains deferred.

Finding 1 is corrected at source by making initial trust an explicit external
prerequisite and by providing a fixed administrator boundary for routine
authorized reconciliation. The executor cannot manufacture the authority,
approve its own bundle, rewrite standing policy, access independent private
keys or invoke an arbitrary privileged operation.

The related preliminary dispositions are conservative: PRE-01 is source
corrected through the protected installation/policy/reconciliation path;
PRE-02 is source corrected through fresh exact-run containment checks;
PRE-03 is source corrected through independent producer review before
purpose-specific signing; PRE-04 is source corrected through setup/readiness
and producer/runtime sequencing; and PRE-05 is source corrected by the QTC
regression source and Taskfile lane. None of these dispositions establishes
runtime qualification or live independent custody.

The QTC acceptance matrix is
`contracts/dev-storage/qtc-source-traceability.json`. It supplements rather
than replaces QLI-G01 through QLI-G30. The QLI traceability record now names
the QTC source seams for affected gates while preserving each historical
`previous_disposition`; no historical Q/Q-R evidence was rewritten and no
unrelated QL-I gate was closed.

The 44-test QTC/OTE and 43-test directly affected QL-I counts above are
historical checkpoint evidence. The current CAC continuation re-executed the
repository's bounded QTC and QL-I selectors, including authority, producer,
external-trust, runtime-readback, orchestration/recovery, CLI, managed
transport and machine-controller behavior; overlapping selections are not
added together. The exact final command/count is recorded in the private
session package. The existing setup command remains read-only with respect to
privileged state and continues to stop before qualification. Stage Zero
preparation and status are exposed through
`lite:dev:qualification:qtc:enrollment:prepare` and
`lite:dev:qualification:qtc:enrollment:status`; a future authorized
administrator request is separately represented by
`task lite:dev:qualification:qtc:admin-request -- --json`.

The CAC continuation also adds explicit stage prerequisites and single-owner
reconciliation for interrupted effects, truthful typed stage failures,
read-only status behavior, signed credential renewal with expiry fencing,
complete trusted-bundle dependency closure, and phase-by-phase shared CLI
presentation. This remains `SOURCE_IMPLEMENTED_UNVALIDATED`: no privileged
installation, operational service, live producer, external trust operation,
runtime cutover or QL-V execution occurred.

## CAC residual continuation — corrected source seams

The historical PEA-F001–F012 and QLI-F001–F016 definitions remain the
authoritative finding identities. The continuation reconciliation restores
those definitions individually; a correction is not assigned to a finding
merely because it is nearby in the call graph.

The existing C3 service now enforces the QL-I transition-review envelope at
the service boundary. A QL-I prepare or commit must carry the independently
signed request/response, exact reviewer binding, source/tree, workspace,
checkpoint, predecessor, policy/authority revisions, purpose, resource pins,
expiry and receipt digest. Missing, altered, expired, replayed or wrong-scope
reviews are rejected; ordinary P4 anchor scopes retain their existing request
shape. The fixture uses an in-memory ledger and disposable Ed25519 keys only.

The coordinator retains the original six QL-V purposes and adds source-enforced
stage selection to the existing `qualify`/`resume` commands. A selected stage
executes only its mapped internal effects and reports `stage-complete` rather
than full qualification; a later stage requires the same durable run and
previous successful observations. `status` and `setup` reject stage selectors
and remain read-only. The current internal mapping is recorded in the QL-V
handover; no documentation convention substitutes for the source fence.

The current continuation also adds the review-only Owner package path and
socket-activation-aware readiness readback. These changes do not establish
protected trust, issue persistent credentials, start services, execute a
producer, promote/recover a runtime or run QL-V.

The QL-I producer boundary now requires the existing P4 signer to have emitted
the exact `Q4-005.signed.json` or `Q4-006.signed.json` receipt before the
purpose-specific QL-I evidence signer is contacted. The reviewer reopens that
receipt through `dev_storage_case_evidence._verify` and `verify_fixture`, then
binds the native receipt digest into the QL-I claims. The two producer cases
are not treated as a complete P4 aggregate; `dev_storage_case_runner.assemble`
remains the existing full-catalog assembly owner. Missing, changed, unsigned
or wrong-key P4 receipts remain blocked.

## FEC residual blocker closure — source disposition

The current residual correction keeps source, fixture and qualification statuses
separate. Protected staging now binds the exact Git repository, branch, commit,
tree, executable intent, file ownership/mode metadata, complete dependency
closure, source-materialization digest and plan digest. The review package is
private, mode `0600`, and its approval helper requires an independently supplied
package identity before it can sign; no Owner key or protected staging effect is
performed here.

Containment evidence is represented as three explicit dimensions: configured
policy, application behavior and effective native enforcement. URL rejection,
resolver output, redirect handling and sanitized environment are not native
enforcement evidence; missing native denial readback remains fail-closed and
unvalidated. QL-V04 is a read-only external trust readback, while C3
transition and terminal credential disposition remain owned by QL-V05 and
QL-V06. These source corrections do not close QLI-G05 or QLI-G27 as observed
qualification gates. QLI-G30 retains its original meaning, `Source-only
execution boundary respected`: the historical source record is tracked as
`SOURCE_IMPLEMENTED_UNVALIDATED` because the available handover evidence is not
a complete independent historical audit. The current FEC continuation scope is
reported separately, and actual QL-V execution remains `DEFERRED_EXECUTION` and
unvalidated.
