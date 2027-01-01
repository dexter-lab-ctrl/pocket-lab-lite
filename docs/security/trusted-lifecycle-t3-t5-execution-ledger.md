# Trusted Lifecycle T3–T5 execution ledger

This is the bounded working ledger for the single-agent implementation and
qualification session. It records evidence observed in the current checkout;
an authored fixture, source inspection, or historical report is not a runtime
qualification result.

## Provenance at session start

| Item | Observed value | Status |
|---|---|---|
| Repository | `dexter-lab-ctrl/pocket-lab-lite` | VERIFIED |
| Base branch | `main` / `9bc53ce047c800be71cd76f1a37e79659af1ca4d` | VERIFIED |
| Feature branch | `feat/trusted-lifecycle-t3-t5` | VERIFIED |
| Starting feature HEAD | `a87a82cf619f390c5a22ac63e421416944b47165` | VERIFIED |
| PR | [#663](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/663), draft, open, mergeable | VERIFIED |
| Starting worktree | Clean before implementation | VERIFIED |
| Production activation | Disabled and not authorized by this session | VERIFIED boundary |
| Server Phone | Not yet accessed in this session | NOT RUN |

## Current requirement ledger

| Requirement | Current implementation | Remaining gap | Planned qualification | Status |
|---|---|---|---|---|
| SC-R01 coordinated activation | Offline rehearsal remains available; a separately gated live owner now binds backend, PWA, OPA, SQLite, runtime health and committed terminal evidence | Live owner has not yet been exercised against an isolated running stack; newer-write/recovery execution remains pending | Q2/Q5/Q6 | IMPLEMENTED — NOT YET VALIDATED |
| SC-R02 independent identity | Migration 0067, `lite_runtime_identity`, and runtime-reconciler publication bind artifact/source inventory, process owners, loaded OPA module/data, frontend generation and migration ledger | Physical/runtime proof and residual same-UID limitations remain | Q1/Q2/Q5/Q6 | IMPLEMENTED — NOT YET VALIDATED |
| SC-R03 startup/recovery | Read-only journal reconciliation plus separately authorized live recovery owner and PWA/OPA pointer restoration path | Restart and recovery execution remain pending | Q2/Q5/Q6 | IMPLEMENTED — NOT YET VALIDATED |
| SC-R04 capability execution | Migration 0068 and `lite_lifecycle_capability_activation` add review, activation, expiry/revocation, exact binding, owner claim and scheduler enforcement | End-to-end Owner/passkey activation and worker claim execution remain pending | Q3/Q5 | IMPLEMENTED — NOT YET VALIDATED |
| SC-R05 executable qualification | Focused backend/package/identity/recovery tests, live-owner gate fixtures, UI unit tests and mocked desktop/mobile task execute | Full Q0–Q9 registry, live integrated driver and physical evidence remain | Q0–Q9 | PARTIALLY IMPLEMENTED |
| SC-R06 System Manage | Prepared identity/convergence/capability/recovery states and explicit completed-vs-rehearsal presentation are exposed from backend data | Physical System UI, complete visual matrix and live state exercise remain | Q4/Q6 | IMPLEMENTED — NOT YET VALIDATED |
| SC-R07 runtime packaging | Versioned `runtime-install-v1` profile and dependency manifest are bound and tested with archive limits and exact source inventory | Published exact candidate package and ARM64/Termux install execution remain | Q0/Q2/Q6 | IMPLEMENTED — NOT YET VALIDATED |
| SC-R08 policy compatibility | Unchanged, backup-location restrictive, and fresh-system-evidence restrictive classes compare full decision envelopes; loaded module/data hashes are projected | Full qualification corpus and physical policy activation remain | Q1/Q5 | IMPLEMENTED — NOT YET VALIDATED |

## SC1–SC7 source-closure matrix

| Requirement | Current source behavior and owner | Evidence / failure boundary | Status |
|---|---|---|---|
| SC1 T3 policy lifecycle | `lite_policy_candidate_differential`, OPA policy, `lite_policy_runtime_evidence`; compatibility remains registered and fail-closed | Exact differential result, loaded module/data identity, unknown semantics denied | IMPLEMENTED — NOT YET VALIDATED |
| SC2 trusted candidate/package | Release trust child and `runtime-install-v1` package profile bind source, manifest, dependencies and inventories | Archive bounds, path/special-file/credential exclusions and digest mismatch rejection | IMPLEMENTED — NOT YET VALIDATED |
| SC3 coordinated runtime | `coordinated_runtime_promotion` delegates to existing native/runtime owners under explicit qualification gate | Durable journal, SQLite checkpoint, PWA/OPA owner calls, health observations and committed terminal state | IMPLEMENTED — NOT YET VALIDATED |
| SC4 capability authority | `lite_lifecycle_capability_activation` and scheduler owner enforce exact capability/binding/claim | Candidate review cannot execute; missing identity, revocation, epoch or policy mismatch denies | IMPLEMENTED — NOT YET VALIDATED |
| SC5 recovery | Native journal reconciliation plus coordinated live recovery owner | Separate recovery signature, checkpoint digest, writer quiescence and newer-write denial | IMPLEMENTED — NOT YET VALIDATED |
| SC6 System Manage | `TrustedLifecyclePanel` renders prepared identity, capability, promotion, convergence and recovery distinctions | Mocked desktop/mobile interaction evidence; physical evidence not yet run | IMPLEMENTED — NOT YET VALIDATED |
| SC7 evidence/docs | This ledger and source handover preserve claim authority and category separation | Canonical generation intentionally deferred until device qualification | PARTIALLY IMPLEMENTED |

## Executed evidence

| Evidence | Result | Candidate | Notes |
|---|---|---|---|
| Focused lifecycle backend/package/promotion tests | 77 passed, 1 failed | `a87a82cf619f390c5a22ac63e421416944b47165` | Failure: replay assertion received `current backend pointer differs` before consumed-authority check. |
| Focused lifecycle after source closure edits | 158 passed, 1 warning | Working tree after `a87a82c` | Policy, candidate review, runtime identity, promotion, coordinated-owner gate, package and reconciler suites. |
| `task lite:lifecycle:qualification` | PASS: 21 backend, 81 package, 14 Vitest, 10 mocked Playwright | Current working tree | Mocked desktop/mobile only; no live/device claim. |
| `task lite:lifecycle:regression` | PASS: 56, 1 warning | Current working tree | Native release, process isolation, migrations, restore reconciliation and OPA readiness. |
| `npm run build` | PASS | Current working tree | Vite production build; existing chunk-size warning retained. |
| `opa check security/policies/opa/pocketlab` | PASS | Current working tree | Static OPA syntax/strict check. |
| PR CI `isolated-devpc-qualification` | PASS | PR merge SHA `b141f79779e567139a8c01e85496dc4ee19b4609` | CI merge ref, not feature-branch runtime proof. |
| PR CI `ui-performance-qualification` | PASS | PR merge SHA `b141f79779e567139a8c01e85496dc4ee19b4609` | Broad runner result; not System-only physical evidence. |
| PR CI `quick-and-docs` | FAIL | PR merge SHA `b141f79779e567139a8c01e85496dc4ee19b4609` | Docs check reports 19 undocumented reason codes. |
| Server Phone qualification | NOT RUN | — | Must consume a committed exact candidate and be restored to remote `main`. |
| DEV-PC isolated runtime | NOT RUN | — | Must consume a committed exact candidate; existing Photo Backup lane is runtime infrastructure evidence, not T3–T5 live cutover proof. |
| Server Phone qualification | NOT RUN | — | Must consume a committed exact candidate and be restored to remote `main`. |
| Windows Android CDP/System-only qualification | NOT RUN | — | Must use standard-user preflight and exact frontend/backend identity checks. |
| Canonical docs generation | DEFERRED | — | Run only after Q0–Q6 and final candidate freeze. |

## Session rules

- All source changes originate in this DEV-PC checkout.
- No subagents are used.
- No merge, release, production activation, or production deployment is
  authorized.
- Physical evidence is kept separate from source, mocked, CI, and offline
  rehearsal evidence.

## Final execution update — 2026-11-27

This section is the active disposition for the current candidate and
supersedes the earlier `NOT RUN` entries above. Historical entries are kept to
preserve provenance.

### Candidate and source closure

| Item | Evidence | Status |
|---|---|---|
| Starting main | `9bc53ce047c800be71cd76f1a37e79659af1ca4d` | VERIFIED |
| Starting feature head | `a87a82cf619f390c5a22ac63e421416944b47165` | VERIFIED |
| Code-bearing candidate | `1c9ee06818fb396e56ccd86ecfd99bab85c32a4d` | VERIFIED |
| Physical Android candidate | `1c9ee06818fb396e56ccd86ecfd99bab85c32a4d` | VERIFIED |
| Canonical documentation input | Current checkout at the code-bearing candidate plus generated-doc fixes | VERIFIED |
| Production activation/release/merge | Not performed or authorized | VERIFIED boundary |

SC-R01 through SC-R08 source paths are present and covered by focused tests,
but “implemented” is not promoted to “live production qualified.” The live
coordinated owner remains explicitly gated to an isolated qualification
environment and was not exercised against the ordinary Server Phone runtime.

| Requirement | Current closure evidence | Remaining limitation | Status |
|---|---|---|---|
| SC-R01 coordinated activation | `coordinated_runtime_promotion.py` binds candidate, grant, checkpoint, migration, PWA/OPA owners, health observations and terminal evidence; focused promotion and isolated runtime checks pass | Actual live multi-process cutover and recovery owner execution were not run | IMPLEMENTED — NOT YET VALIDATED |
| SC-R02 independent identity | Migration 0067, `lite_runtime_identity`, reconciler publication, process/source inventory and physical exact frontend markers | Ordinary installed backend identity was not changed; same-UID observation limits remain documented | IMPLEMENTED — NOT YET VALIDATED |
| SC-R03 startup/recovery | Journal bounds, interruption dispositions, explicit recovery authority, checkpoint/newer-write fences and focused recovery tests | Physical live restart/recovery was not run | IMPLEMENTED — NOT YET VALIDATED |
| SC-R04 capability activation | Migration 0068, review/activation/revoke/claim APIs, exact scope/owner/epoch/policy fencing and scheduler admission | No production capability was activated; real human Owner/passkey execution remains outside this run | IMPLEMENTED — NOT YET VALIDATED |
| SC-R05 executable qualification | Repository-owned lifecycle tasks, focused fixtures, isolated runtime runner and System-only Android runner executed | Full original detailed Q0–Q9 inventory was not recoverable; live coordinated fault matrix remains incomplete | PARTIALLY IMPLEMENTED |
| SC-R06 System Manage | Prepared backend state fields, truthful completed/rehearsal/recovery UI, mocked desktop/mobile, Storybook, accessibility and safe physical System interactions | Physical UI used an isolated candidate fixture, not a live production projection; full desktop/mobile visual matrix is not independently published | IMPLEMENTED — NOT YET VALIDATED |
| SC-R07 runtime packaging | Versioned `runtime-install-v1`, dependency profile, deterministic archive bounds/exclusions and package tests | No production release was published or installed; ARM64 install execution remains unvalidated | IMPLEMENTED — NOT YET VALIDATED |
| SC-R08 policy compatibility | Full-envelope differential comparison, registered restrictive classes, adversarial corpus and loaded module/data identity projection | Unknown semantic changes remain blocked; no production policy activation was performed | IMPLEMENTED — NOT YET VALIDATED |

### DEV-PC qualification

The exact-toolchain `task lite:check` completed successfully after selecting
the repository-required JDK 17.0.20.1 from the existing local cache. The
executed gate included: protected tool versions; Python and shell checks; 134
runtime tests; 171 backend tests; 652 Vitest tests in 103 files; OpenAPI and
contract checks; Storybook build with 20 representative renders; 52 mocked E2E
tests with 10 documented skips; accessibility; 74 documentation-browser
tests; redaction; Allure evidence generation; strict canonical documentation;
and the final repository evidence checks. Redocly reported 100 pre-existing
warnings while exiting successfully; they were not suppressed or relabeled.

Additional executed results:

- `task lite:lifecycle:qualification`: 21 backend, 81 package, 14 Vitest and
  10 mocked Playwright checks passed.
- `task lite:lifecycle:regression`: 56 checks passed.
- Focused promotion, release-execution and coordinated-owner tests: 36 passed.
- Isolated runtime candidate manifest `324e811a3a6744d4921f56d6`: PASS for
  candidate-bound FastAPI, worker, node-agent, supervisor, NATS/JetStream,
  synthetic auth/enrollment, SQLite, recovery and cleanup. This is isolated
  candidate evidence, not production runtime proof.
- `task lite:docs:generate`: PASS after physical qualification.
- `task lite:docs:check`: PASS with generated contracts, platform catalogs,
  runtime redaction, parity, knowledge, enterprise, architecture, SchemaSpy,
  diagrams, backend docs tests and strict MkDocs validation.

### Physical Android evidence

The sanitized evidence is committed under
`docs/security/evidence/trusted-lifecycle-t3-t5/1c9ee06818fb/`. The exact
qualifier output is `android-system-qualification.json`, run
`6712a817662a263ea9cfa4a9`, with three repetitions across nine System
interactions and 13 safe Trusted Lifecycle UI interactions. Candidate
manifest, page response and page meta source markers all matched the exact
candidate. The backend was an isolated candidate UI fixture and
`live_backend_summary` was false; this distinction is material.

The physical SQLite fixture advanced schema 42 to 69 with migrations 43–69,
`integrity_check=ok`, `quick_check=ok`, zero foreign-key errors, an empty
repeat application and no production database mutation. Qualification-owned
processes and temporary material were removed, and the synthetic session was
revoked.

The Android performance collector executed all three repetitions, but the
underlying performance contract did not pass: zero of nine interactions met
the absolute target or hard gate, with eight `MIXED`, one
`PLATFORM_DOMINATED`, zero `APP_INCREMENTAL_COST`, and zero `INCONCLUSIVE`
classifications. This is recorded as execution PASS with retained
`TARGET MISS`/`GATE MISS` residuals, not as performance compliance. No
unrelated screen optimization was performed.

### Q0–Q9 status

| Phase | Actual result | Evidence and disposition |
|---|---|---|
| Q0 | PARTIAL | Exact candidate, isolated artifact, synthetic authority and cleanup were exercised; independent human passkey/trusted-time service proof was not run. |
| Q1 | PASS — isolated | Differential corpus, full decision envelopes, loaded isolated OPA identity and fail-closed cases passed; production policy activation was not run. |
| Q2 | PARTIAL | Package, migration, checkpoint, journal and isolated runtime evidence passed; live coordinated backend/PWA/OPA/SQLite cutover was not run. |
| Q3 | PASS — isolated | Candidate-consent versus activation, scope, claim, revoke/expiry and replay fences passed in source/fixture qualification; no production capability was activated. |
| Q4 | PARTIAL | Mocked desktop/mobile, Storybook, accessibility and safe physical System interactions passed; complete visual matrix and live prepared projection remain limited. |
| Q5 | PASS — isolated | DEV-PC isolated NATS/worker/agent/supervisor/auth/runtime checks passed; physical Server Phone live runtime integration was not exercised. |
| Q6 | RESIDUAL | Standard-user Android CDP and System-only UI execution passed; performance target/gate misses remain, and full ARM64 Termux runtime/resource qualification is not claimed. |
| Q7 | PASS | Canonical generation, documentation check and exact-toolchain repository gate passed. |
| Q8 | NOT RUN | Requires the final pushed documentation/evidence candidate; prior run `45972277059` failed only on the then-undocumented reason-code set and is superseded. |
| Q9 | NOT RUN | Final remote HEAD, CI, phone restoration and PR report remain to be recorded after the final push. |

Q0–Q6 therefore do not receive an undifferentiated overall PASS. The active
qualification disposition is **PARTIAL with explicit residuals**: source and
isolated validation are strong, while live coordinated cutover and absolute
physical performance compliance remain unproven or failed.

### Exact-head CI and restoration update

The first documentation/evidence push was
`60633ad80e92e6ef2d89fb561111bfb600e1fd33` and triggered workflow run
[45980122454](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45980122454).
Its isolated DEV-PC job passed. Two failures were diagnosed precisely:

- `quick-and-docs` failed because the newly tracked SchemaSpy files expanded
  the CI-generated Codebase Map to 10,043,106 bytes, exceeding the existing
  10,000,000-byte contract. The local pre-push check had used the map before
  those generated files were tracked.
- `ui-performance-qualification` failed before qualification because
  Playwright dependency installation ran `apt` and the hosted runner received
  HTTP 403 from `packages.microsoft.com`; no repository test or performance
  assertion ran. This is an external CI image/repository availability
  blocker, not a source result and not a reason to weaken the dependency gate.

The Codebase Map generator was corrected from a 112-character bounded search
tail to 104 characters and regenerated against the now-tracked 5,801-file
tree. The map is now 9,994,340 bytes; its 12 focused tests and the full
`task lite:docs:check` pass locally. The correction is documentation-only and
does not alter the code-bearing candidate or physical evidence.

The Server Phone restoration then completed without source or ordinary
database edits:

- branch `main`, checkout and remote `main` both
  `9bc53ce047c800be71cd76f1a37e79659af1ca4d`, worktree status count `0`;
- guardian-led `task lite:runtime:resilience:phone:check` passed all topology,
  health, convergence, NATS, remote-access and recovery checks;
- after stabilization, all ten observed PM2 services were online with zero
  restarts in the snapshot; Caddy `/health`, `/ready` and
  `/api/lite/catalog` returned HTTP 200;
- the prepared runtime projection reported `state=stable`, `stable=true`,
  `summary=System running normally`, all services ready, remote access ready,
  and no runtime reason codes. The separate prepared `/api/lite/status`
  projection remained `degraded` with an empty degraded reason and two
  unknown device-summary rows; this pre-existing projection state is retained
  rather than relabeled as healthy.

Q8 is therefore `GATE MISS / EXTERNAL BLOCKER` for the first pushed SHA and
must be re-inspected on the corrected exact head. Q9 is `PARTIAL`: the phone
restoration is verified, while final corrected-head CI and PR presentation
remain pending.

### Corrected exact-head CI diagnosis and OpenAPI promotion — 2026-11-27

The corrected documentation head `39b5e9911e4e2ce30adf1e7fcc0787a0b7de71f2`
was inspected in [workflow 45988547157](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45988547157):

- [isolated-devpc-qualification](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45988547157/job/140470238651): PASS;
- [ui-performance-qualification](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45988547157/job/140470238016): PASS;
- [quick-and-docs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45988547157/job/140470238396): GATE MISS in `tests/parity/test_api_contract_fences.py::test_openapi_baseline_promotion_is_explicit_and_hash_matched`.

The failure was a real explicit-promotion drift: the generated T3–T5 OpenAPI
contract had SHA-256 `582181f99288a3870935f77fa0289bf1a5cd6b91f63d92a8fc03f617ef6a6cf3`,
while the promoted baseline remained at `836ffc0f09712aede0ff821c8f18e47c6da3a03acd3e1bf2f2d05061045266e2`.
The required promotion was applied on DEV-PC: the baseline now exactly matches
the generated contract, the manifest records the old hash as `previous_sha256`,
the new hash as `promoted_sha256`, the exact `1c9ee068…` source revision, and
the T3–T5 rationale. `oasdiff` produced an empty breaking-change report;
`tests/parity/test_api_contract_fences.py` passed 16 tests and
`task lite:api:breaking-changes` passed. Canonical generation was rerun.

This corrective promotion is source/contract work and must be committed and
rechecked at a new exact head. Until that run completes, Q8 remains
`GATE MISS / CORRECTIVE PUSH PENDING` and Q9 remains `PARTIAL`.

### Final exact-head CI recheck — 2026-11-27

The promoted contract candidate
`9810349c455d50567692f6ce8ba326f377673dfe` was inspected in [workflow
45993578648](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45993578648):

- [isolated-devpc-qualification](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45993578648/job/140487253190): PASS;
- [quick-and-docs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45993578648/job/140487253700): PASS;
- [ui-performance-qualification](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45993578648/job/140487253672): GATE MISS.

The UI job executed its complete performance contract: component tests and
build checks passed, while the existing broad mocked matrix retained one
failure in the Apps Manage interaction and one flaky Catalog sample (54
passed). The observed violations were `p95_frame_ms` at 33.3 ms, maximum
frame interval 33.4 ms, and gate smooth-frame ratio approximately 0.915–0.918.
The physical PR #663 qualification remains System-only; no System interaction
was omitted or threshold changed. The current failure is retained as a
renderer-sensitive broad-matrix `GATE MISS` outside the T3–T5 System-only
optimization scope, supported by the preceding exact-head UI pass and the
absence of runtime/performance-source changes in this contract-only commit.

Q8 is therefore `GATE MISS / PERFORMANCE RESIDUAL`, not PASS. Q9 remains
`PARTIAL`: exact-head source/documentation reconciliation and phone restoration
are verified, but the mandatory CI performance gate and live production
cutover/recovery proof remain unresolved. No threshold, assertion, or unrelated
screen was weakened to obtain a green result.

### Final documentation/evidence head and exact-head CI — 2026-11-27

The final documentation/evidence head at the time of this record is
`471d28c376f70259a60d0494e5be9f923a1429d7`. It contains no runtime-bearing
source change after the physically qualified candidate
`1c9ee06818fb396e56ccd86ecfd99bab85c32a4d`; the contract promotion and
documentation/evidence changes were checked for source-inventory equivalence.

The exact-head workflow
[45997861790](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45997861790)
for that head completed all required jobs successfully:

- [isolated-devpc-qualification](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45997861790/job/140501689508): PASS;
- [ui-performance-qualification](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45997861790/job/140501689880): PASS;
- [quick-and-docs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/45997861790/job/140501690062): PASS.

This rerun is CI evidence for the exact `471d28c…` head. It does not erase the
prior `45993578648` broad-matrix renderer-sensitive performance residual, and
it does not turn the physical System-only `TARGET MISS`/`GATE MISS` results
into compliance. No performance threshold, attribution rule, or assertion was
changed. Q8 is therefore `PASS` for exact-head CI, while Q9 remains `PARTIAL`
because live coordinated cutover/recovery and production activation were not
performed, and the physical performance residual remains disclosed.

### Consolidated T0–T5 qualification ledger — 2026-11-27

This section supersedes stale active dispositions above for the current PR
presentation. Historical entries remain preserved for provenance. It records
the consolidated work packages from the user-provided T0–T5 qualification
contract without treating source inspection or an offline rehearsal as live
runtime proof.

| Package | Original scope / owner | Existing evidence | Missing or limiting evidence | Status |
|---|---|---|---|---|
| C01 | TL-T0-006 / SC-R02; runtime reconciler, FastAPI identity projection, OPA observation | `lite_runtime_identity`, migration 0067, reconciler publication, isolated runtime and fail-closed identity fixtures | Ordinary installed backend artifact/process identity and same-UID observation limits are not independently established on the physical runtime | VALIDATED — ISOLATED |
| C02 | TL-T2 / SC-R01; human Owner WebAuthn and exact authority | Synthetic Owner boundary and rejection paths retained; no human ceremony or candidate-specific secure HTTPS ceremony was performed | Requires explicit human intervention and backend-confirmed human Owner state | BLOCKED |
| C03 | TL-T1 / trusted-time; independent signed-time owner | Signed nonce, pin, timestamp, monotonic RTT, expiry, replay and source-revision fixtures passed | No independently keyed disposable HTTPS service was exercised end to end; no production trust material provisioned | PARTIAL |
| C04 | TL-T1-003..005 / SC-R01, SC-R07; release/package owner | `runtime-install-v1` declaration, deterministic exact-commit archive, inventory, bounds, tamper and provenance fixtures passed | No real release publication or ARM64/Termux install was performed | VALIDATED — ISOLATED |
| C05 | SC-R01; coordinated promotion, native owner, release worker, PWA, OPA and SQLite | Default-disabled live-owner code path, offline rehearsal, focused controller tests and isolated runtime services | Actual multi-process backend/PWA/OPA/SQLite cutover and independently observed convergence were not run | NOT RUN — LIVE CUTOVER |
| C06 | PR #661 recovery / SC-R03; journal, supervisor and recovery owners | Bounded reconciliation, interruption dispositions, checkpoint and newer-write fences are covered by source and isolated fixtures | Live fault injection at cutover boundaries, restart ownership and separately authorized recovery were not run | NOT RUN — LIVE RECOVERY |
| C07 | SC-R04; registered capability owners and scheduler | Review-versus-activation, exact scope, owner, epoch, policy, lease, claim, expiry, revoke and replay fixtures passed | No production capability activation; broad T6 domains remain out of scope | VALIDATED — ISOLATED |
| C08 | SC-R07 / physical ARM64 and Termux; package/runtime owners | Server Phone consumer-only restoration and normal resilience checks passed; no source or ordinary DB mutation | Full exact-package install, ARM64 dependency closure, resource, battery and thermal matrix not run | PARTIAL |
| C09 | SC-R06; System Manage and prepared API projections | Desktop/mobile mocked UI, Storybook, accessibility and safe physical System interactions passed | Physical UI used an isolated fixture; actual candidate backend projections were not exercised | PARTIAL |
| C10 | PR #588/#589 / physical System performance | Three repetitions across nine System interactions; 0 absolute-target passes, 0 hard-gate passes, 8 MIXED, 1 PLATFORM_DOMINATED | Retained target/gate residual; no attributable PR #663 application regression established | RESIDUAL |
| C11 | SC-R05/SC7 / final regression, docs, CI and PR readiness | Existing focused suites, canonical docs/gates, phone restoration, and exact-head workflow 46002533515 passed | Consolidated live/human/device gates remain open; PR remains draft | PARTIAL |

#### Consolidated provenance

- Main/base: `9bc53ce047c800be71cd76f1a37e79659af1ca4d`.
- Starting feature reference: `a87a82cf619f390c5a22ac63e421416944b47165`.
- Physically qualified code-bearing candidate:
  `1c9ee06818fb396e56ccd86ecfd99bab85c32a4d`.
- Current documentation/evidence candidate at the time of this ledger:
  `e6e24fbb6876261fb0d251bbc7be75693acd5d25`.
- Exact-head workflow for the current candidate:
  [46002533515](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/46002533515);
  isolated DEV-PC, UI-performance and quick/docs jobs all passed.
- Server Phone was restored to remote `main` at the main SHA, with normal
  runtime resilience verified; no raw device serial is retained here.
- Production release, production activation, merge and auto-merge remain
  disabled and unauthorized.

#### Q0–Q9 consolidated disposition

| Phase | Disposition | Reason |
|---|---|---|
| Q0 | PARTIAL | Exact candidate, isolation and synthetic authority passed; human WebAuthn and independent trusted-time service were not run. |
| Q1 | PASS — ISOLATED | Policy differential, loaded isolated OPA identity and fail-closed cases passed. |
| Q2 | PARTIAL | Package, migration, journal and isolated runtime passed; live cutover was not run. |
| Q3 | PASS — ISOLATED | Capability consent/activation and claim fencing passed in isolated fixtures. |
| Q4 | PARTIAL | Mocked and safe physical System UI passed; live backend-projected visual evidence is incomplete. |
| Q5 | PASS — ISOLATED | Disposable FastAPI/worker/agent/supervisor/NATS/security checks passed. |
| Q6 | RESIDUAL | System-only Android execution completed; performance target/gate misses and full ARM64/resource coverage remain. |
| Q7 | PASS | Previously executed canonical generation, docs check and repository gate passed; no new generation is claimed for this incomplete consolidated run. |
| Q8 | PASS — CURRENT RECORDED HEAD | Workflow 46002533515 passed all required jobs for `e6e24fbb…`. |
| Q9 | PARTIAL | Evidence, PR presentation and phone restoration are recorded; mandatory live/human/device closures remain open. |

The consolidated session must not be marked merge-ready until C02, C03,
C05, C06, C08 and C09 are either executed successfully or explicitly
resolved by a separately authorized decision. The retained C10 performance
misses remain visible and are not relabeled as compliance.

### Consolidated qualification continuation — 2026-11-27, candidate `526df4643fd016afeab13c731342b222ca2f3b81`

This continuation started from the clean PR #663 head `f363b1f3c2f1de29e08ccb14e2a4148047e5f2bc` and added only a bounded trusted-time integration qualification asset plus task wiring. It did not alter production activation fences, release publication, ordinary device state, or the physical performance contract.

| Evidence item | Result | Exact evidence / limitation |
|---|---|---|
| Focused coordinator, promotion, identity, reconciler and trusted-time suites | PASS | 47 tests passed before the continuation change. |
| Disposable HTTPS signed-time client/server integration | PASS — ISOLATED | `tests/backend/test_lite_release_trusted_time_integration.py`; real loopback TLS, ephemeral independent Ed25519 signer, nonce-bound response, pinned key and boot-time RTT receipt. |
| T3–T5 package task after wiring | PASS — DEV-PC | `task lite:lifecycle:t3-t5-package`; 106 passed, 1 existing Starlette/httpx deprecation warning. |
| Trusted Lifecycle backend task | PASS — DEV-PC | `task lite:lifecycle:backend`; 21 passed, 1 existing Starlette/httpx deprecation warning. |
| Server Phone ordinary runtime baseline | PASS — READ ONLY | `main` and remote main `9bc53ce047c800be71cd76f1a37e79659af1ca4d`, clean worktree, ARM64, normal PM2 topology, FastAPI/OPA health, SQLite integrity `ok`. |
| Server Phone resilience check | PASS — READ ONLY | `task lite:runtime:resilience:phone:check`; guardian, PM2 ownership, service versions, runtime projections, NATS, remote access and PhotoPrism checks passed. |
| Repository Android read-only preflight | BLOCKED | The existing two-host lane reported the Server Phone baseline but could not establish its separately authorized private secondary transport; no candidate launch or production mutation was attempted. |
| Windows Android CDP preflight | PASS — PREREQUISITE ONLY | Standard-user PowerShell confirmed Chrome Protocol 1.3 on localhost; ADB showed two authorized transports for the same physical device and the existing `9222` forward. The open target was a new tab, not Pocket Lab Lite. No UAC elevation was used. |
| C02 human Owner WebAuthn | BLOCKED | No candidate-specific isolated HTTPS relying-party topology was available. Windows and phone Tailscale status did not expose a verified configured HTTPS FQDN; no human ceremony was requested, no credential was handled, and no main-runtime authentication was represented as candidate evidence. |
| C03 independent trusted-time service | VALIDATED — ISOLATED | The disposable HTTPS service proves the execution-relevant client/server path. Production trusted-time service provisioning remains deferred. |
| C05 live coordinated cutover | NOT RUN — LIVE OWNER PREREQUISITE | The live adapter remains default-disabled and requires an actual contained PM2/Caddy/OPA/NATS owner stack. The DEV-PC environment has no `pm2`, Caddy or `nats-server` binary, and the phone’s ordinary stack was not used as a candidate. Offline rehearsal remains explicitly non-live. |
| C06 live startup/recovery | NOT RUN — LIVE OWNER PREREQUISITE | No live cutover was run, so no live interruption/restart/recovery claim is made. Existing isolated journal, checkpoint and newer-write fixtures remain valid. |
| C08 ARM64 package/resource qualification | PARTIAL | Physical ordinary-runtime preservation and resilience passed; exact runtime-install package installation, candidate cutover, battery/thermal and full resource matrix remain unvalidated. |
| C09 backend-projected physical System UI | PARTIAL | Existing fixture-backed physical System evidence is retained; no new actual candidate backend projection was exercised. |
| C10 performance disposition | RESIDUAL | Existing nine-interaction, three-repetition System evidence remains 0/9 absolute-target passes, 0/9 hard-gate passes, 8 MIXED, 1 PLATFORM_DOMINATED, 0 APP_INCREMENTAL_COST. Thresholds and attribution rules were unchanged. |

The new source-bearing candidate is `526df4643fd016afeab13c731342b222ca2f3b81`; prior physical evidence for `1c9ee06818fb396e56ccd86ecfd99bab85c32a4d` is not transferred to this runtime-bearing candidate. Exact-head CI for `526df464…` must be inspected after GitHub completes. C02, C05, C06, C08 and C09 remain unresolved qualification gates; this continuation does not make PR #663 merge-ready.

### Final exact-head continuation closure — 2026-11-27

The documentation/evidence commit is `591fe340b00e8e1e5d1bfa4eac82572f165099b1`, and it is the current remote PR #663 head. Exact-head workflow [46056738239](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/46056738239) passed all required jobs: isolated DEV-PC qualification, UI performance qualification, and quick-and-docs. The quick-and-docs job also passed current-head contract/docs generation and check, quick Lite/Storybook, mocked integration/documentation browser, redaction, and evidence steps.

This is a documentation/evidence-only continuation after `526df464…`; it does not change runtime-bearing source, migrations, production activation fences, or the physical candidate identity. The previously physically exercised `1c9ee068…` evidence therefore remains historical and is not transferred to `591fe340…`.

The final read-only Server Phone resilience check passed with the ordinary phone on clean `main` at `9bc53ce047c800be71cd76f1a37e79659af1ca4d`. C02 remains `BLOCKED`; C05 and C06 remain `NOT RUN` for live cutover/recovery; C08 and C09 remain `PARTIAL`; C10 remains the retained performance `RESIDUAL`. Local final-stage `task lite:docs:generate`, `task lite:docs:check`, and `task lite:check` were intentionally not rerun while those mandatory live/device gates remain unresolved; their current-head CI coverage is recorded separately above.

The PR description was rewritten at the current head with evidence-bound status badges, technology logos, Mermaid architecture, C01–C11 and Q0–Q9 matrices, exact provenance, residual performance results, restoration state, and explicit no-merge/no-release/no-production-activation boundaries. PR #663 remains open and draft.

### Qualification infrastructure enablement and exact isolated runtime — 2026-11-28

This continuation began from remote feature head `5a3041e3c7ece80904488a050d83baf2127144af` and base/main `9bc53ce047c800be71cd76f1a37e79659af1ca4d`. The current source-bearing candidate is `3d88dff920c4bd434188ca745d212f155eb6959b`, pushed to the existing PR branch. No prior physical candidate evidence is transferred to this SHA.

#### Source changes and defects resolved

- Added the repository-owned exact-SHA disposable coordinated-runtime qualification driver and Taskfile entry point.
- Added a run-owned PM2 compatibility shim with finite service allowlisting, process markers, policy/spec projection, memory observation and cleanup.
- Isolated NATS, Caddy, OPA, FastAPI, worker, supervisor, reconciler, PWA, SQLite, PM2, temporary and lock paths under one disposable root.
- Corrected the qualification lane to bind `POCKETLAB_NATS_PORT` to its dynamic NATS listener; the prior lane incorrectly made the supervisor probe production port 4222.
- Corrected the qualification lane to expose the run-owned `POCKETLAB_START_DASHBOARD_LOCK` to Python supervisors; the prior lane could race startup PM2 definition publication.
- Corrected the qualification reconciler cadence to 20 seconds so the existing 15-second minimum stable-observation contract can produce two consecutive observations. No runtime threshold was weakened.
- Added regression coverage for all three isolation corrections and the PM2/runtime projection.

#### Exact candidate evidence

The sanitized report is [`coordinated-runtime-preflight.json`](evidence/trusted-lifecycle-t3-t5/3d88dff920c4bd434188ca745d212f155eb6959b/coordinated-runtime-preflight.json).

| Evidence | Result |
|---|---|
| Exact source archive, runtime package and migration inventory | PASS; source `3d88dff9`, artifact `6b0e4d8b…`, payload `161ea8dce…`, schema 69, 342 entries |
| PWA installation and exact source binding | PASS; generation `lite-2026.11.28.663`, artifact `3bf992ae…` |
| OPA baseline and loaded module/data identity | PASS; revision `plr-f6ae06aac321d63dbea96d9547b18137` |
| Independent FastAPI/worker/core/reconciler/process identity | PASS; all nine run-owned services online and marked |
| SQLite schema and migration ledger | PASS; schema 69 and ledger digest recorded |
| Runtime contract | PASS; `converged=true`, `execution_eligible=true`, two stable observations |
| Coordinated cutover | BLOCKED; `human_owner_authorization_required`, not attempted |
| Recovery and physical Android | NOT RUN; cutover not authorized / driver is DEV-PC-only |
| Disposable cleanup | PASS; run-owned services stopped and root removed |

#### Current consolidated disposition

| Package | Current result |
|---|---|
| C01 independent runtime identity | VALIDATED — ISOLATED; complete physical installed identity remains open |
| C02 human Owner WebAuthn | BLOCKED; no verified candidate-bound HTTPS/RP topology was available |
| C03 independent trusted time | VALIDATED — ISOLATED; production service remains deferred |
| C04 authenticated runtime package | VALIDATED — ISOLATED; physical ARM64 install remains open |
| C05 coordinated backend/PWA/OPA/SQLite cutover | BLOCKED before authorization; baseline/convergence preflight passed, cutover was not attempted |
| C06 startup reconciliation/recovery/newer-write protection | NOT RUN for live fault/recovery path |
| C07 capability activation and owner enforcement | VALIDATED — ISOLATED |
| C08 ARM64/Termux/resource qualification | PARTIAL; main-runtime read-only baseline only |
| C09 backend-projected System UI | PARTIAL; mocked/fixture evidence only for this candidate |
| C10 performance | RESIDUAL; existing 0/9 target and 0/9 hard-gate passes remain truthful |
| C11 finalization | PARTIAL; focused regression passed, canonical docs and broad final gate remain deferred |

#### Current DEV-PC result ledger

- `task lite:lifecycle:backend`: PASS, 21 tests.
- `task lite:lifecycle:t3-t5-package`: PASS, 107 tests.
- `task lite:lifecycle:ui`: PASS, 14 tests.
- `task lite:lifecycle:mocked`: PASS, 10 tests across mocked desktop/mobile.
- `task lite:lifecycle:regression`: PASS, 56 tests.
- New runtime identity/qualification regression set: PASS, 62 tests before the final cadence correction and 61 targeted tests after it.
- `git diff --check` and Python compilation: PASS.
- The first aggregate qualification invocation stopped before UI because the shell lacked Node 24 npm on `PATH`; the established Node 24 path was then used and the UI/browser tasks passed. No source toolchain change was made.

Canonical `task lite:docs:generate`, `task lite:docs:check`, and `task lite:check` remain intentionally deferred until the blocked human, physical and live-cutover prerequisites are resolved. The Server Phone remains on restored main; no candidate was installed or mutated there. Production release, activation, merge and auto-merge remain disabled.

## Final executable qualification continuation — 2026-12-01

This section supersedes earlier active dispositions for the latest attempt while
preserving historical provenance. It does not convert fixture evidence into
live projection evidence, and it does not claim recovery from a terminal
promotion journal.

### Exact identities and retained evidence

| Item | Exact identity / evidence | Status |
|---|---|---|
| Base/main | `9bc53ce047c800be71cd76f1a37e79659af1ca4d` | VERIFIED |
| Live isolated cutover candidate | `4f5ec5e9a4384caea9ab8a18a3b90988200d4e60` | VERIFIED |
| Physical Android UI/performance candidate | `7e1eb438682e65d3dddb1208e40502f2c62f69f6` | VERIFIED |
| Final qualification-controller candidate | `2ee5faeaf143fcc5cbeac619526d180afbfafc1d` | VERIFIED |
| Evidence bundle | [`2ee5faeaf`](evidence/trusted-lifecycle-t3-t5/2ee5faeaf/README.md) | VERIFIED |
| Production activation/release/merge | Disabled and not authorized | VERIFIED boundary |

The final controller commit changes qualification orchestration and tests only;
the runtime-bearing source used for the live cutover is unchanged by that
correction. The Android candidate changes only the candidate-server test
fixture and its regression test.

### Executed continuation results

| Work package | Executed evidence | Disposition |
|---|---|---|
| Release trust | Real isolated release-worker verification, exact artifact/source/provenance binding and tamper/freshness fixtures | VALIDATED — ISOLATED |
| Trusted time | Independently keyed signed HTTPS challenge receipt observed by the isolated runtime | VALIDATED — ISOLATED |
| Human Owner and purpose-bound preparation | Candidate-bound Android Chrome passkey ceremony completed; backend-confirmed evidence bound to `lifecycle.release.prepare` | VALIDATED — ISOLATED |
| Coordinated cutover | Native owner transitioned baseline schema 63 to candidate schema 69 and committed backend/PWA/OPA/SQLite generation | PASS — LIVE ISOLATED |
| Independent convergence | FastAPI, worker, supervisor, reconciler, installed artifact, source inventory, OPA, frontend and SQLite identities agreed on `backend-4f5ec5e9a438-e914a76b18e2`; three consecutive healthy observations | PASS — LIVE ISOLATED |
| Recovery | Retained journal was already `committed`; recovery owner returned `already_terminal`; no interruption/recovery scenario ran | NOT RUN |
| Newer-write preservation | No deliberate post-checkpoint committed-write scenario ran | NOT RUN |
| Android System UI | Standard-user CDP, ARM64 staging/migration/startup and 13 safe System interactions passed; `live_backend_summary=false` | VALIDATED — PHYSICAL FIXTURE |
| Android performance | Three repetitions, nine System interactions; 0/9 absolute target, 0/9 hard gate, 8 `MIXED`, 1 `PLATFORM_DOMINATED`, 0 `APP_INCREMENTAL_COST` | RESIDUAL |
| Server Phone restoration | `task lite:runtime:resilience:phone:check` passed; phone remained clean `main` at remote main | PASS — READ ONLY |

The live cutover evidence is [`live-coordinated-cutover.json`](evidence/trusted-lifecycle-t3-t5/2ee5faeaf/live-coordinated-cutover.json); trust, trusted-time, policy, Owner and promotion-journal evidence are in the same bundle. The physical UI JSON is not claimed as actual backend-projected lifecycle-state evidence.

### Qualification-controller correction

The controller previously accepted a native `already_terminal` response as a
successful recovery. It now preserves the cutover result, records recovery as
`NOT_RUN` with `reason_code=already_terminal`, marks the overall qualification
incomplete, and returns the blocked exit code. The focused controller suite
passed 33 tests after the change. Cleanup is operational evidence only and
cannot mask a missing recovery result.

### Current C01–C11 disposition

| Package | Current result | Remaining boundary |
|---|---|---|
| C01 independent runtime identity | VALIDATED — ISOLATED / LIVE | Physical installed identity and same-UID observation limits remain |
| C02 human Owner WebAuthn | VALIDATED — ISOLATED | No production authority or production credential was used |
| C03 independent trusted time | VALIDATED — ISOLATED | Production trusted-time provisioning remains deferred |
| C04 authenticated runtime package | VALIDATED — ISOLATED / LIVE | No production release publication |
| C05 coordinated cutover | PASS — LIVE ISOLATED | Ordinary production activation remains disabled |
| C06 reconciliation/recovery | PARTIAL | Interruption, startup reconciliation, authorized recovery and newer-write protection remain unexecuted |
| C07 capability enforcement | VALIDATED — ISOLATED | T6 domain capabilities remain out of scope |
| C08 ARM64/Termux | PARTIAL | Physical staging/migration/startup passed; native full cutover/recovery/resource matrix remains open |
| C09 backend-projected System UI | PARTIAL | Physical lane used an isolated UI fixture, not live prepared lifecycle projections |
| C10 performance | RESIDUAL | Existing thresholds and attribution remain unchanged; target/gate misses retained |
| C11 finalization | IN PROGRESS | Final docs generation, repository gate and exact-head CI are pending |

### Q0–Q9 disposition

| Phase | Disposition | Evidence boundary |
|---|---|---|
| Q0 | PASS — ISOLATED | Exact candidate, package, independent trust/time, human Owner and authority inputs were bound; production roots remain deferred |
| Q1 | PASS — ISOLATED | Policy reconciliation and loaded policy identity passed in the candidate runtime |
| Q2 | PARTIAL | Live package/migration/cutover passed; live interruption/recovery/newer-write evidence is missing |
| Q3 | VALIDATED — ISOLATED | Capability source/claim/revoke/expiry/replay fixtures and lifecycle preparation authority passed; broad T6 execution is out of scope |
| Q4 | PARTIAL | Mocked coverage and physical fixture interactions passed; live backend-projected physical states remain open |
| Q5 | PASS — LIVE ISOLATED | Independent runtime identities and actual isolated coordinated convergence passed |
| Q6 | RESIDUAL | Physical ARM64/UI execution passed within scope; performance target/gate misses and full native recovery remain |
| Q7 | PENDING | Canonical generation and final repository gates are next |
| Q8 | PENDING | Exact-head GitHub Actions must be inspected after the final push |
| Q9 | PENDING | Final evidence reconciliation, PR presentation and merge-readiness decision remain |

The active overall disposition remains **PARTIAL / NOT MERGE-READY** until the
mandatory recovery/newer-write and live backend-projected UI boundaries are
executed with evidence or separately accepted by authorized reviewers. No
production activation, release, merge or auto-merge occurred.

### Final repository gate and exact-head continuation — 2026-12-01

| Final item | Result |
|---|---|
| Canonical generation | PASS — `task lite:docs:generate` |
| Documentation check | PASS — `task lite:docs:check`; Codebase Map `9,958,912` bytes |
| Broad local repository gate | BLOCKED — protected JDK expected `17.0.20.1`, observed `17.0.21.1`; no guard bypass |
| Server Phone restoration | PASS — clean `main` at remote main; resilience check passed |
| Exact-head CI | IN PROGRESS for `0598683e3ce37107ba471b281ef652688601f5aa` |
| Overall PR disposition | PARTIAL / NOT MERGE-READY |

The broad local gate stopped at the protected environment-version check; this
is an environment prerequisite, not a repository assertion failure. The
remaining substantive qualification gaps are unchanged: live interruption,
startup reconciliation, separately authorized recovery, newer-write
preservation, and live backend-projected physical System UI. Production
activation remains disabled and T6/T7 remain out of scope.

### Latest exact-candidate physical continuation — 2026-12-03

| Requirement/package | Current evidence | Status |
|---|---|---|
| SC-R02 / C01 independent runtime identity | Physical run-owned API/worker identity and declared isolated SQLite evidence passed; installed same-UID identity limitations remain | VALIDATED — PHYSICAL, SCOPED |
| SC-R07 / C04 runtime package | Exact current SHA package verified on ARM64/Termux; artifact digest, bounds, migrations and cleanup recorded | VALIDATED — PHYSICAL |
| SC-R01 / C05 coordinated activation | Prior native live cutover passed for exact candidate 33074dde; current source delta does not touch live promotion owner | PASS — LIVE ISOLATED, PRIOR EXACT CANDIDATE |
| SC-R03 / C06 recovery | No new interruption or recovery execution; terminal committed journal is not recovery evidence | PARTIAL / NOT RUN |
| SC-R06 / C09 System Manage | Current physical Android lane passed 13 safe interactions, exact identity checks, screenshots and no unsafe writes; fixture-backed backend mode | VALIDATED — PHYSICAL UI FIXTURE |
| SC-R05 / C11 executable qualification | Focused backend regression 23/23, physical package/API/UI entry points executed; broad final gates remain pending | PARTIALLY VALIDATED |
| C08 ARM64/Termux | Package, migration, integrity, resource observations and cleanup passed; native full cutover/recovery matrix remains open | PARTIAL |
| C10 performance | Existing System-only thresholds and attribution remain unchanged; historical 0/9 target and 0/9 hard-gate result retained | RESIDUAL |
| Q6 | Physical Android package/API/UI evidence passed within declared scope; two-host lane is blocked without a secondary device | PARTIAL |
| Q7 | Final canonical generation and repository gates are the next controlled phase | PENDING |
| Q8 | Exact-head CI is intentionally not monitored in this continuation per operator instruction | NOT RUN |
| Q9 | Final evidence reconciliation, restoration and PR presentation remain | IN PROGRESS |

Evidence locations:
- .pocketlab-dev/final-physical-evidence/pr663-backend-runtime-promotion-76cd5e4d.json
- .pocketlab-dev/final-physical-evidence/pr657-system-health-android-76cd5e4dc829.json
- .pocketlab-dev/final-physical-evidence/pr657-system-health-android-ui-76cd5e4dc829/pr657-system-health-android-ui-final-76cd5e4dc829.json
- .pocketlab-dev/trusted-lifecycle-t0-t5-qualification-engineering-transcript-2026-12-01.md

The app-update notice was not accepted. The shared close-X implementation was
already present in LiteServiceWorkerUpdateNotice and its tests; no production
or qualification update was applied.

### Final local repository gate — 2026-12-03

The final `task lite:check` completed with the exact repository-compatible JDK
at `/home/dj/.cache/pocketlab-java/jdk-exact-17.0.20.1`. The protected tool
version check was not bypassed. The readiness matrix reported 20 passed and 0
failed; `task lite:docs:check`, generated documentation checks, backend,
frontend, Storybook, mocked browser, accessibility, redaction and runtime
resilience checks all passed. The Codebase Map projection was 9,980,453 bytes
under the unchanged 10,000,000-byte limit, and `git diff --check` passed.

Exact-head CI was intentionally not monitored in this continuation, so no
new CI result is claimed here. The final source disposition remains
`PARTIAL / NOT MERGE-READY`: the current candidate still requires live
interruption/startup reconciliation, separately authorized recovery,
newer-write preservation and live backend-projected physical System UI
evidence. Production activation, release publication, merge and auto-merge
remain disabled.

### Workstream 2 T0–T5 qualification and residual closure — 2027-01-01

This section records the bounded Workstream 2 execution requested for the
current repository state. Earlier sections are historical and remain
unchanged. Source, fixture, mocked UI, isolated-runtime, physical and hosted
CI evidence are not interchangeable.

#### Candidate and authority boundary

| Item | Observed value | Status |
|---|---|---|
| Repository | `dexter-lab-ctrl/pocket-lab-lite` | VERIFIED |
| Base/current source candidate at qualification start | `f1c8eeec5425ec5290d2f1f97e00743ab9eea24f` | VERIFIED |
| Candidate tree | `6d96ecbcd150792dc0616e4bd2af8b8910687294` | VERIFIED |
| Branch | `feat/trusted-lifecycle-t0-t5-qualification-closure` | VERIFIED |
| Starting worktree | Clean native WSL2 checkout | VERIFIED |
| Workstream 1 baseline | PR #686 is included at the candidate | VERIFIED |
| Production, release, signing, publication, installation, activation and merge | Not performed or authorized | VERIFIED boundary |
| Physical ARM64/Termux and live System UI | No precise Owner approval or contained device lane available | BLOCKED / DEFERRED |

The execution used one sequential primary agent and preserved existing
qualification processes, retained Workstream 1 evidence and developer
storage. No credentials, trust roots, normal Server Phone runtime, NAS,
production PM2 state or destructive cleanup were touched.

#### Executed evidence

| Lane or check | Result | Evidence boundary |
|---|---|---|
| `task lite:lifecycle:backend` | `21 passed, 1 warning` | Backend contract/fixture evidence; not live lifecycle proof |
| `task lite:lifecycle:t3-t5-package` | `141 passed, 1 warning`; supported `trust` receipt `2d421c35446833e08c860bb3` | Exact candidate/tree, isolated Dev-PC package/time/policy/runtime source qualification |
| `task lite:lifecycle:regression` | `60 passed, 1 warning`; supported `migration` receipt `d6b5b67e5905f9c63d36dd38` | Exact candidate/tree, migration/restore/OPA/native-release regression |
| Trusted Lifecycle component tests | `17 passed` | Frontend component evidence only |
| Mocked desktop/mobile Playwright lane | `12 passed` after retrying with a short owned temporary path | Mocked UI only; no live backend or physical claim |
| Coordinated runtime/controller source and fixture tests | `101 passed` | Source/fixture contract evidence; not C05 or C06 execution evidence |
| Exact candidate coordinated-runtime preflight | `BLOCKED` before cutover; `cutover=NOT_RUN` | `caddy binary is unavailable`; no cutover or recovery was attempted |
| M10 readiness readback | `NOT READY — INCOMPLETE/BLOCKED`; `1/19` mandatory verified; `17` missing, `7` deferred, `3` not assessed, `1` partial | Hosted CI, Owner, runtime and full-lane obligations remain distinct |

Both supported receipts are `assurance-lane-receipt/v1`, clean and stable,
with `execution_authorization=false`, zero failed/blocked cases and their
candidate and tree bound to the values above. They do not establish Owner
approval, production signing, activation, hosted CI or physical-runtime
qualification.

#### C01–C11 disposition for this campaign

| Gate | Current disposition | Residual or boundary |
|---|---|---|
| C01 | VALIDATED — ISOLATED/SOURCE-SCOPED | Exact source identity and isolated contract checks are present; live multi-process identity evidence is not claimed. |
| C02 | BLOCKED — OWNER ACTION REQUIRED | No fresh purpose-bound human WebAuthn/Owner evidence was performed. |
| C03 | VALIDATED — ISOLATED | Trusted-time and lifecycle source/fixture checks passed; independent Owner/runtime acceptance remains open. |
| C04 | VALIDATED — ISOLATED | Package, migration and provenance-related checks passed; no release artifact publication or independent release-owner acceptance occurred. |
| C05 | BLOCKED — PRE-CUTOVER | The exact native preflight stopped because Caddy was unavailable; `cutover=NOT_RUN`. No fixture or source result is promoted to live cutover evidence. |
| C06 | NOT RUN / OPEN | No actual interruption, durable reconciliation, recovery and newer-write execution was performed. |
| C07 | VALIDATED — ISOLATED | Policy/capability allow/deny, expiry, revocation and replay source/fixture checks passed; no production capability activation occurred. |
| C08 | BLOCKED — PRECISE OWNER APPROVAL REQUIRED | ARM64/Termux and the required physical/two-host lane were not authorized or available. |
| C09 | BLOCKED — PRECISE OWNER APPROVAL REQUIRED | No live backend-projected System UI readback was performed; mocked UI remains separate. |
| C10 | DEFERRED / BLOCKED | Matched physical performance and attribution were not run; no optimization or threshold relaxation was performed. |
| C11 | PARTIAL / OPEN | This ledger and local receipts are recorded; final generated-doc checks, exact-head hosted CI and independent Owner review remain. |

The preflight harness failed closed and retained its qualification-owned root
because cleanup custody was unresolved (`root_removed=false`,
`p4_root_disposition=shutdown-unresolved`). No run-owned processes remained
after the blocked preflight. The retained scratch/evidence is not a reason to
claim cleanup or physical storage reclamation.

#### Final disposition and handover

**PARTIAL / NOT READY — OWNER REVIEW REQUIRED.** The candidate demonstrates
strong current source, isolated package/migration/regression and mocked UI
evidence, but the mandatory trusted lifecycle closure is not complete. C05
and C06 remain unproven, C02/C08/C09/C10 require separate Owner/device
authority, hosted exact-head CI is still absent, and release/signing/
publication/installation/activation plus T6/T7, P6 and P7 remain out of
scope. The next authorized step is an Owner-reviewed contained runtime/device
qualification with Caddy and the required independent evidence, followed by
exact-head CI reconciliation. No merge or release is authorized by this
section.

#### Workstream 2 final CI and readiness reconciliation — 2027-01-01

The preceding Workstream 2 section was written before the final local
repository-gate and authenticated hosted-CI readbacks. This additive
reconciliation preserves that historical checkpoint and records the later
dispositions without transferring evidence between source identities.

| Finalization item | Observed result | Status / boundary |
|---|---|---|
| Canonical documentation generation and checks | `task lite:docs:generate`, `task lite:docs:assurance:check`, `task lite:docs:codebase-map:check` and `task lite:docs:check` passed; strict MkDocs and the documentation backend checks passed | VERIFIED — current branch checkpoint |
| Broad local `task lite:check` | Stopped at the protected Java prerequisite: expected `17.0.20.1`, observed `17.0.21.1` | FAILED — environment/toolchain; no guard bypass |
| Authenticated hosted run `53115942756` | All three required job conclusions were `success` | VERIFIED — job conclusions only |
| `isolated-devpc-qualification` | Exact candidate checkout; job `164480192878`; lane artifact `18391554995` | VERIFIED — exact candidate hosted evidence |
| `quick-and-docs` | Artifact `18392931688`; lane bundle `stable=false` | INCOMPATIBLE — `CI_ARTIFACT_INVALID` |
| `ui-performance-qualification` | Artifact `18391204924`; PR integration commit `59680e3b64a423c6bb424cdd3f810c089ce3809e`, same candidate tree | INCOMPATIBLE for exact candidate — `CI_CHECKOUT_MISMATCH`; retained as integration evidence |
| M10 qualification readback | `NOT READY — FAILED`; `15/19` mandatory obligations verified | VERIFIED disposition; exact CI and local full-lane residuals remain |

The hosted workflow's PR-integration behavior is deliberate and covered by
the current CI contract tests. The two integration results are not promoted
to exact-candidate proof. The exact candidate/tree, local receipt IDs and
current M10 export are maintained in the draft PR and private campaign
report; any later documentation-only commit requires the same exact-head
rebinding and does not inherit the prior receipt set.

#### Superseding C01–C11 disposition at this checkpoint

| Gate | Disposition | Required next action |
|---|---|---|
| C01 | VALIDATED — ISOLATED / SOURCE-SCOPED | Owner-reviewed contained runtime identity execution if live multi-process proof is required |
| C02 | BLOCKED — OWNER ACTION REQUIRED | Fresh purpose-bound genuine human Owner WebAuthn evidence |
| C03 | VALIDATED — ISOLATED | Bind independent trusted-time acceptance to an eligible runtime execution |
| C04 | VALIDATED — ISOLATED | No release artifact publication or release-owner acceptance was performed |
| C05 | BLOCKED — PRE-CUTOVER | Provide the required Caddy prerequisite and execute the native coordinated cutover |
| C06 | NOT RUN / OPEN | Execute durable interruption, startup reconciliation, separately authorized recovery and newer-write safety |
| C07 | VALIDATED — ISOLATED | No production capability activation; T6 remains out of scope |
| C08 | BLOCKED — PRECISE OWNER APPROVAL / DEVICE REQUIRED | Obtain bounded physical ARM64/Termux and required two-host approval/evidence |
| C09 | BLOCKED — PRECISE OWNER APPROVAL / DEVICE REQUIRED | Obtain live backend-projected System UI readback on the approved isolated target |
| C10 | DEFERRED / BLOCKED | Run the matched physical System-only performance contract; retain any hard misses |
| C11 | PARTIAL / OPEN | Draft PR is available; exact-head receipts must be bound to the final post-reconciliation candidate |

The final disposition remains **PARTIAL / NOT READY — OWNER REVIEW REQUIRED**.
The draft PR is not merge, release or activation evidence. Workstream 3,
signing, publication, installation, production activation, physical device
mutation, destructive cleanup, T6/T7, P6 and P7 remain outside this campaign.
