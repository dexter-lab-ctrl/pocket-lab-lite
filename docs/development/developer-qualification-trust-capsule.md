# Pocket Lab Lite Autonomous Qualification Trust Capsule

Status: `SOURCE_IMPLEMENTED_UNVALIDATED`  
Package: QL-I corrective continuation, P5 Stage 1C  
Runtime installation and QL-V qualification: `DEFERRED_EXECUTION`

## Objective and disposition

The Autonomous Qualification Trust Capsule (QTC) is a small, protected
extension of the existing QL-I qualification control plane. It supplies a
fixed administrator boundary for approved host preparation, binds candidate
eligibility to exact source, and requires independent evidence before the
existing purpose-specific signer can sign producer evidence. It does not
create authority from the checkout, grant production access, initiate
qualification from setup, or replace the existing C3, resource, harness,
storage or runtime owners.

This document records source implementation and bounded source-level regression
only. No QTC installation, administrator operation, service start, credential
operation, network change, producer workload, runtime cutover, device operation
or effectful qualification command was executed for this continuation. The
focused QTC/OTE source regression target and the directly affected QL-I source
lane were executed; neither is evidence of host enrollment or runtime
qualification.

## Operational establishment continuation (QTC-E0 through QTC-E7)

The operational-establishment continuation adds a single Stage Zero boundary
to the source implementation. The unprivileged command

    task lite:dev:qualification:qtc:enrollment:prepare

creates a reviewable, sanitized plan under the ignored developer state root.
It requires the exact clean branch and records the bundle file digests,
interpreter/dependency identities, service definitions, persistent-state and
rollback rules, denied capabilities and external prerequisites. It does not
write protected roots, create accounts, generate trust keys, install units or
start services.

The future Owner handoff stages that exact source and plan below the protected
QTC bootstrap root and executes the fixed, no-argument command:

    sudo /opt/pocketlab-qualification/bootstrap/qli-enroll

The command is source-owned, rejects arguments, uses a sanitized interpreter
environment and accepts no command, path, credential or key input. Its root
invocation is the one consolidated Owner authorization. On a genuinely fresh
authorized host it constructs the complete QL-I policy only after the fixed
checkout, native containment and durable role ledgers exist; on an existing
host it requires and verifies the complete protected QL-I policy before reuse.
The executor never creates or receives the administrator root key. If the
protected policy, staging, root pin or Owner boundary is absent, the result is
a precise blocked disposition rather than self-established trust.

Enrollment is durable and change-only. It preserves existing keys and ledgers,
fences an in-progress or uncertain state, publishes a signed QTC policy and
bundle record, establishes the delegated candidate-eligibility service, and
reconciles only the fixed service units. A completed enrollment is reused; an
uncertain state is preserved for separately authorized reconciliation.

The read-only status command is:

    task lite:dev:qualification:qtc:enrollment:status -- --json

Human output and JSON are derived from the same sanitized state. The supported
states include `ENROLLMENT_PREPARED`, `OWNER_AUTHORIZATION_REQUIRED`,
`INITIAL_TRUST_REQUIRED`, `ENROLLED`, `RECONCILED`,
`INFRASTRUCTURE_READY`, `CONTAINMENT_UNPROVED`, and blocked dispositions.
`QUALIFIED` is not produced by enrollment or readiness.

## OTE-F01 through OTE-F06 first-enrollment closure

The OTE continuation closes the first-enrollment source path without creating
a second lifecycle framework:

- `OTE-F01`: `qualification_host_enrollment.py` distinguishes a genuinely
  empty protected state from an existing state, creates the administrator
  root only on the fresh path, reuses valid keys and preserves an interrupted
  state for reconciliation. Repeated enrollment re-reads the protected
  policy, approved bundle, service endpoints and independent protocol
  readiness before it reports reuse. The protected enrollment state records
  phases, effects and blockers.
- `OTE-F02`: `_initial_qli_policy` builds and parses the complete QL-I policy
  after checkout, native containment and role ledgers are established. An
  existing policy is loaded and verified instead of being silently replaced.
- `OTE-F03`: `qualification_containment_enforcement.py` is the administrator
  owner for the fixed Linux network namespace, fail-closed nftables table,
  DNS destination sets and cgroup-v2 resource boundary. A socket-activated
  systemd launcher owns namespace placement, validates the fixed child shape,
  drops to the QL-I executor UID before spawning, and joins the fixed cgroup
  before descendants run. The independent observer reads the actual namespace
  and ruleset.
- `OTE-F04`: enrollment initializes or reuses the signer, runtime observer,
  producer reviewer, C3, credential custodian, containment observer and
  delegated-authority identities, role keys and ledgers through their existing
  service owners. No executor path receives a private key.
- `OTE-F05`: the delegated authority requests a fixed artifact observation
  from the independent producer reviewer. The reviewer reopens the approved
  bundle file set, signs a fresh manifest and the candidate record binds that
  manifest digest, source, baseline, policy revisions, expiry, revocation and
  replay state.
- `OTE-F06`: protected staging binds exact source/tree/file/dependency and
  interpreter identities; enrollment uses an exclusive lock, fixed paths,
  atomic records and active-transaction fences. Unknown custody, key mismatch,
  ledger mismatch or populated incompatible cgroups block without repair.

All six dispositions remain `SOURCE_IMPLEMENTED_UNVALIDATED`. Owner staging,
privileged enrollment, service startup, live containment and qualification are
environmental prerequisites for the later QL-V handover.

## Architecture

```mermaid
flowchart TD
    C[Clean exact-source checkout] --> H[QL-I host setup]
    H --> D[QTC read-only discovery]
    D --> P[Protected standing policy]
    P --> A[Fixed administrator socket]
    A --> R[Discovery-first reconciliation]
    R --> T[Approved trusted bundle]
    R --> S[Protected service identities and units]
    S --> I[Signer, observer, reviewer, C3 and custodian]
    I --> M[Reviewer-signed artifact manifest]
    H --> E[QL-I producer launcher]
    E --> O[Independent fresh containment observer]
    O --> E
    E --> Q[Enhanced producer stages]
    Q --> V[Independent reviewer attestation]
    V --> G[Purpose-specific evidence signer]
    G --> L[Existing QL-I/C3/runtime lifecycle]
```

The executor can request only the fixed reconciliation or run-scoped
containment-observation operations. It cannot provide a command, executable,
path, policy, destination, key or privilege request.

```mermaid
flowchart LR
    subgraph Independent[Administrator-controlled trust boundary]
      Policy[Signed QTC policy]
      Approval[Signed approved-bundle record]
      Keys[Persistent service keys]
      Ledgers[Signer/C3/custody ledgers]
      Admin[Fixed administrator service]
      Observer[Containment observer]
    end
    subgraph Candidate[Candidate-controlled, unprivileged boundary]
      Source[Exact clean source]
      Request[Fixed request only]
      Run[Ephemeral run identity]
      Producer[QL-I producer process]
    end
    Policy --> Admin
    Approval --> Admin
    Keys --> Admin
    Ledgers --> Admin
    Admin --> Observer
    Source --> Request
    Request --> Admin
    Observer --> Producer
    Run --> Producer
    Producer -. no private-key access .-> Keys
    Producer -. cannot rewrite .-> Policy
```

### Persistent and ephemeral state

Persistent state is owned by the independently approved installation and is
not recreated for a candidate: protected software versions, the active bundle
pointer, signed policy, service identities, public-key pins, signer/C3/custody
ledgers and service configuration. Candidate state is exact commit/tree,
baseline, artifact digests, policy revision, authority epoch, eligibility
expiry and bounded scope. Run state is ephemeral: run identifiers, temporary
sessions, one-shot grants, run-owned workspaces, containment observations and
resource reservations. Terminal cleanup must not rewind persistent ledgers or
remove unresolved state.

### Autonomous setup lifecycle

```mermaid
sequenceDiagram
    participant X as Unprivileged QL-I executor
    participant Q as Protected QTC policy
    participant A as Administrator service
    participant O as Independent observer
    participant S as Existing QL-I services
    X->>Q: Read fixed policy and source identity
    X->>A: Fixed reconcile request
    A->>A: Verify peer, policy, bundle, ledger and transaction state
    A->>A: Discover, calculate bounded changes, apply approved changes
    A->>S: Prepare/reuse fixed services
    A-->>X: Sanitized effects and readiness state
    X->>A: Fixed refresh-containment(run_id)
    A->>O: One-shot run-bound observation
    O-->>X: Signed fresh observation through protected record
    X->>S: Existing setup/status path
    Note over X,S: Setup reports readiness and stops; it never starts QL-V.
```

The states are `MISSING`, `VALID`, `REPAIRABLE`, `DRIFTED`, `BLOCKED`,
`UNKNOWN` and `ACTIVE_TRANSACTION`. Missing infrastructure is established only
when the signed standing policy permits it. Unknown ownership, key mismatch,
ledger mismatch, unsafe drift or active transactions block; persistent keys
and historical ledgers are never regenerated as generic repair.

### Service reconciliation

```mermaid
flowchart TD
    F[Fixed approved bundle] --> V[Verify file/dependency/source digests]
    V -->|valid| Reuse[Reuse current version and state]
    V -->|missing| Install[Atomic version install]
    Install --> Pointer[Atomic current pointer update]
    Pointer --> Units[Publish only exact service units]
    Reuse --> Units
    Units --> Ready[Observe socket UID, parent custody and readiness]
    Ready -->|valid| Keep[Keep healthy service]
    Ready -->|missing and allowed| Start[Start fixed approved unit]
    Ready -->|drifted/unknown| Block[Block and preserve state]
    Start --> Keep
```

Systemd unit definitions are source-owned under `services/systemd/`. The
administrator service and root-owned socket-activated containment launcher are
fixed-purpose boundaries; the other units run under separate service
identities with restricted paths, resources and address families. The launcher
accepts only fixed producer/fetch shapes, verifies the executor peer UID, and
drops to that UID before candidate code starts. The actual systemd installation
remains a future administrator action. If the host lacks compatible systemd
support, the policy must identify an independently approved equivalent; the
candidate does not invent a fallback process manager.

## Existing infrastructure reused

QTC composes the existing owners rather than creating a second qualification
platform:

- `qualification_host_setup.py` remains the developer-facing discovery and
  unprivileged run-state owner.
- `qualification_independent_authority.py` remains the purpose-specific
  signer and durable signing-ledger owner.
- `qualification_runtime_readback.py` remains the independent checkpoint,
  journal and state observer.
- `qualification_producer_review.py` now has a protected reviewer service
  that reopens actual preserved artifacts and produces a signed attestation.
- `qualification_egress.py` remains the QL-I egress contract and delegates
  process admission to the fixed QTC launcher.
- `qualification_credentials.py` retains role-specific client behavior and
  now contains the protected custodian protocol with signed review, durable
  operation replay protection, rotation, revocation and signed readback.
- Existing C3 modules (`qualification_anchor.py`,
  `dev_storage_anchor_service.py`, `dev_storage_trust_anchor.py` and the C3
  admin/custodian/authority/reviewer modules) remain the C3 owners.
- Existing resource enforcement in `dev_storage_case_resources.py` remains
  the cgroup/resource reservation owner.
- Existing `run-r01-live-qualification.py` remains the sequencing owner.

## TC0–TC7 source implementation

| Phase | Source result | Boundary and deferred limitation |
|---|---|---|
| TC0 | `SOURCE_IMPLEMENTED_UNVALIDATED` | Repository, branch, host/storage observations and source gap ledger were inspected read-only. No protected trust material was read. |
| TC1 | `SOURCE_IMPLEMENTED_UNVALIDATED` | `qualification_trust_capsule.py`, trusted-bundle manifest/contracts and fixed units verify external approval, exact files, architecture, policy revision and atomic version installation. No bundle was approved or installed. |
| TC2 | `SOURCE_IMPLEMENTED_UNVALIDATED` | `reconcile`, `serve_admin`, fixed request client, state classification, change-only actions, transaction markers and rollback-preserving pointer updates implement the future autonomous path. No account, directory, service or policy was changed. |
| TC3 | `SOURCE_IMPLEMENTED_UNVALIDATED` | Fixed service entrypoints connect the existing signer, runtime observer, reviewer, C3 and credential owners. First enrollment now initializes or reuses role-specific ledgers and keys through existing owners. Private keys and live ledgers were not created or opened. |
| TC4 | `SOURCE_IMPLEMENTED_UNVALIDATED` | The administrator-only containment owner has source paths for the native namespace, nftables policy, DNS bindings and cgroup-v2 limits; the unprivileged launcher admits descendants into the fixed cgroup, while the observer binds fresh readback to run/host/namespace/cgroup/launcher/policy. No namespace, firewall, cgroup or network rule was changed. |
| TC5 | `SOURCE_IMPLEMENTED_UNVALIDATED` | Exact clean source, commit/tree, baseline, bundle approval, policy revisions, expiry/revocation and production denial are evaluated from an external signed candidate record. No candidate authorization was issued. |
| TC6 | `SOURCE_IMPLEMENTED_UNVALIDATED` | QTC/OTE source regressions cover first enrollment, policy sequencing, custody, artifact observation, reconciliation, identity, reviewer, containment, resource, lifecycle and sequencing negative cases. The 44/43 counts are retained as historical checkpoint evidence; the current CAC closure is bound to the final bounded lanes recorded below. Protected-runtime and broad lanes remain deferred. |
| TC7 | `SOURCE_IMPLEMENTED_UNVALIDATED` | Host readiness, JSON/status contracts, traceability, QL-I implementation notes, QL-V handover and storage guidance are integrated. Publication readback is the only post-commit external confirmation; CI is not inspected. |

## Trusted installation and standing policy

The protected policy is fixed at `/etc/pocketlab-lite/qtc-provisioning.json`
and is loaded independently of the checkout. It binds the repository, branch,
QL-I policy digest, policy revision, authority epoch, delegation revision,
administrator identity, executor UID, fixed protected roots, service identities,
allowed actions, candidate record, containment pins, resource scope and the
explicit development-only/qualification-not-started/production-denied state.
The policy is Ed25519-authenticated and must not be writable by the executor.

The approved-bundle record at
`/etc/pocketlab-lite/qtc-approved-bundle.json` binds bundle version, source
identity, every required file digest, dependency identities, architecture,
entrypoints, the fixed system interpreter and its resolved root-owned digest,
policy/authority revisions, expiry and independent approval.
The active protected pointer must resolve to that approved version. A
candidate checksum or green workflow cannot create approval. Installation
preserves the previous version for reviewed rollback and never rewinds trust
ledgers.

The administrator entrypoint is only valid from the protected installation.
Its socket protocol has a fixed operation set (`reconcile` and
`refresh-containment`), exact request fields, peer-UID checks, policy/source
binding, replay ledger and active-transaction fencing. It accepts no command,
executable, environment, destination or arbitrary path. The developer-facing
command is therefore a request/readiness surface, not a sudo wrapper.

## Service custody and independent evidence

The signer, runtime observer, producer reviewer, C3 service and credential
custodian have distinct policy-pinned UIDs, endpoints and public keys. The
executor never receives their private keys. The producer reviewer service
reopens the run-owned draft, fixture, resource and preservation observations;
its signed attestation is included in the exact evidence-signing request and is
verified by the signer before a purpose-specific evidence receipt is accepted.
An internally consistent executor claim is insufficient.

For candidate eligibility, the reviewer also exposes only the fixed
`observe-artifacts` operation to the delegated authority. It hashes the
administrator-approved bundle files, writes the signed non-secret manifest
with atomic replacement and returns its digest. The delegated authority keeps
the request/replay ledger and never accepts a candidate-selected filesystem
path.

Credential rotation and revocation require a role-specific review attestation,
current public-key match, one-use operation ID/nonce, durable state, replay
ledger, signed response and trust-continuity readback. Initial role state and
all real key operations remain independently administered environmental
prerequisites; this source session created none.

## Effective containment and exact-source authorization

The QTC launcher is a fixed unprivileged entrypoint. It sets no-new-privileges,
bounded CPU/file/process limits, removes proxy and secret environment state,
rejects root, disables redirect/proxy fallback for bounded HTTPS fetches and
admits only the fixed QL-I producer script/module shapes. The effective host
namespace, delegated cgroup and enforcement configuration remain administrator
owned. The launcher does not constitute a generic privileged command broker.

Before a producer child starts, QL-I now requires both the existing effective
egress observation and a fresh QTC observation with the exact run ID. The
observation is rejected if it is stale, future-dated, replayed, from another
host/namespace/cgroup/launcher/policy, missing child/DNS/redirect containment,
or outside the approved destination/resource scope. The independent observer
also checks the run-bound QL-I egress observation. The administrator-only
native enforcement owner establishes or reuses the fixed namespace, cgroup-v2
limits and `inet/pocketlab_qtc` nftables table, including the fail-closed
output chain, DNS containment chain, approved-host set and scope comments. A
populated cgroup with incompatible limits, an unknown table or changed
bindings blocks rather than being overwritten. The source path exists; its
installation and actual readback remain future authorized operations.

Candidate eligibility reads the protected external record at
`/etc/pocketlab-lite/qtc-candidate-eligibility.json`. It requires exact
repository, branch, clean checkout, candidate commit/tree, reviewed baseline,
workspace identity, artifact and bundle digests, policy revisions, expiry,
revocation state, development environment and qualification-not-started state.
Artifact digests are independently observed by the producer-reviewer service
from the fixed approved bundle file set and are signed in
`/var/lib/pocketlab-qualification/producer-reviewer/artifact-manifest.json`;
the delegated service rejects a candidate claim that does not match that
manifest. The candidate cannot write this record, the manifest or the standing
policy. GitHub provenance is not required; any future provenance input must
remain an independently verified supplemental fact.

## Developer interface and blocked states

The supported source commands are:

    task lite:dev:qualification:setup -- --json
    task lite:dev:qualification:qtc:status -- --json
    task lite:dev:qualification:qtc:enrollment:prepare
    task lite:dev:qualification:qtc:enrollment:status -- --json
    task lite:dev:qualification:qtc:admin-request -- --json
    task lite:dev:qualification:regression:qtc

The first command retains the existing setup owner and reports QTC state; it
does not start qualification. The status command is read-only. The admin
request is a fixed future request and is not executable successfully until an
independent installation, policy, socket and standing authorization exist.
The focused QTC regression task is source-level and non-privileged; it may be
run before enrollment. Broader QL-I/QL-V lanes remain deferred until the exact
handover authorization is active.

Human and JSON outputs derive from the same observations. Expected blocked
dispositions include `INITIAL_TRUST_REQUIRED`,
`TRUSTED_INSTALLATION_REQUIRED`, `HOST_PREPARATION_BLOCKED`,
`CANDIDATE_NOT_ELIGIBLE`, `CONTAINMENT_UNPROVED`,
`INDEPENDENT_SERVICE_UNAVAILABLE`, `TRUST_CUSTODY_INVALID` and
`ACTIVE_TRANSACTION_BLOCKED`. Successful readiness never means that
qualification has started.

## QL-I findings and traceability

The continuation directly addresses the related source dependencies:

- `PRE-01`: corrected by the external signed installation/policy and fixed
  administrator reconciliation boundary; actual trust establishment remains
  unvalidated.
- `PRE-02`: corrected in source by exact-run, namespace/cgroup/launcher/policy
  binding and freshness checks at containment admission; effective host
  enforcement remains unvalidated.
- `PRE-03`: corrected in source by the independently administered producer
  reviewer and signer-side attestation verification; real producer/signing
  operations remain unvalidated.
- `PRE-04`: corrected in source by setup/readiness separation and explicit
  producer → review → C3/runtime sequencing; runtime promotion remains
  deferred.
- `PRE-05`: corrected in source by the QTC regression suite and Taskfile
  wiring; the focused QTC and directly affected QL-I source lanes were
  executed, while broader and protected-runtime lanes remain deferred.

The affected QLI-G01–QLI-G30 dispositions remain conservative. QTC source
paths are added to the existing traceability record without overwriting
historical dispositions or claiming independent qualification. Requirements
QL-I01 through QL-I07, R01-001/R01-016/R01-026, F002/F003/F004, Q-G08,
Q-G13, Q-G28, QR-G11 and QR-G17 remain subject to their original definitions
and future exact-source evidence.

The QTC acceptance matrix is
`contracts/dev-storage/qtc-source-traceability.json`. All entries use
`SOURCE_IMPLEMENTED_UNVALIDATED`, `EXISTING_REUSED`,
`PARTIAL_SOURCE`, `BLOCKED_SOURCE`, `DEFERRED_EXECUTION` or
`ENVIRONMENT_PREREQUISITE`; it contains no runtime PASS claims.

## QL-V readiness dependency sequence

```mermaid
flowchart LR
    V1[QL-V01 source/policy identity] --> V2[QL-V02 trusted installation and authority]
    V2 --> V3[QL-V03 fresh Enhanced producers and reviewer]
    V3 --> V4[QL-V04 C3 and credential custody]
    V4 --> V5[QL-V05 runtime promotion/recovery]
    V5 --> V6[QL-V06 final evidence, cleanup and handover]
    V1 -. setup/status only .-> V2
    V2 -. no native cutover .-> V3
```

Future operators must establish the approved bundle and standing policy first,
then verify exact source and fresh host readiness, run non-effectful
regressions, exercise independent services and reviewer evidence, run the
Enhanced producers, and only then use the existing runtime owner for separately
authorized promotion or recovery. Setup, status and producer-only stages do
not implicitly promote the native runtime. A failed or uncertain stage is
reconciled from durable state; it is never blindly replayed.

## Storage lifecycle and trust assumptions

QTC uses existing developer-storage lifecycle owners. It does not create a
second archive scheduler, log manager or qualification database. Persistent
keys, signed receipts, C3/signer ledgers, active reservations, recovery state,
historical evidence and unknown artifacts are retained. Ordinary disposable
logs may be removed only after ownership, inactivity, reference safety and
retention are established. Plaintext credentials and private keys are never
sent to ordinary NAS development archives.

The preceding QTC source session performed bounded storage inspection and
removed only fourteen inactive, session-owned pytest scratch directories under
the developer state root after ownership and reference checks; no logs,
historical evidence or protected state was removed. During this OTE
continuation no additional deletion or archive write was justified: the
working tree, protected evidence and unknown state were preserved. The
authorized Pocket-Lab-Lite-Dev NAS destination was not used for this source
publication. Exact capacity, inode, footprint and reclamation observations
are recorded in the external continuation report.

The trust model explicitly assumes that the WSL2 administrator/root boundary,
protected Linux paths, systemd (where used), delegated namespace/cgroup and
external policy/key custody are controlled independently of the candidate. If
the executor has unrestricted sudo, Docker-equivalent host authority or
Windows-side root access, Linux UID separation alone is not strong independent
custody; QTC must report that environmental limitation rather than claim
trust.

## Deferred validation and rollback

The earlier 44-test QTC/OTE and 43-test directly affected QL-I counts are
retained as historical checkpoint evidence. The current CAC closure uses the
repository's bounded QTC target plus the deduplicated current-candidate union
of QTC/OTE, QL-I authority/producer/external/orchestration/runtime, managed
transport, driver and machine-controller tests; the exact final count and
commands are recorded in the private session package. Protected schema/readiness
validation, builds, service starts, administrator operations, credential
creation/rotation/revocation, network changes, namespace/cgroup changes,
producer workloads, runtime cutover, device operations and Server Phone
operations remain deferred. The future QL-V handover lists the required
positive and negative evidence.

## CAC-00 through CAC-05 source closure

The current source correction reuses the existing owners and closes the
reviewed implementation seams: native directories require directory custody
semantics while regular files retain single-link custody; the protected bundle
and manifest include the complete local Python import closure; protected
staging requires a signed, digest-bound Owner approval; enrollment locks before
state discovery/publication; service readiness reads every fixed unit and
endpoint; structural containment cannot be promoted to behavioral containment;
delegated and producer-reviewer paths refresh policy and artifact bytes; and
credential renewal is signed, bounded and expiry-fenced.

QL-I effect admission now fences runtime preparation, C3 transition, promotion,
recovery, reconciliation, credential disposition and cleanup to successful
prior-stage readback. Status remains snapshot-only. New effects persist intent
before execution, recovery reconciles an already-started effect under the same
run lock, and terminal completion rejects blocked, failed, incomplete or
resource-unobserved stages. The shared CLI renderer presents phase rows and
guidance from the same authoritative JSON result.

These are source and focused behavioral results only. Privileged enrollment,
service convergence, effective network/cgroup containment, live producers,
external trust, runtime promotion/recovery and QL-V remain deferred.

Rollback of this source continuation is a reviewed revert of the additive
source commits on the existing feature branch. Future trusted-bundle rollback
must preserve the independent policy, key pins, signer/C3/custody ledgers,
active transactions and historical evidence; it must not be implemented as a
filesystem reset or generic deletion.

## CAC residual continuation — current source boundary

The fixed containment path now has one source-owned producer and consumer:
`qualification_containment_observer.py` requests the constrained
`containment-probe` operation from the socket-activated
`qualification_containment_launcher.py`; the launcher accepts only the fixed
probe id, current QL-I/QTC digests and run id. It performs no caller-selected
command, executable, URL, destination or privileged operation. The probe reads
the current namespace, descendant process membership, cgroup controls,
resource limits, approved DNS/destination scope, redirect handler and
production-denial environment, and the observer binds those facts into the
existing signed QTC observation and `qli-egress-attestation/v1`. Structural
readback alone remains rejected by `verify_containment`.

The socket is root-owned and group-bound to the existing containment-observer
identity so the independent observer can make the fixed request. Readiness
checks the socket-activation state, endpoint custody, pinned service keys,
ledger accessibility and the existing C3 read-only protocol view. This is a
source and fixture boundary; actual namespace, cgroup, nftables, DNS and
network execution remains deferred.

The unprivileged Owner-review command is:

    task lite:dev:qualification:qtc:enrollment:review-package -- --output <unprivileged-review-directory>

It emits the exact bundle, manifest, dependency/interpreter/architecture
inventory, unsigned staging manifest, canonical approval template, digest
ledger, protected destinations, effects and rollback procedure. The fixed
review helper reopens every package file and bundled digest before preparing a
disposable review artifact; it never stages, creates an Owner key, changes
protected state or invokes `qli-enroll`. The package status is explicitly
`PREPARED FOR INDEPENDENT REVIEW — NOT AN AUTHORIZATION TO EXECUTE`.
