# Exact lane receipts and independent Phase E qualification

**SOURCE IMPLEMENTED · UNVALIDATED · CODEX QUALIFICATION PENDING**

The protected release path is **blocked**. The complete protected publisher implementation is preserved for the Workstream 3 follow-up; this branch carries only an explicit fail-closed release hold. The required independent qualification, trusted time, rollback floor, revocation and purpose-specific Owner readers do not exist. This branch denies protected preparation, signing, publication and mutating draft recovery until those readers exist. Keep the PR in draft. No workflow or approval is authorized by this guide.

## Record a task once {#record-a-task}

A lane is a registered Task command with a defined scope. To keep evidence of an ordinary run, use the opt-in on that invocation. These examples are for later use in a clean, admitted Dev/Test workspace. Replace `main` with the verified local base ref if needed.

```bash
POCKETLAB_LANE_RECEIPTS=1 task lite:dev:assurance:diagnostics:regression
task lite:dev:assurance:readiness -- --base main --candidate HEAD --intent qualification --owner lanes:current --format json
task lite:dev:assurance:readiness:explain -- --base main --candidate HEAD --intent qualification --owner lanes:current --details
task lite:dev:assurance:readiness:checklist -- --base main --candidate HEAD --intent release --owner lanes:current
```

Check the original command exit first. Then find `lane:diagnostics` in the separate report. The result covers the selected diagnostic tests. A missing original, a skipped case, a changed input or a failed final write can leave that obligation open even when the command exits zero. Preserve the run and follow its owner’s recovery route. A subsequent eligible pass retains the first failure in attempt history. Overlap with a contradictory result, missing terminal state or unverifiable order needs investigation.

```mermaid
flowchart TD
  A["Existing Task owner"] --> B["Capture checkout and registered inputs"]
  B --> C["Execute the original command once"]
  C --> D["Retain cases or owner members"]
  D --> E["Recheck source and record the exit"]
  D --> F["Leave interrupted attempt incomplete"]
  E --> G["Fixed owner reader"]
  G --> H["M10 report and checklist"]
```

The original `assurance-lane-receipt/v1` contract records an execution. M10 derives `assurance-readiness-receipt/v1` observations and its `assurance-readiness/v1` advisory report. An exported report cannot be imported as an original receipt. `execution_authorization` stays false. A clean development review may be ready while qualification or release remains blocked.

## Custody and selectors {#receipt-selectors}

The existing validation owner keeps compact observations below `.pocketlab-dev/validation/lane-receipts`. A workspace holds up to 32 checkout partitions with up to 96 attempt directories each. At the cap, new evidence is unavailable pending owner review. Each member is limited to 16 KiB. A fixed private directory, owner identity, original start, case or step members and digests are checked together. Copied JSON, an arbitrary path and a typed success string are unsupported. Local same-user custody cannot establish independent publisher authority. Use the existing storage inventory, admission, reservation, recovery and retention rules. Leave disputed runs intact. Never force-clear a reservation. Unsupported filesystem guarantees leave evidence unavailable.

Use up to six different `--owner` selections and at most one `--ci-run`. Run IDs come from the owning tool. No selectors means no network or retained-run lookup. The report never dispatches a listed task.

| Selector | Evidence and limit |
|---|---|
| `lanes:current` | Original private validation attempts for the current commit and tree. At most 32 attempts per lane are projected. |
| `controller:ID` | Current coordinated preparation, run manifest, proposal, terminal and cleanup in the existing storage slot. |
| `isolated:ID` | Original isolated manifest and its linked task attempt. Controller and isolated IDs are 24 lowercase hexadecimal characters. |
| `package:current` | Settled release dry-run slot, source archive, provenance, related bytes and SBOM association. A skipped SBOM stays partial. |
| `security:SUITE:ID` | Retained registry-bound M08–09 observations for standard, deep or adversarial. Use the owner's qualification run ID. A worker outcome cannot close full control coverage. |
| `physical:ID`, `android:ID` | Retained physical run or Android baseline observation. A single reading cannot qualify a matched pair, ARM64 execution or a different package. |
| `--ci-run RUN_ID` | Authenticated read-only GitHub run, jobs, artifact, workflow and commit lookups. A numeric ID is required. |

For example, add `--owner lanes:current --owner package:current` to a release review only when both owners have retained evidence. Missing custody or a different reservation remains unavailable. Use `--export` for a new bounded private snapshot. Compare compatible IDs using `task lite:dev:assurance:readiness:compare -- --baseline-run PRIOR_ID --run CURRENT_ID --format json`. Compare the obligation IDs and original scopes before looking at totals. Reports from other commits are historical. A machine-readable report with a nonzero exit can be a legitimate incomplete review.

## What the jobs prove {#hosted-checkout-scope}

```mermaid
flowchart TD
  P["Authenticated run and attempt"] --> J["Job, steps and artifact ID"]
  J --> C["Checkout, workflow revision and Git tree"]
  C --> H["PR head or tested main commit"]
  C --> M["Synthetic merge with exact parents"]
  C --> U["Unknown or unavailable"]
  H --> E["Eligible exact source scope"]
  M --> I["PR integration review only"]
  U --> B["Keep exact evidence missing"]
```

Illustrative example — a green `quick-and-docs` or `ui-performance-qualification` job on a PR merge can support `integration:JOB`. Its `ci:JOB` exact requirement stays incompatible. The isolated job explicitly checks out the PR head. A push on main must match the actual merged SHA and tree, including after a squash. Never carry an old PR pass across a new commit with the same tree. Provider artifacts are retained for 14 days. An expired artifact, unavailable authentication, incomplete retry history or missing job-to-artifact link needs a fresh authoritative observation. Do not paste copied output into the report.

The existing task catalog and [assurance reference](../../generated/development/assurance/reference.md) own the inventory. The following groups explain the previously missing qualification lanes. New requirements come from the plan and its dependencies.

| Lane IDs | Original observation |
|---|---|
| `assurance`, `diagnostics`, `invariants`, `resilience` | Individual regression tasks with case collection, deselection and setup, call and teardown outcomes |
| `security-review`, `edge-review`, `remote-review`, `product-review` | Security, edge, remote and advanced regression tasks at fixture scope only |
| `backend`, `events` | Backend and runtime pytest owners with their existing selectors |
| `negative`, `registry` | Fixed redaction command or registry inspection only |
| `docs`, `full` | Strict docs command or full gate and ordered validation members. No inferred child passes |
| `isolated` | Original candidate run, required scenario inventory, component identity and cleanup |

The lifecycle regression and T3–T5 package test routes can also record test evidence. This does not establish live cutover, rollback or deployment. The UI performance job contributes the observed hosted scope only. Its quality threshold is unchanged.

## Protected release ordering {#protected-order}

```mermaid
flowchart TD
  A["Current merged source and qualification"] --> P["Protected preparation"]
  P --> B["Exact artifact, SBOM and build provenance"]
  B --> S["Trust and explicit signing decision"]
  S --> V["Recheck bytes and publication decision"]
  V --> R["Protected tag and immutable release"]
  R --> I["Separate installation and activation owners"]
  S --> D["Deny absent or revoked authority"]
  V --> D
```

1. The existing build job creates the distribution and build attestation. The publisher checks the exact current main commit, reviewed workflow, tag, channel, public root version and source qualifications before preparing unsigned metadata. It cannot require a published release at that point.
2. `lite:release:dry-run` is a separate developer packaging owner and can invoke signing tools. `lite:check:release` requires an explicitly running isolated stack and includes a dry run. Neither is a read-only query. The current archive and SBOM projection cannot prove the full live gate or the bytes of a different hosted build.
3. Protected signing requires artifact-linked qualification, migration and rollback evidence, current trust and a decision bound to the exact purpose and target. Publication independently rechecks the signed bytes, provenance, source and approval before mutations. A retry changes the attempt. The signing root and runtime review grants cannot supply publisher consent.
4. An authorized release administrator must verify `POCKETLAB_RELEASE_ROOT_VERSION` separately. It was absent in the historical #663 attempt. No current setting is assumed. The protected environment still needs authoritative readers for current independent qualifications, durable trust state and revocable sign/publish decisions. Implement that join through the existing owners only in the Workstream 3 follow-up. Never replace it with an environment pass flag, a PR archive, manually submitted observations or a new trust root.
5. Installation and activation stay under the existing separate runtime policy, health, convergence and recovery owners. Readiness cannot request those effects.

## Independent Phase E runbook {#phase-e-runbook}

All gates below are **deferred** to a separate Codex session. Record each command, UTC window, raw exit, expected scope, observed scope, receipt ID, bytes, elapsed time and sanitized reason in a private ledger. Keep raw transcripts outside the repository. Do not initiate a deployment, signing, live device operation, release workflow, policy change, P7 campaign or broad storage/lifecycle rerun.

### Q0 · Establish the baseline

```bash
gh pr view 686 --json state,isDraft,baseRefName,baseRefOid,headRefName,headRefOid
git status --short --branch
git rev-parse HEAD HEAD^{tree} origin/main origin/main^{tree}
df -h .
df -i .
task lite:dev:storage:doctor
task lite:dev:storage:p5:r03:status
task lite:dev:assurance:doctor -- --lane assurance --details
```

Use a clean dedicated full checkout of the actual published branch. Reconcile PR head, base and local refs, then record the immutable base SHA as `BASE`. In WSL, identify the actual Windows volume backing the guest disk and independently record its available bytes via read-only host storage inventory. Guest capacity alone cannot prove host headroom. Check quotas, inodes, reservations, unresolved producers and evidence locations before admission. Stop for missing resources. Use existing managed Python, Node, pinned Temurin 17, browser, OPA and Task tooling. Avoid global changes, administrator elevation or macOS dependencies.

### Q1 · Focused contract and producer cases

```bash
task lite:dev:assurance:receipts:regression
```

This single route includes the Q4 release-hold boundary test. Reuse its results when the source is unchanged. Examine case IDs and actual exits for `tests/dev/test_assurance_receipts.py`, `test_assurance_producers.py`, `test_assurance_ci.py`, `test_assurance_owners.py` and `test_assurance_release_hold.py`. Expect valid owner fixtures to qualify only their named scope. Require rejection of resealed inconsistencies, foreign or linked directories, missing members, changed selectors and unbound provider responses. Record failures and skipped controls individually.

### Q2 · Regression and compatibility

```bash
task lite:dev:assurance:regression
task lite:dev:assurance:readiness:regression
POCKETLAB_LANE_RECEIPTS=1 task lite:dev:assurance:diagnostics:regression
task lite:dev:assurance:invariants:regression
task lite:dev:assurance:resilience:regression
task lite:dev:assurance:security:regression
task lite:dev:assurance:edge:regression
task lite:dev:assurance:remote:regression
task lite:dev:assurance:advanced:regression
task lite:dev:storage:productivity:regression
task lite:dev:assurance:help
task lite:dev:assurance:completion -- --shell bash
task lite:dev:assurance:completion -- --shell zsh
```

Use the bounded aggregate where appropriate and the focused task for isolation. Include the changed `tests/dev/test_assurance_readiness.py`, `tests/dev/test_dev_storage_productivity.py` and `tests/docs/test_assurance_reference.py`. Check Task argument preservation, unknown and duplicate selectors, JSON-only stdout, text without ANSI in pipes, Rich labels, comparison and explicit export, editor tasks, schema compatibility and no implicit dispatch. Check the hosted doubles against all three job definitions. Do not reclassify a synthetic case as a live observation.

### Q3 · Real M10 collection

Use the actual diagnostics receipt from Q2. Select the correct quality run for this exact head and base as `RUN_ID`. Keep the initial blocker IDs, then add the retained owner and finally authenticated hosted evidence.

```bash
task lite:dev:assurance:readiness -- --base "$BASE" --candidate HEAD --intent development --format json
task lite:dev:assurance:readiness -- --base "$BASE" --candidate HEAD --intent qualification --export
task lite:dev:assurance:readiness -- --base "$BASE" --candidate HEAD --intent qualification --owner lanes:current --export
task lite:dev:assurance:readiness -- --base "$BASE" --candidate HEAD --intent qualification --owner lanes:current --ci-run "$RUN_ID" --export
task lite:dev:assurance:readiness:explain -- --base "$BASE" --candidate HEAD --intent qualification --owner lanes:current --ci-run "$RUN_ID" --details
task lite:dev:assurance:readiness:checklist -- --base "$BASE" --candidate HEAD --intent release --owner lanes:current --ci-run "$RUN_ID" --format json
```

Read the Python CLI exit separately if Task wraps failures. Readiness returns 0 for a ready scope, 1 for an unresolved decision and 2 for rejected input or an unavailable observation. Verify the actual receipt identity, outcome, target, counts, first attempt, cleanup and compatibility. Confirm blockers, aggregate and actions agree. Time the local and network paths separately. Report unobservable or deferred scopes. No target blocker count is expected. Check that only explicit CI lookup used the network and only requested exports wrote convenience reports. If Q5 changes the candidate, repeat on the final candidate with fresh evidence.

### Q4 · Protected boundary with release hold only

For the narrowed branch use `.venv/bin/python -B -m pytest -q -p no:cacheprovider tests/dev/test_assurance_release_hold.py`. Review the real protected workflow step order and verify that the hold runs before release artifacts or signing material are loaded. The complete publisher boundary tests remain on the Workstream 3 follow-up branch. Confirm the current branch refuses protected execution and no subprocess signs, publishes or activates. Do not run `lite:check:release`, `lite:release:dry-run` or the release workflow.

### Q5 · Generate and review documentation

```bash
task lite:docs:generate
task lite:docs:assurance:check
task lite:docs:codebase-map:check
task lite:docs:check
task lite:check
```

Review generated changes in isolation and commit intended projections before collecting clean final evidence. The strict docs route includes backend documentation tests, contracts, diagrams, SchemaSpy and strict MkDocs. Check canonical reproducibility with the managed Graphviz versions, local assets, both diagram themes, keyboard navigation, anchors, links, schema and route ownership. Preserve the Codebase Map browser projection limit of 10,000,000 bytes. Report resource or environment limits separately. A partial local full check remains partial even if a corresponding hosted job succeeds.

### Q6 · Reconcile the final commit

Correct evidenced defects in coherent forward commits. Record the new SHA and tree after every source or projection change. Use `gh run list --workflow lite-quality.yml --commit "$(git rev-parse HEAD)"` and `gh run view "$RUN_ID" --json headSha,event,workflowName,jobs,conclusion` for authorized readback. Repeat Q3 for the exact applicable run. Inspect attempts, terminal steps, the artifact ID marker, retention, digest and actual checkout. Require authentic hosted observations. A synthetic merge qualifies only integration. Review a genuine main push only when one exists independently. Do not merge to obtain one.

### Q7 · Report and stop

Re-read PR metadata, source cleanliness and final identifiers as in Q0. Preserve a private ledger and transcript and report only sanitized scope, exact commits, owner references, outcomes, environment limits and unresolved requirements in the draft. Distinguish actual zero exits, incomplete, failed, incompatible, deferred and unobserved work. Stop for Owner review. No release, activation, approval or merge follows automatically.

## Source and projection inventory {#receipt-source-inventory}

| Input group | Sources |
|---|---|
| Contracts | `contracts/assurance/lane-receipt.schema.json` and `readiness.schema.json` |
| Developer scripts under `scripts/dev/lite/` | `assurance_receipts.py`, `assurance_run.py`, `assurance_pytest.py`, `validation_evidence.py`, `run-isolated-runtime-qualification.py`, `assurance_hosted.py`, `assurance_ci.py`, `assurance_owners.py`, `assurance_inputs.py`, `assurance_catalog.py`, `assurance_plan.py`, `assurance_readiness.py`, `assurance.py` |
| Protected release boundary hold | `release_scope_hold.py`, `.github/workflows/release-dist.yml`, `tests/dev/test_assurance_release_hold.py`; the complete publisher implementation is deferred to Workstream 3 |
| Routes and jobs | `tasks/Taskfile.lite.yml`, `tasks/Taskfile.docs.yml`, `.vscode/tasks.json`, `.github/workflows/lite-quality.yml`, `.github/workflows/release-dist.yml` |
| Handbook | `mkdocs.yml`, `architecture/metadata/assurance.yml`, `docs/development/assurance/index.md`, `qualification-e.md` and this guide |
| Generators | `scripts/docs/assurance_reference.py`, `scripts/docs/knowledge/generate_codebase_map.py` and the source tests listed in Q1–Q2 |

Expected outputs include `docs/generated/development/assurance/reference.md`, `contracts/generated/assurance/manifest.json`, themed assurance diagrams and the existing development knowledge and Codebase Map projections. Keep the canonical generator as their only writer.

## Remaining work {#receipt-follow-up}

Workstream 2 must reconcile C01–C04 and C07 against the current identity, human WebAuthn decision, trusted time, package and capability evidence. Separately qualify C05 coordinated cutover, C06 durable interruption, restart, approved recovery and preservation of newer writes, C08 ARM64 and secondary-device behavior, C09 live System projections, C10 actual performance misses and C11 final CI. Reconcile actual applicable security coverage in its authorized environment.

Workstream 3 needs the preserved protected publisher implementation, independent release administration and proof readers, the exact qualified package, SBOM, provenance and purpose-specific Owner decisions. Follow the separate publication, installation, activation, health and recovery owners only after those prerequisites are met. No local fixture or previous release constitutes that evidence.
