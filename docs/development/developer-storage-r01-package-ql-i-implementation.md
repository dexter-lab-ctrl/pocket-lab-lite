# Package QL-I — partial source checkpoint

**SOURCE IMPLEMENTED IN PART — INDEPENDENT QUALIFICATION NOT EXECUTED.**
This checkpoint is not a qualification result, grant, setup or live producer observation.

## Exact starting source and authority reconciliation

Starting feature be772bf4acb1f95c17acec02ccd1b57235f333b8,
tree c6a4db83d764150a4b1d86e43580c58488bd7f7c; main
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

## Actual source changes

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

The requested qualify, resume, setup, rotate and revoke commands are **not
implemented**. Publishing placeholder effectful tasks would misrepresent the
security boundary. No new privileged entry point, scheduler, runtime/UI change,
credential material, production grant or evidence database was introduced.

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
| QLI-G30 | DEFERRED_EXECUTION | Source only; all qualification deferred |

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


## Continuation after c26d2352 — current source disposition (supersedes prior checkpoint)

The historical ledger above describes the earlier source checkpoint. It is not the current inventory. The following continuation is source-authored and unexecuted; **QL-I remains incomplete**. All historical Q and Q-R dispositions remain unchanged.

| Workstream | New implementation source | Residual source boundary |
| --- | --- | --- |
| QL-I01 | Protected fixed host policy, exact candidate/baseline/artifact/trust pins, native WSL and namespace prerequisites, dedicated runtime-qualifier profile, persisted synthetic OPA grant and existing worker claim | Effective isolation/egress attestation, full negative regression coverage, independently reviewed authority semantics |
| QL-I02 | In-memory bootstrap, candidate API restart through existing controller, real worker handoff, native checkpoint, separately signed native activation, independent recovery key pin | Independently administered automatic promotion/recovery signer and automatic recovery reconciliation; exact runtime/lease behavior unqualified |
| QL-I03 | Real existing Q4-005 and Q4-006 dispatch with Enhanced case resource owner, durable draft and independent signature import | Separate reviewer live artifact/readback custody and automated signing; effective pip egress enforcement |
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
