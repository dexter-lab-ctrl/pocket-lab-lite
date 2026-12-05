# Developer storage lifecycle: P1A, P2 and P3

**Historical P1A:** implemented and subsequently independently qualified within the recorded local and CI scope. [PR #664](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/664) was merged at `5da1bd2a63834cc72a81b881b06a9de5de7f04f1`; the qualified feature head was `1898fbef7aa143e221f8c79bf441103c5dae4b73` and [CI run 47435621108](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions/runs/47435621108) succeeded. This reconciles P1B-DOC-001 without retroactively changing the original implementation-only record or claiming physical/NAS/production qualification.

**P2:** report-only implementation with an independent continuation qualification executed on the Dev-PC. Focused Q0-Q6 evidence is recorded below; the final documentation, repository, and exact-head CI gates remain distinct from the historical implementation handover and from P7 production qualification. No merge, release, deployment, NAS operation, or lifecycle execution is authorized by this document.

## Why this exists

The P0/P0.5 investigation found two accumulation paths:

1. The release dry-run used a filesystem-wide archive of `.` and excluded
   only one release subdirectory. Local development state could therefore
   enter the source archive, and the optional SBOM scanned the same broad
   filesystem scope.
2. MkDocs and documentation Playwright runs shared a long-lived temporary
   namespace. Each run could leave generated site data, browser temporary
   files, and MkDocs transforms behind without a producer-owned completion
   record.

The historical P0/P0.5 reports and receipts remain the baseline evidence. They
record the validated NAS migration and local source removal, approximately
60.617 GB of Linux filesystem allocation recovered, and operator-reported
Windows VHDX reclamation. Those two storage measurements are not added
together. NAS server-side ACL verification remains outstanding, and the
Windows result is not byte-exact. P1A does not repeat or extend that cleanup.

## Release source-input contract

`scripts/dev/lite/release_source_package.py` is the canonical P1A packaging
helper.

- Selection begins with `git ls-files --cached`; arbitrary untracked files are
  never included.
- Selected bytes come from the current working tree, so modified tracked
  files remain visible to a supported dirty dry-run. The provenance record
  records the `HEAD` commit/tree identity and whether the worktree was clean,
  tracked-dirty, untracked-only, or both.
- Deleted tracked files are omitted as part of the current worktree view, but
  required source members fail closed if absent.
- `.git`, `.pocketlab-dev`, virtual environments, dependency directories,
  generated site/build/report namespaces, qualification/runtime scratch, and
  known private credential/configuration names are explicitly forbidden by
  path. This is path policy, not a broad extension filter; tracked schemas,
  fixtures, canonical evidence, and documentation remain eligible.
- Symlinks, Git submodules, special files, nested mounts, parent-link escapes,
  absolute paths, traversal paths, and hard/symbolic links in output archives
  are rejected. The source archive contract emits regular files and
  directories only.
- The source archive and its compact provenance are validated before atomic
  publication. Partial files are private to the current invocation and are
  removed only by that invocation. Existing release directories are not
  deleted or replaced.

The dry-run keeps the existing artifact names and boundaries:

- `pocketlab-source-<version>.tar.gz` plus
  `pocketlab-source-provenance.json` are the source set;
- runtime, bootstrap, and optional IaC archives are selected from their
  explicit tracked roots;
- PWA archives and `dist.zip` remain separate PWA artifacts;
- `checksums.txt`, optional signing, release identity, and existing bootstrap
  and runtime naming remain unchanged;
- the optional SBOM is scoped to the validated source archive rather than
  `dir:.`.

The protected coordinated source ZIP in the release workflow continues to use
its registered Git profile. The same validator now checks its ZIP members,
approved profile roots, traversal safety, duplicate paths, forbidden local
state, and special-file metadata before attestation.

### Clean and dirty semantics

`clean` packages the tracked worktree corresponding to the recorded `HEAD`.
`dirty-tracked` packages current tracked bytes and records the `HEAD` as the
identity anchor; the archive is not represented as an immutable release.
`untracked-only` records that local untracked state existed but excludes it.
`dirty-tracked-and-untracked` does both. A user must commit and qualify the
resulting immutable source identity before publishing a release.

## Documentation scratch ownership

`npm run test:docs` now enters
`scripts/dev/lite/run-docs-tests.py`. The wrapper uses the existing
`dev-scratch.sh` contract and allocates a unique collision-checked
`playwright/docs-<short-token>/` root for each invocation. The full UUID run
identity remains in the manifest and persistent evidence paths; the shorter
scratch token keeps Chromium Unix socket paths within platform limits. The configured root
precedence is:

1. `POCKETLAB_DEV_TMPDIR`;
2. `TMPDIR`;
3. `TMP`;
4. `TEMP`;
5. the repository development scratch default.

The Android/Termux scratch contract is unchanged. P1A does not move active
work to NAS or make NAS availability a prerequisite.

Each run has a persistent, atomically written manifest under the local
validation evidence area. It contains only bounded metadata:

- schema and producer identity;
- run and creation/completion timestamps;
- repository/`HEAD` identity;
- exact owned scratch path and run identity;
- owner and owned subprocess PID/start identities;
- active lease state (empty for the current producer, retained as a future
  lifecycle boundary);
- disposable versus preserved artifact classes;
- server ownership and cleanup result.

It never records raw environment variables, credentials, request bodies, or
unbounded command output. MkDocs diagnostics are files in the persistent run
evidence path; the cleanup receipt is a small sanitized persistent record.

`playwright.docs.config.ts` preserves the existing desktop/mobile projects,
base URL, browser resolution, trace/screenshot/video retention, and
`reuseExistingServer: !process.env.CI` behavior. Managed runs publish HTML,
JUnit, screenshots and traces below the unique persistent evidence path
`docs-scratch/runs/<run-id>/reports/`; this removes the shared report-writer
race while keeping the validation evidence tree available to CI artifact
consumers. The web-server command is now `docs_mkdocs_server.py`, which:

- records the MkDocs process identity when the server is actually started;
- gives that invocation an isolated temporary MkDocs configuration whose
  generated site directory is inside the run root;
- keeps the existing server reusable when Playwright elects to reuse it;
- never claims or stops an externally supplied server; and
- preserves bounded MkDocs diagnostics under the same persistent run path.

The supported `npm run test:docs`, `task lite:test:docs`, and CI entry points
use the managed wrapper. A direct `npx playwright test --config
playwright.docs.config.ts` invocation is intentionally unmanaged: it receives
its own unique scratch/report/diagnostic namespace, does not finalize or
delete it, and must be treated as operator-owned evidence. It never stops an
existing documentation server. `POCKETLAB_SKIP_DOCS_WEB_SERVER=1` likewise
marks the server as external and only the current run's browser evidence is
owned by the wrapper.

The temporary MkDocs configuration uses guarded, line-structured replacements
for the four current configuration boundaries (`docs_dir`, `site_dir`,
`custom_dir`, and the release-inventory hook). Each boundary must occur once;
configuration drift fails closed rather than silently producing a site with
the wrong source or output directory.

Successful cleanup requires all of the following immediately before removal:

- current repository identity and source `HEAD` still match the manifest;
- the exact run directory is inside the configured `playwright` namespace;
- the run root is real, non-symlinked, same-device, and contains no nested
  mount or special-file escape;
- no tracked source path is inside it;
- every owned process is stopped and its PID/start identity remains
  revalidated; and
- no unresolved active lease remains; and
- the cleanup is for that exact manifest, not a shared namespace or age-based
  directory match.

If the test fails, MkDocs/browser startup fails, configuration fails, or the
run is interrupted, the original non-zero or signal-derived test status is
preserved and persistent diagnostics remain. An active or unresolvable owned process,
missing/corrupt manifest, PID mismatch, path traversal, symlink escape,
permission error, or interrupted cleanup retains the run for later lifecycle
review. Repeated finalization is idempotent for a terminal manifest. P1A does
not implement abandoned-root age garbage collection.

After the Playwright launcher exits, the managed wrapper makes one bounded
graceful `SIGTERM` attempt against each still-running, start-identity-verified
producer-owned process group. External or reused servers are never signalled;
PID reuse or any unresolved process identity protects the run root instead.

The existing mocked Playwright runner, its raw-HAR sanitization, Playwright
MCP output, transform caches, qualification roots, coordinated-runtime roots,
promoted evidence, and unknown scratch remain outside this producer's cleanup
scope.

Lifecycle manifests and receipts are bounded (64 KiB and 16 KiB respectively)
and contain no raw environment, credentials, request bodies or command output.
They are retained as producer evidence; long-term receipt retention and
abandoned-run retirement remain P2/P3 policy work.

## Regression entry points

The bounded synthetic suite is wired through:

```bash
task lite:dev:storage:regression
```

It covers the release selector and archive validator in
`tests/dev/test_release_source_package.py`, and documentation ownership,
concurrency, process identity, failure preservation, server reuse, traversal,
symlink/mount/permission protection, idempotence, receipts, overrides, and
NAS-independent operation in `tests/dev/test_docs_scratch_lifecycle.py`.

CI runs the same task in the existing Lite quality workflow. No full
repository archive, production MkDocs generation, release dry-run, or full
Playwright suite is required by these regressions.

## Rollback

To roll back P1A before merge, revert the P1A commits or restore the previous
release-dry-run and `test:docs` command contracts on a review branch. Do not
delete old release directories or shared Playwright roots as part of rollback.
Existing P1A manifests and retained failure roots are evidence; remove one
only after its exact producer ownership is re-established under a separately
authorized lifecycle policy.

## Historical P1A qualification handover

The following table preserves the original implementation-session dispositions. Later independent local and exact-head CI qualification superseded the original pending status within its actual scope (see the header); it does not establish every optional physical, runtime, NAS or release lane. The P2 qualification plan is below.

| Stage | Purpose and command | Expected result and storage/evidence boundary |
|---|---|---|
| A. Lightweight static checks | `python3 -m py_compile scripts/dev/lite/release_source_package.py scripts/dev/lite/docs_scratch_lifecycle.py scripts/dev/lite/docs_mkdocs_server.py scripts/dev/lite/run-docs-tests.py`<br>`bash -n scripts/dev/release-dry-run.sh scripts/dev/lite/dev-scratch.sh`<br>`git diff --check` | **UNVALIDATED**. Syntax and whitespace checks only; no release or site artifacts. Stop on any non-zero result and retain command output. |
| B. Synthetic release package | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_release_source_package.py` | **UNVALIDATED**. Synthetic tar/ZIP files are created below pytest temp space and removed by pytest. Retain the test report; stop on any failure. |
| C. Synthetic docs lifecycle | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_docs_scratch_lifecycle.py` | **UNVALIDATED**. Small isolated run roots only; failure roots are intentionally retained inside the test fixture and discarded with that fixture. Retain receipts for failed cases if the test harness exposes them. |
| D. Existing focused contracts | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_dev_scratch_policy.py tests/docs/test_enterprise_completion.py tests/docs/test_release_inventory_experience.py tests/backend/test_lite_development_documentation_platform.py` | **UNVALIDATED**. Static/source contract coverage; no full docs generation. Stop before broader gates if scratch or release contracts fail. |
| E. Controlled docs browser smoke | After checking available host storage: `task lite:test:docs` | **UNVALIDATED**. One per-run docs scratch root is disposable on success; reports, traces, screenshots, JUnit and failure roots are retained according to outcome. Stop on low capacity, startup failure, or unexpected external-server ownership. |
| F. Isolated packaging qualification | Run the synthetic release test again on the intended host, then invoke `release_source_package.py create` only against a newly created small Git fixture with an explicit output directory; do not run `task lite:release:dry-run`. | **UNVALIDATED**. The fixture archive must validate and the output directory must be removed after evidence capture. Stop if any path is outside the fixture or any partial artifact remains. |
| G. CI qualification | `gh pr checks <PR_NUMBER> --repo dexter-lab-ctrl/pocket-lab-lite --watch` | **UNVALIDATED**. CI owns its isolated runner artifacts. Retain the workflow URL and exact head SHA; do not interpret unrelated green jobs as P1A proof. |
| H. Later comprehensive qualification | Only with separate operator authorization: the repository's broader docs/release gates and any physical/runtime lanes. | **DEFERRED**. No full production docs build, release dry-run, security scan, Server Phone action, NAS write, or P2–P7 work is part of P1A implementation. |

## P2/P3 boundary and remaining limitations

P1A supplies producer identity, exact ownership, sanitized receipts, and
safe finalization primitives for future policy integration. It does not add a
general filesystem collector, retention timers, age-based abandoned-root
retirement, NAS archive provider, registry/database, frontend storage screen,
runtime API, NATS stream, PM2 service, or automatic historical-artifact
archival. Those belong to the separately scoped P2/P3 lifecycle work.

P0.5 NAS ACL verification, byte-exact Windows post-compaction accounting,
platform matrix qualification, and measured P1A storage savings remain
**UNVALIDATED** or **DEFERRED**. No P1A storage improvement is claimed.


## P2 — Declarative lifecycle policy

### Evidence and intent

P0/P0.5 established storage accumulation and migration boundaries. P1A added exact producer-owned cleanup and release source containment. P1B reconciled ownership, accounting, and infrastructure findings. The operator accepted the historical incident's evidence gap; that is not closure of the deferred NAS authorization or historical archive exposure findings. No historical archive content or private infrastructure observations are reproduced here.

P2.0 investigation `pocket-lab-lite-p2.0-20261205T102655Z-p2-0` at the merged P1A SHA independently established bounded positive Syft 1.50.0 and review ZIP results, but found two defects: **P2.0-SYFT-001 (medium)** and **P2.0-ZIP-001 (high)**. Both subphases failed their full contract despite their positive fixture results. P2.0C implements targeted corrections; only a later independent session can establish their qualification. P7 production readiness is not established.

### Corrected release contracts

```mermaid
flowchart TD
    A[Validated tracked-source archive and provenance] --> B[Exact archive SHA-256]
    B --> C[Syft file source into owned partial]
    C --> D{Execution, structure, coverage, identity}
    D -->|Accepted| E[No-clobber SBOM and association]
    D -->|Rejected| F[Explicit failed status; no qualified SBOM]
    B -->|Syft unavailable| G[Explicit skipped association]
    E --> H[Re-admit association and current checksums]
    G --> H
    I[Shared coordinated release profile] --> J[Publisher and CLI]
    I --> K[Signed runtime consumer]
    J --> L[Required member, boundary and declaration admission]
    K --> M[Existing trust and inventory decisions]
```

The helper `scripts/dev/lite/release_source_sbom.py` uses only `file:<archive>`, never broad directory scanning or extraction. It binds the source archive digest, commit/tree/dirty provenance, source profile, SPDX version, Syft creator version, SBOM digest and bounded coverage to a versioned association. Missing optional Syft produces a skipped record and no SBOM. An optional execution, parsing, SPDX, or coverage failure produces an explicit failed association, no qualified SBOM bytes, and permits the ordinary dry-run to continue; an explicitly required SBOM fails closed. Source/archive/provenance mutation, publication conflict, association-integrity, and checksum-admission failures remain fail-closed integrity errors. Output and association are individually atomically published, no-clobber, under an invocation lock. A pair without a valid association is not complete; the checksum step re-admits the association before selecting explicit current artifacts. No historical outputs are overwritten. A crashed run's claimed output directory requires owner review, not automatic deletion. The association is not a signature. Coverage is a bounded discovery policy, not full SPDX conformance or production completeness; P7 remains responsible for production evidence.

The dependency-free `lite_release_package_profile.py` supplies the authoritative required sets for legacy, review and install profiles and their size bounds. The coordinated CLI alias resolves to review. The install profile adds explicit dependency closure. CLI required-member additions cannot weaken the profile. ZIP validation checks containment, names, type, duplicates, CRC, admission bounds and install manifest before publication; the workflow additionally binds source filename, digest, source commit, tag and profile before attestation. Existing consumer signature/trust, migration and policy inventory and execution eligibility remain authoritative. Review is not install authorization. P7 still owns signed production end-to-end qualification.

### Producer authority and normalized facts (P2.1–P2.2)

```mermaid
flowchart LR
    A[Existing producer manifests and receipts] --> B[Bounded read-only adapters]
    C[Explicit sanitized facts] --> D[Strict facts contract]
    B --> D
    E[Versioned policy and producer registry] --> F[Pure advisory evaluator]
    D --> F
    G[Explicit reference and capacity observations] --> D
    F --> H[Protection, retention, tier, budget and reasons]
    H --> I[JSON or concise operator explanation]
    I -. no execution authority .-> J[P3 separate future authorization]
```

The source of truth is `contracts/dev-storage/producer-registry.json`. It records namespace ownership, supported producer schema versions, artifact classes, sensitivity and capability. Longest exact namespace wins; duplicate and ambiguous case rules fail closed. It recognizes managed docs, qualification controller, coordinated runtime, unmanaged browser tests, source packaging, production release, release evidence, security assurance, reusable tool caches, historical archives, and unknown producers. Recognition does not mean full metadata support.

| Producer | P2 observation scope |
|---|---|
| Managed documentation | v2 manifest and matching receipt; scratch, persistent run evidence, manifest and receipt separately |
| Qualification controller | v2 run manifest, phase, lease, cleanup, recovery and existence facts; PASS is not absence |
| Coordinated preflight | v1 report; aggregate where exact root cannot be established |
| Source packaging | Selected source provenance; historical/sensitive hold remains |
| Other registered producers | Explicit normalized facts or unknown/protected; further adapters and producer proof in P4 |

The evaluator never takes over producer cleanup. Observation selects at most 32 explicit repo-relative known metadata paths, checks local mount containment and no-follow file identity, limits metadata sizes, and reads only bounded JSON. It does not follow arbitrary manifest paths, recurse into directories, inspect databases, signal processes, enumerate NAS or discover the entire filesystem. Alternate scratch roots or unsupported schemas are protected/unknown. Actual reference completeness, process liveness, regeneration and allocation must be proven through appropriate observations; conservative adapters intentionally leave them unknown.

The facts schema separates producer identity, producer outcome, normalized and original lifecycle, existence, ownership, sensitivity, containment, measurement and references. An artifact ID is SHA-256 over canonical producer/run/path/type/source/schema/record-kind identity; path reuse is not identity reuse. Exact and aggregate records differ. Counts, apparent bytes and allocated bytes are independent typed fields. Unmeasured values are null with reason, never inferred from directory metadata. A confirmed absent root has zero additional reclaimable bytes; evidence still present is evaluated separately. Overlapping parent/child or shared allocation identities are not summed. Historical, partial and estimated measurements cannot masquerade as current complete allocation. No positive reclaimable-byte promise is emitted.

### Protection and references (P2.3)

Protection is deny-overrides, independent of age and pressure. All relevant reason codes are accumulated and sorted. Unknown producer/ownership, active or uncertain lease/process/group, unresolved shutdown or recovery, checkpoint, promoted evidence, release or consumer reference, pin, audit/investigation/exposure hold, incomplete references, sensitivity, unsupported/stale metadata, unqualified destination, unsafe filesystem, and aggregate records all prevent disposal candidacy. Unknown is not false. A pin review date never removes the pin. References include target identity, source identity, origin, observation time, confidence and review date; duplicate or dangling reference identities reject the input. No setting may disable mandatory protection or set execution authorization true.

Examples of reason families: `PRODUCER_UNKNOWN`, `OWNERSHIP_UNRESOLVED`, `ACTIVE_LEASE`, `PROCESS_IDENTITY_UNCERTAIN`, `RECOVERY_DEPENDENCY`, `CHECKPOINT_PRESENT`, `CONSUMER_REFERENCE_PRESENT`, `OPERATOR_PIN`, `HISTORICAL_EXPOSURE_HOLD`, `PATH_CONTAINMENT_UNCERTAIN`, `EVIDENCE_STALE`, `AGGREGATE_NOT_ACTIONABLE`, `ARTIFACT_ALREADY_ABSENT`, `RETENTION_REVIEW_DUE`. The evaluator source owns the complete current reason set. Decisions include missing evidence, evidence/reference IDs, operator approval requirement and explicit false execution authorization. A review candidate is not an apply plan.

### Retention and storage tiers (P2.4)

Review days are proposed defaults, not automatic expiration:

| Artifact class | Review rule |
|---|---|
| Successful managed scratch | Existing producer-owned cleanup, no new P2 retirement |
| Proven abandoned scratch | 3 days |
| Regenerable scratch | 7 days |
| Routine reports | 14 days |
| Failed diagnostics / reusable cache | 30 days each |
| Qualification environments | 90 days |
| Lifecycle metadata | 180 days |
| Interrupted, unmanaged, promoted, security, historical, recovery, unknown | Indefinite protection/owner review |

Use explicit authoritative retention anchors and an explicit evaluation timestamp. Missing or future anchors and stale observations cannot imply eligibility. Local working storage is for regenerable artifacts, protected local for evidence/recovery, optional NAS for future reviewed archive, restricted archive for sensitive material, and independent backup for irreplaceable evidence. Restricted and NAS destinations remain disabled; observed capability is separate from authorization. NAS may be unconfigured, unavailable, unvalidated, authorization-blocked, available but disabled, or future qualified capability, but P2's effective authorization is always blocked. No fallback to ordinary local SSD is authorized.

### Budgets and pressure (P2.5)

All sizes are integer bytes; display below uses GiB (2^30 bytes).

| Dimension | Default or behavior |
|---|---|
| Managed working budget | 32 GiB, high 90%, low 70% |
| Protected working set / persistent evidence | Separate accounting, excluded from managed eviction |
| Routine / large operation reserve | 8 / 16 GiB minimum, max(reserve, estimated peak) |
| Linux guest reserve | 128 GiB |
| Physical host thresholds | Preferred 100, watch 75, warning 50, emergency 32 GiB |
| NAS budget/reserve | Unconfigured; no capacity or fallback assumption |
| Inodes | Independently assess reliable free percentage; default floor 5% |

Host free space >=100 GiB healthy; 75–<100 watch; 50–<75 warning; 32–<50 high; <32 critical. Guest capacity never substitutes for physical host capacity. Unknown/stale measurements yield incomplete headroom. Accounting reports measured subtotal and completeness separately. Pressure is an advisory signal only, not admission enforcement or retirement permission.

### Deterministic policy and CLI (P2.6)

`contracts/dev-storage/` contains versioned registry, policy, facts and decision contracts. `scripts/dev/lite/dev_storage_policy.py` uses strict JSON Schema admission and semantic validation. Pure evaluation consumes explicit UTC/timezone-aware time and sorted facts and references; stable canonical digests bind policy and evaluation identities. Unsupported versions/fields, invalid enum/type/threshold, duplicate identities and unsafe paths fail closed. Policy override via `--policy` is bounded to supported fields; it cannot enable execution or NAS activation. The report includes pressure context and structured decision dimensions. The same substantive inputs yield the same decision; no network, implicit current time, filesystem mutations or live services are required. No P3 apply, archive, restore or inventory command exists.

The following fixed-time evaluation was executed during the independent continuation qualification and remains a reproducible example:

```bash
task lite:dev:storage:policy:validate
POCKETLAB_STORAGE_FACTS=tests/dev/fixtures/p2-storage-facts.json \
POCKETLAB_STORAGE_AT=2026-12-05T10:00:00Z \
task lite:dev:storage:policy:evaluate
```

```bash
.venv/bin/python scripts/dev/lite/dev_storage_policy.py evaluate \
  --facts tests/dev/fixtures/p2-storage-facts.json \
  --at 2026-12-05T10:00:00Z --format text
# Explain one actual emitted artifact ID using the same facts and time:
# POCKETLAB_STORAGE_ARTIFACT_ID=<ID> plus the above environment
# task lite:dev:storage:policy:explain
```

For later selected real metadata, use `observe --manifest <exact-repo-relative-manifest> --at <explicit-time>` with one or more approved paths, never an unbounded inventory. The report is stdout only; if saving it, the operator must use a protected, invocation-owned evidence directory. Unknown means investigate rather than clean. A configuration or schema error exits nonzero without permissive defaults.

### P2-Q — Historical handover and independent continuation

The implementation handover below is retained as historical context. It correctly recorded that its tests and checks were not executed in that earlier session. The continuation qualification was performed later by one primary agent with bounded resource use, existing writable local scratch, no NAS/phone/production build, and no historical cleanup. Do not treat the historical P1A run as P2 evidence.

| Gate | Later command / evidence |
|---|---|
| Q0 identity | `git status --short --branch`; `git rev-parse HEAD`; inspect draft PR, main base and exact committed diff |
| Q1 static | `python3 -m py_compile scripts/dev/lite/dev_storage_policy.py scripts/dev/lite/dev_storage_adapters.py scripts/dev/lite/release_source_package.py scripts/dev/lite/release_source_sbom.py pocket-lab-final-structure/runtime/api_fastapi/services/lite_release_package_profile.py pocket-lab-final-structure/runtime/api_fastapi/services/lite_release_package.py`; `bash -n scripts/dev/release-dry-run.sh`; `git diff --check origin/main...HEAD`; `task lite:dev:storage:policy:validate`; parse changed YAML/JSON with approved local toolchain |
| Q2 policy | `task lite:dev:storage:policy:regression`; expect exact reason codes and authorization false, not a candidate-derived action |
| Q3 existing | `task lite:dev:storage:regression`; focused `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_dev_scratch_policy.py tests/docs/test_enterprise_completion.py tests/docs/test_release_inventory_experience.py tests/backend/test_lite_development_documentation_platform.py`; include qualification-controller and existing coordinated consumer tests as appropriate |
| Q4A Syft | `task lite:dev:storage:release:syft`; then `POCKETLAB_P2_REAL_SYFT=<approved-existing-Syft-1.50.0-binary> task lite:dev:storage:release:syft:actual` after verifying tool provenance; no download in the task, no repository-wide scan |
| Q4B ZIP | `task lite:dev:storage:release:zip`; reproduce P2.0 exact-commit positive and twelve boundary-negative fixtures using small synthetic Git commits; confirm all required omissions and review/install admission, declaration/digest binding and consumer eligibility |
| Q5 observation | Run explicit selected `observe` examples against existing bounded manifests/receipts, capture sanitized results and compare producer evidence; no recursive inventory |
| Q6 deterministic accounting | Run fixture evaluation twice at identical time, compare canonical JSON, exercise physical/guest separation, stale and unmeasured values, overlap and holds |
| Q7 docs and CI | Inspect IA and generated codebase/documentation contracts; regenerate affected projections only in independently authorized qualification. Inspect actual focused CI runs; remediate confirmed failures without weakening gates |
| Q8 exact head | Commit justified corrections on the same branch, update existing draft PR, attach exact-head qualification evidence, recommend readiness separately. Do not merge under this handover |

The combined task is `task lite:dev:storage:p2:regression`. It is wired into existing Lite quality CI, distinct from real-tool and production release qualification. The new tests cover synthetic SBOM failures, association, exact member omission, ZIP unsafe members, policy decisions, references, measurements and read-only observation safety. The preexisting source contract assertion now points to the helper and its unchanged archive-scoped invocation rather than the unsafe inline redirect. No generated documentation or codebase-map projections have been fabricated; assess regeneration at Q7.

### Traceability, remaining limitations and rollback

| Requirement | Implementation or boundary |
|---|---|
| P2.0-SYFT-001 | Helper, dry-run publication and association; focused regressions; P7 deferred |
| P2.0-ZIP-001 | Shared profile and required sets, CLI, publisher workflow, consumer; bounded tests |
| P2.1–P2.2 | Registry, typed facts, stable identity and bounded adapters; unsupported coverage remains protected |
| P2.3–P2.4 | Reference observations and protection, retention and tiers |
| P2.5–P2.6 | Typed separate accounting, pressure, deterministic report-only evaluation |
| P2-Q | New fixture tests, Taskfile, existing CI integration and this handover |
| P1B-DOC-001 | Historical P1A status reconciliation above |
| P2-R01–P2-R10 | Prior reconciliation recommendation range retained for independent exact-ID reconciliation; substantive requirements addressed across the preceding sections, original numbered recommendation text not independently located |

P3 controlled archive/cleanup, P4 broader producer adapters/proof, P5 maintenance/enforcement, P6 conditional optimization and P7 production qualification remain outside P2. The NAS ACL and least-privilege findings and historical exposure questions remain operator-deferred; do not inspect archives or attempt remediation in P2. The runtime-tree changes are limited to the release profile/consumer contract; no UI, API storage endpoints, worker/supervisor, device, network or runtime service changes are required. No historical data migration, restart or NAS operation is needed. Revert the P2 commits on the feature branch or close its draft PR to roll back; keep historical artifacts, producer receipts and diagnostics intact. A failed or claimed dry-run directory is retained for owner review, not automatically cleared. Do not reset or clean a user's worktree.

**Disposition:** focused independent qualification is complete within the bounded Q0-Q6 scope; final Q7/Q8 evidence remains governed by the established generation, documentation-check, broad-gate, exact-head CI, and operator merge-decision records. No production release or merge is authorized.

## Independent P2 continuation qualification (2026-12-05)

This section records the bounded continuation execution separately from the
historical implementation handover above. The repository was synchronized on
`feat/dev-storage-p2-lifecycle-policy` at the initial implementation head
`d4164ad6e128b8541c1d53c35825887d13812eac`; `origin/main` was
`5da1bd2a63834cc72a81b881b06a9de5de7f04f1`. The local branch matched its
remote, the worktree had no unrelated changes, and PR #665 remained open,
draft, and unmerged.

The bounded resource baseline was 75,223,994,368 bytes free on the mounted
physical H: volume (70.06 GiB), 860,689,518,592 bytes free in the Linux WSL
filesystem, 64,847,352 free Linux inodes, and 6,814,093,312 bytes available
memory. Existing documentation and validation scratch was inspected only at
its known bounded paths; no complete `.pocketlab-dev` inventory was run.

### Focused gate results

| Gate | Result and evidence |
|---|---|
| Q0 | **PASS** — repository, PR, branch, eight-commit implementation baseline, current CI state, scope, and review gaps reconciled. |
| Q1 | **PASS** — required Python compilation, shell syntax, whitespace, policy validation, JSON Schema instances, and YAML parsing succeeded. |
| Q2 | **PASS** — `task lite:dev:storage:policy:regression`: 130 passed in 0.98s; execution authorization remained false. |
| Q3 | **PASS** — `task lite:dev:storage:regression`: 43 passed in 1.66s; additional P1A/docs/consumer compatibility set: 84 passed in 167.90s with one existing Starlette/httpx deprecation warning. |
| Q4A | **PASS within bounded scope** — synthetic Syft lane: 15 passed; approved Syft 1.50.0 actual lane: 2 passed, 38 deselected. The exact-commit fixture produced equal directory/archive coverage and 5 packages. Production SBOM generation and attestation remain P7. |
| Q4B | **PASS within bounded scope** — coordinated ZIP lane: 23 passed, 17 deselected; consumer suite: 17 passed with one existing deprecation warning. Exact-commit Git archive and the 13-case negative matrix were exercised; no live installation or production ZIP was performed. |
| Q5 | **PASS within stated scope** — 13 individually selected Dev-PC metadata rows were observed read-only. All decisions retained `execution_authorization=false`; protected and unknown evidence remained conservative. No cleanup, database access, signaling, NAS access, or Server Phone access occurred. |
| Q6 | **PASS** — fixed-time JSON, text, explanation, and repeated-equivalent evaluations preserved policy/artifact identities, reason ordering, result ordering, integer byte accounting, pressure separation, and protection precedence. |
| Q7 | **FINALIZATION GATE** — documentation/contracts and exact-head CI are qualified only by the final commands and evidence recorded in the continuation report. |
| Q8 | **FINAL RECONCILIATION** — merge recommendation remains separate from production qualification; no merge, release, or deployment is authorized. |

### Review finding and historical recommendation dispositions

| Finding | Disposition |
|---|---|
| P2-RV01 | **RESOLVED — VALIDATED** — optional Syft absence is skipped; optional execution, parsing, structure, and coverage failures are explicit failed associations that continue an ordinary dry-run without SBOM bytes; required SBOM failures remain closed. |
| P2-RV02 | **RESOLVED — VALIDATED** — publisher, CLI validator, and consumer use the registered profile; exact-commit ZIP fixtures cover required-member omissions, profile boundaries, metadata safety, CRC, case collisions, declarations, digests, and admission limits. |
| P2-RV03 | **RESOLVED — VALIDATED WITH P7 LIMITATION** — bounded publication, association, no-clobber, checksum re-admission, cleanup, stale-output, conflict, and concurrent-invocation behavior passed synthetic qualification; cryptographic production attestation remains outside scope. |
| P2-RV04 | **RESOLVED — SPECIFIC VERIFICATION LIMITATION** — selected actual documentation, qualification, and coordinated-runtime metadata was read conservatively; unsupported producers and full historical inventory remain protected for P4. |
| P2-RV05 | **RESOLVED — VALIDATED** — schemas, registry, adversarial facts/configuration, protection reasons, and side-effect absence preserve report-only behavior. |
| P2-RV06 | **RESOLVED — VALIDATED** — separate managed/protected/evidence accounting, integer reserve mathematics, pressure boundaries, guest/host separation, and unknown-measurement semantics passed. |
| P2-RV07 | **RESOLVED — VALIDATED** — the supplied P2-R01 through P2-R10 reconciliation is preserved below; operator deferrals and accepted historical evidence gaps are not represented as independent verification. |
| P2-RV08 | **RESOLVED — FINALIZATION EVIDENCE REQUIRED** — the source documentation was corrected before established generation; generated projections and strict repository gates are recorded separately after execution. |

| Historical item | Reconciled disposition |
|---|---|
| P2-R01 NAS Everyone ACL | **OPERATOR DEFERRED**; no remediation reopened. |
| P2-R02 NAS archive identity | **OPERATOR DEFERRED**; no remediation reopened. |
| P2-R03 possible historical archive exposure | **OPERATOR DEFERRED**; no archive inspection reopened. |
| P2-R04 Dev-PC incident attribution | **OPERATOR ACCEPTED — HISTORICAL EVIDENCE GAP**; not claimed conclusively ruled out. |
| P2-R05 removed scratch modeling | **P2 corrective modeling — VALIDATED** through typed absent/protected decisions. |
| P2-R06 count/byte semantics | **P2 typed measurement correction — VALIDATED**. |
| P2-R07 protected/unknown populations | **P2 protection — VALIDATED**; remaining producer instrumentation is P4. |
| P2-R08 budget/reserve refinement | **P2.5 — VALIDATED**. |
| P2-R09 stale P1A wording | **Documentation correction — VALIDATED** by this source update and final docs gates. |
| P2-R10 Syft and ZIP verification | **P2.0 executed; P2.0C — VALIDATED** within the bounded non-production scope above. |

The continuation evidence is report-only. It does not grant deletion,
archive, compression, transfer, restore, apply, admission, NAS, production,
or device authority. The final report retains exact commands, source identity,
limitations, and resource observations; this document does not convert the
historical P1A or P2.0 evidence into current production qualification.

## P2-QF — Redaction evidence boundary qualification (2026-12-05)

The final local P2 increment investigated two protected historical
`docs-scratch` Playwright trace assets that the original broad redaction scan
reported as `cookie`. Both files are regular files with the same SHA-256 as
the locked `playwright-core` 1.60.0 trace-viewer asset
`defaultSettingsView-D31xz8zv.js`; the match is a source expression shaped like
`cookie=x.value`, not an HTTP header or captured cookie value. This classifies
the specific match as verified third-party source code. It does **not** prove
that the entire historical trace is free of sensitive material, so the trace
roots remain protected and every other eligible text asset remains scanned.

The selected correction is a narrow provenance-aware rule in
`scripts/dev/lite/redaction_check.py`. It normalizes only that expression when
the complete file name, size, and digest match the locked dependency bytes.
There is no run-ID, directory-wide, filename-only, JavaScript-wide, or
`.pocketlab-dev` exclusion. A modified copy, misleading filename, unknown
provenance, adjacent credential, or any other secret-like match remains
fail-closed. Structured JSON/HAR header objects and browser-storage cookie
values are also scanned; only `[REDACTED]` is accepted as a redaction marker.
The same helper is used by the security-assurance publication path.

The current task continues to scan generated contracts, generated
documentation, fixtures, HAR/trace text and the retained validation tree in
one explicit gate. The verified classification is emitted as an informational
disposition rather than silently ignored. No historical artifact, manifest,
receipt, lease, process or producer lifecycle state is modified by this
qualification. P2-QF focused tests and the established redaction and
validation checks are the evidence for this correction; the final broad-gate
and exact-head CI dispositions remain recorded in the protected qualification
report.


## P3 — Developer Storage Lifecycle Manager

**PARTIAL IMPLEMENTATION DELIVERED — independent execution, qualification and remaining implementation pending.** Source authored on the P3 feature branch; no tests, compilation, schema checks, lifecycle operations or documentation generators were executed during implementation. The mutation lane is confined to freshly generated private synthetic qualification fixtures. Existing producer observations remain non-executable. This is not production qualification or historical artifact authorization.

### Authority and scope

P1A producers continue to own their lifecycle and cleanup. P2 is declarative policy, including mandatory protection, retention review, resource accounting and `execution_authorization=false`. P3 introduces a separate explicit operator approval and admission layer. P2 candidacy alone cannot authorize execution. Neither storage pressure nor age grants permission. P3 is Dev-PC tooling only; it adds no production API, frontend, broker, service, runtime or device dependency.

```mermaid
flowchart TD
    A[Registered producer metadata] --> B[Bounded inventory]
    B --> C[P2 advisory evaluation]
    C --> D[Exact immutable plan]
    D --> E{Independent producer authority}
    E -->|Incomplete| F[Blocked explanation]
    E -->|Synthetic fixture authority| G[Exact local approval]
    G --> H[Locked revalidation]
    H --> I[Journal before effects]
    I --> J[Archive / quarantine / retirement / restore]
    J --> K[Immutable receipt or recovery required]
```

The historical Dev-PC incident remains OPERATOR ACCEPTED — HISTORICAL EVIDENCE GAP. Deferred NAS server-side ACL/confidentiality/account and historical exposure investigations remain deferred, not disproven. No historical artifact is authorized for processing.

### Inventory and planning

`dev_storage_inventory.py` reuses P2 adapters for documentation manifests and receipts, qualification controller metadata, coordinated preflight reports, and source package provenance. Select exact metadata paths or the registered docs, qualification, coordinated or releases namespace. Default inventory is a bounded namespace summary, not a complete disk census. Maximum 32 selected metadata paths and 256 direct children per namespace. Unknown records are not turned into exact targets. Aggregate and absent records retain P2 meanings. Optional stat-only measurement of present exact documentation records uses a 1024-entry, depth-16, cooperative two-second budget; a blocking filesystem syscall is not forcibly interrupted. No raw media, database, JetStream or NAS content traversal. Symlinks, special files and mount boundaries prevent complete measurement. Overlap and shared hard-link allocation prevent complete/disjoint accounting. No physical savings are guaranteed.

`dev_storage_planning.py` creates a single-artifact canonical SHA-256 plan with a 30-minute expiry, observation and policy/registry/decision identities, source and destination fingerprints where available, action, estimates and reasons. The plan ID binds all substantive fields. Retain/review/reconcile are informational; archive/quarantine/retire/restore of historical producer artifacts remain blocked. A plan is not authorization. Multi-target batches are not implemented.

### Approval and execution

`dev_storage_execution.py` uses a fresh private synthetic workspace initialized exclusively by the qualification harness API. It does not import existing artifacts. Its producer writes a deterministic known payload, not arbitrary input bytes. This deliberately avoids claiming missing producer authority for documentation scratch, qualification environments, preflight reports, releases or historical artifacts. Those require P4 instrumentation and reference completeness. The actual Git repository root is not a qualification workspace.

`dev_storage_receipts.py` stores restrictive local approval envelopes using a private local authentication key and exact plan digest, approval ID, expiry, action and intent. The operator invokes approve with `authorize:ACTION:PLAN_ID` and apply with the exact plan and approval ID. A generic confirmation flag is insufficient. Local same-UID trust is not cryptographic nonrepudiation; a hostile account with access to the key and workspace is outside this model.

The private domain lock is acquired with a bounded one-second wait. Destination locks are acquired for publication. No stale timestamp-based lock deletion. Source identity, expected content, current producer evidence, policy and registry digests, P2 eligibility, expiry, path and destination identity are re-observed. Private fixture authority is not a replacement for a real producer's lock/lease protocol. Failure prevents admission; the operation journal precedes side effects.

`dev_storage_fs.py` uses no-follow fd-relative opens, mount identity checks, private ownership, bounded reads, Git-index protection, and Linux no-clobber rename semantics. Unsupported platforms/filesystems fail closed. The implementation targets Linux/WSL and does not assert ARM64 or WSL2 behavioral qualification until independently exercised.

### Archive, optional NAS boundary, quarantine and retirement

`dev_storage_archive.py` accepts an explicitly configured private external local root via `POCKETLAB_DEV_ARCHIVE_ROOT` or `--archive-root`. It rejects overlapping workspace and destination roots, binds mount/device/inode identity, checks immediate local capacity and inode floor, and does not add guest and physical free capacity. Physical-host capacity remains independently unqualified.

The current executor is intentionally limited to one generated regular file, `payload.txt`. It streams a bounded gzip USTAR archive (64 MiB content cap) to an invocation-owned partial bundle, associates a manifest with plan/run/source/member/archive digests, verifies strict expected membership and content, flushes and publishes via no-clobber rename, then verifies published bytes. The original is retained. General directory/multi-member archival and already-compressed real artifact handling remain missing. An archive whose original is subsequently removed is not automatically an independent backup.

The NAS observation boundary accepts explicit destination configuration and expected mount identity, checks actual CIFS/SMB filesystem identity, capacity and read-only status, and rejects an absent or incorrect mount without local fallback. It does not create or inspect historical NAS archives. NAS write execution/activation is not implemented. P2 NAS authorization stays blocked and its tier remains disabled; later activation requires separate operator authorization, server-side destination prerequisites, and qualification of publication/durability semantics.

Quarantine uses exact same-filesystem no-clobber rename of the generated payload; no reclaimable physical bytes are claimed. Retirement requires the separate exact plan, approval, prior verified archive and quarantine lineage. It unlinks only the admitted synthetic file, never recursively removes a tree. Neither quarantine nor archive automatically retires the source. A partially irreversible retirement may not be reversible.

### Restore, recovery and evidence

Restore admits a separate plan referencing a completed archive or quarantine operation; the exact expected bytes are verified and restored into private staging before no-clobber publication to the isolated restores namespace. No live producer directory is overwritten or started. The strict synthetic archive contract rejects unexpected members, traversal, duplicate members, links and size/checksum mismatches.

The journal preserves durable intent and intermediate state. Final receipts are immutable and bounded. A replay of a completed operation returns its receipt; unresolved evidence prevents repeat mutation. Read-only reconciliation describes source, quarantine, restore and partial/archive observations without automatically removing unknown evidence. Recovery mutation is not implemented; an unresolved operation requires owner review and a separately designed and authorized recovery action. No recovery daemon exists.

Operation metadata resides in a private `.pocketlab-dev/storage-p3` domain under the synthetic workspace. The protected lifecycle-evidence producer classification must not authorize future purges. Records are bounded to 256 KiB, operation enumeration to 1024 IDs and history to 1–100 rows, sorted by operation ID with cursor and outcome filter. This is not chronological indexing. Receipts use sanitized stable reason codes, not raw exception contents, environment values, credentials or payloads. Estimated savings are not actual reclaimed bytes. No automatic retention purge. P2-QF redaction behavior remains unchanged.

### CLI and tasks

Future usage only; do not execute a historical mutation. From the repository:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --namespace docs --format json
.venv/bin/python scripts/dev/lite/dev_storage_manager.py explain --manifest "$MANIFEST" --artifact-id "$ARTIFACT_ID"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py plan --manifest "$MANIFEST" --artifact-id "$ARTIFACT_ID" --action review
.venv/bin/python scripts/dev/lite/dev_storage_manager.py history
```

For independently provisioned private synthetic qualification fixtures only:

```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py inventory --qualification-root "$FIXTURE_ROOT" --fixture-id "$FIXTURE_ID" --format json
.venv/bin/python scripts/dev/lite/dev_storage_manager.py plan --qualification-root "$FIXTURE_ROOT" --fixture-id "$FIXTURE_ID" --artifact-id "$ARTIFACT_ID" --action archive --archive-root "$ARCHIVE_ROOT" --format json > "$PLAN_FILE"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py apply --preview --qualification-root "$FIXTURE_ROOT" --plan "$PLAN_FILE" --digest "$PLAN_DIGEST" --archive-root "$ARCHIVE_ROOT"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py approve --qualification-root "$FIXTURE_ROOT" --plan "$PLAN_FILE" --digest "$PLAN_DIGEST" --intent "authorize:archive:$PLAN_DIGEST" --archive-root "$ARCHIVE_ROOT"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py apply --qualification-root "$FIXTURE_ROOT" --plan "$PLAN_FILE" --digest "$PLAN_DIGEST" --approval "$APPROVAL_ID" --archive-root "$ARCHIVE_ROOT"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py reconcile --qualification-root "$FIXTURE_ROOT" --operation-id "$OPERATION_ID" --archive-root "$ARCHIVE_ROOT"
```

Use the returned identities rather than inventing values. Fixture initialization is an internal test-harness API, not a public provisioning or import command. Retirement selects `--location quarantine` in inventory and uses an exact prior archive reference; restore uses an exact archive or quarantine reference. Approval is a manager-issued ID, not caller-authored approval JSON. Read-only plans can use an explicit `--at`; approval and apply use the current clock. The `provider` command exposes destination observation only. No convenience command bypasses admission.

Tasks: `lite:dev:storage:inventory`, `lite:dev:storage:explain`, `lite:dev:storage:plan`, `lite:dev:storage:history`. Explain and plan use `POCKETLAB_STORAGE_MANIFEST`, `POCKETLAB_STORAGE_ARTIFACT_ID` and for plan `POCKETLAB_STORAGE_ACTION`. Qualification tasks: `lite:dev:storage:p3:validate`, `lite:dev:storage:p3:inventory`, `lite:dev:storage:p3:admission`, `lite:dev:storage:p3:archive`, `lite:dev:storage:p3:regression`. Existing P1A/P2 tasks and gates are preserved. Lite quality adds the bounded synthetic regression task; no production operations are wired to normal runtime.

### Implementation traceability and remaining gaps

All rows below are source-authored, not executed or qualified. P3.0–P3.8 source is present, but complete general-purpose scope has not been delivered.

| ID | Canonical source / reused contracts | Boundary and authored regression | Gate / limitation |
|---|---|---|---|
| P3.0 | contracts/dev-storage/p3-*.schema.json; P2 facts/decision/policy and registry | Strict versioned records, separate authorization; inventory schema tests | Q1; independent schema/adversarial admission qualification pending |
| P3.1 | dev_storage_inventory.py, dev_storage_fs.py; P2 adapters | Bounded enumeration/measurement, unknown, overlap and links; test_dev_storage_p3_inventory.py | Q2/Q8; existing producer facts incomplete |
| P3.2 | dev_storage_planning.py; P2 evaluator | Determinism, exact selection, expiry, policy binding; inventory and execution tests | Q3; single artifact only |
| P3.3 | dev_storage_execution.py, dev_storage_receipts.py, dev_storage_fs.py | Private approvals, locking, fresh admission, source/destination revalidation; execution tests | Q3; synthetic authority only, real producer process/lease integration P4 |
| P3.4 | dev_storage_archive.py; P2 capacity/protection | Local streaming verified no-clobber bundle; archive tests, mocked NAS observations | Q4; single file; NAS writes not implemented |
| P3.5 | dev_storage_execution.py | Exact quarantine and separately approved retirement of generated payload; execution tests | Q5; no historical, directory or general producer retirement |
| P3.6 | dev_storage_archive.py, dev_storage_execution.py | Private restore, interruption, reconciliation/idempotency; archive/ execution tests | Q6; recovery mutation missing |
| P3.7 | dev_storage_receipts.py; protected lifecycle-evidence registry entry | Private journal, bounded history and immutable receipts; execution/archive tests | Q6/Q7; independent durability and redaction verification pending |
| P3.8 | dev_storage_manager.py, Taskfile.yml, lite-quality.yml | Explicit CLI, synthetic qualification tasks, no automatic operations | Q1/Q9/Q10; qualification-only mutation |
| P3-Q | tests/dev/p3_storage_fixture.py, three test_dev_storage_p3_* files, this guide | Authored isolated fixtures, no executed counts | Q0–Q10; expanded adversarial matrix and actual platform qualification remain |

Module paths in this table are under `scripts/dev/lite/` unless otherwise specified. Tests are under `tests/dev/`. The policy defaults (budgets, watermarks, reserves, pressure thresholds, retention-review ages and disabled NAS tier) are not altered. Registry additions identify the new private lifecycle evidence and isolated fixture producer. Existing producer registry entries are preserved.

### Independent Codex qualification handover

Do not start broad qualification before resolving the remaining implementation scope. Use the feature branch and exact head; inspect source and compare against the P3 requirements. The following is a future sequence, not execution evidence.

| Gate | Future activity / command | Acceptance |
|---|---|---|
| P3-Q0 | git fetch; git status --short --branch; git rev-parse HEAD; review changed files, toolchain and capacity | Exact branch/head; clean scope; record gaps, physical and guest capacity separately |
| P3-Q1 | task lite:dev:storage:p3:validate; git diff --check; inspect YAML and JSON Schema contracts using repository validation tooling | Static and contract admission pass; no generated projection fabrication |
| P3-Q2 | task lite:dev:storage:p3:inventory; task lite:dev:storage:policy:regression; task lite:dev:storage:p2:regression | Read-only fixtures; P2 authorization false, protections and measurements unchanged |
| P3-Q3 | task lite:dev:storage:p3:admission | Exact digest/approval, expiry, locks, revalidation and rejection evidence |
| P3-Q4 | task lite:dev:storage:p3:archive | Synthetic local archive and mocked NAS admission; source retained, verified publication; no NAS activation |
| P3-Q5 | task lite:dev:storage:p3:admission | Synthetic quarantine, separate retirement approval, blocked unsafe inputs, no real historical cleanup |
| P3-Q6 | task lite:dev:storage:p3:archive; task lite:dev:storage:p3:regression | Verified restore, interruption, receipts, idempotency; no unresolved uncertainty mislabeled success |
| P3-Q7 | task lite:dev:storage:regression; task lite:test:redaction; task lite:validation:check | P1A/P2 and release/redaction contracts preserved; no runtime/device/NAS effects |
| P3-Q8 | Explicit read-only inventory/explain of selected actual metadata | Protected/unknown remain blocked; no actual historical mutation |
| P3-Q9 | task lite:docs:generate; task lite:docs:check; task lite:check | Run in this order only after focused qualification/corrections; preserve all gates and size budgets |
| P3-Q10 | Commit corrected sources and generated outputs; push; inspect exact-head GitHub CI | Record actual evidence, update draft PR, recommend readiness; no merge/release without separate approval |

Focused reproduction: rerun only the failed synthetic test using the relevant file and pytest `-k` filter. Retain sanitized failure evidence; do not repeatedly run broad gates. Add missing failure injection, actual platform checks and multi-member/provider coverage as necessary. Use repository writable scratch conventions rather than assuming /tmp; constrain fixtures and monitor storage reserves. No live NAS/Server Phone/historical mutation. A failing automated workflow is not a reason to weaken a gate.

### Canonical inputs and regeneration

The guide, MkDocs navigation, enterprise ownership and validation-coverage generator inputs, P3 schemas, registry, source/tests/Taskfile/CI are canonical changes. The subsequent qualification session must regenerate the Codebase Map and delta, repository inventory, generated developer documentation and task references, contract projections, IA, ownership, validation coverage and relevant knowledge artifacts using the established generation pipeline. Examples: `contracts/generated/knowledge/repository-codebase-map.json`, `contracts/generated/knowledge/repository-codebase-delta.json`, `docs/generated/assets/knowledge/repository-codebase-map.json`, `docs/generated/development/knowledge/codebase-map.md`, `docs/generated/development/task-reference.md` and `contracts/generated/documentation-enterprise/validation-coverage.json`. No generated output is hand-fabricated or regenerated in this implementation session.

### Rollback and roadmap

Source rollback is a reviewed revert of P3 commits on the feature branch; do not delete historical evidence or private operation metadata. There is no runtime restart or migration. Future authorized irreversible unlink is not guaranteed reversible. Preserve archives, journals and partials for owner review.

| Phase | Disposition |
|---|---|
| P1A/P2 | Historical qualified baseline; not P3 evidence |
| P3 | Partial implementation authored; synthetic mutation lane only; independent qualification and remaining implementation pending |
| P4 | Deferred producer-authority/reference integration |
| P5 | Deferred scheduling/admission automation |
| P6 | Deferred conditional storage optimization |
| P7 | Deferred production qualification |

No immediate production release appears necessary from the developer-only source scope; this is an unvalidated source-based assessment. Codex must independently confirm release impact. No merge, release, NAS activation, actual historical operation or production readiness claim is authorized.
