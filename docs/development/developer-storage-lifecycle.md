# Developer storage lifecycle: P1A

Status: **IMPLEMENTED** for the release packaging and documentation scratch
boundaries described below. Qualification remains **UNVALIDATED** until the
bounded commands in the handover section are run on the target host or CI.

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

## Qualification handover

The implementation session intentionally did not execute these commands. Each
entry is **IMPLEMENTED — NOT EXECUTED** here.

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
