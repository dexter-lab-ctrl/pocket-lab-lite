# R01-001-A — Producer source census and call-graph reconciliation

**Disposition: PARTIAL SOURCE RECONCILIATION — NOT CLOSED.** This document is an engineering checkpoint, not a qualification result. Overall R01-001, R01-016 and R01-026 remain Partial. No producer execution, operational trust, activation, test or validation command was performed for this increment.

## Baseline and method

- Reviewed feature commit: `bbcc79c460cbcfb6bad2297a0aad4500321fe9e4`; tree `e54403fc36d0d4628fedaa7624e7a4fc3859abba`.
- Starting main: `d6815700eaad9ea829b48c7b60a762659264aabd`; tree `edbe75e36f6ac44e06076d951e537c8e0d3c72a2`.
- Tree retrieval: 6381 entries, not truncated. All registry-declared source files retrieved with byte counts matching the pinned tree.
- The initial structural candidate universe is intentionally overinclusive. It is not a closed semantic denominator.
- Lexical discovery shards contain declaration/import/reference hints; they do not establish executable symbols or resolved runtime calls. Manual semantic slices are separately recorded in graph shards. A locally observed callsite does not establish its forward/reverse closure.
- Every source file, producer relationship and symbol candidate stays open until its evidence is dispositioned. Unresolved edge count is null, never assumed zero.

## Machine-readable census

Repository directory: `contracts/dev-storage/audit/r01-001-a/`. The authoritative *checkpoint* index is `ledger.json`, including exact blobs, reviewed ranges, open records, registry/selector/profile bindings, publication changes, gate dispositions and graph references. `registry-contract-census.json` preserves all actual producer declarations, 31 namespaces, eight nested overlaps and four additional observed docs relationships. `discovery-00.json` through `discovery-06.json` contain the exact-size registry target retrieval metadata and 1,283 lexical candidates. Graph shards: `source-seams.json`, `producer-paths.json`, `component-package-paths.json`, `release-cache-protection.json`, `admission-paths.json`. They include source slices, node and edge evidence, predicates and test observations. No census record participates in runtime authority.

| Evidence category | Recorded | Fully semantically closed |
|---|---:|---:|
| Producers | 14 | 0 |
| Namespaces | 31 | 0 complete producer namespace routes |
| Declared relationships | 71 | 0 |
| Unique declared source files | 52 exact-size retrievals | 0 |
| Initial candidate files | 297 (56 in review, 241 pending) | 0 |
| Lexical declaration candidates | 1,283 | 0 exhaustive dispositions |
| Reviewed region records | 63 | Not an exhaustive denominator |
| Graph nodes | 115 | Not an exhaustive denominator |
| Call edges | 122 | Forward/reverse closure pending |
| Source branch records | 66 | Applicable universe unknown |
| Entrypoints | 17 | Complete universe unknown |
| Inventory selectors | 17 | 0 end-to-end closed |
| Real class/profile combinations | 9 | 0 end-to-end closed |
| Synthetic profiles | 2 | 0 end-to-end closed |
| Direct test definitions | 6 (nine class lanes) | No complete fixture closure |
| New census items | 3 | 0 complete dispositions |
| External boundaries | Not closed | 0 |
| Internal unresolved edges | Unknown | Not zero by inference |

No percentages of semantic symbol, branch, edge or candidate-universe closure are asserted.

## Producer dispositions

Every row below is in_review, not closed. Relationship counts are separate from unique files; in-review relationships are not completed.

| Producer | Declared relationships | In review | Real exact profiles | Outstanding |
|---|---:|---:|---:|---|
| `browser-tests` | 15 | 7 | 2 | Full scratch/server/child/reference/case/anchor authorities and reverse callers remain pending. |
| `coordinated-runtime` | 4 | 4 | 1 | Producer publication slices inspected; full producer, transitive authority, external boundaries, negative branches and reverse consumers remain open. |
| `developer-storage-maintenance` | 5 | 5 | 0 | Admission/reservation/schedule full source text reviewed; manager/coordinator, accounting trust/transport, pressure consumers and reverse/test closure remain open. |
| `developer-tool-cache` | 8 | 2 | 1 | Producer publication slices inspected; full producer, transitive authority, external boundaries, negative branches and reverse consumers remain open. |
| `historical-archive` | 1 | 1 | 0 | Registry declares historical/archive and dry-run source; inspected shell writes versioned releases, no direct historical/archive writer established. Reverse discovery and historical preservation remain open. |
| `p3-lifecycle-evidence` | 2 | 2 | 0 | Selected source paths reviewed; full producer, lifecycle, reverse and transitive boundaries remain open. |
| `p3-qualification-fixture` | 4 | 3 | 0 | Selected source paths reviewed; full producer, lifecycle, reverse and transitive boundaries remain open. |
| `pocketlab-lite.docs-playwright` | 13 | 8 | 2 | Full scratch/server/child/reference/case/anchor authorities and reverse callers remain pending. |
| `production-release` | 2 | 2 | 0 | Selected source paths reviewed; full producer, lifecycle, reverse and transitive boundaries remain open. |
| `qualification-controller` | 3 | 3 | 1 | Producer publication slices inspected; full producer, transitive authority, external boundaries, negative branches and reverse consumers remain open. |
| `release-evidence` | 3 | 3 | 0 | Selected source paths reviewed; full producer, lifecycle, reverse and transitive boundaries remain open. |
| `security-assurance` | 5 | 3 | 1 | Producer publication slices inspected; full producer, transitive authority, external boundaries, negative branches and reverse consumers remain open. |
| `source-packaging` | 6 | 2 | 1 | Producer publication slices inspected; full producer, transitive authority, external boundaries, negative branches and reverse consumers remain open. |
| `unknown` | 0 | 0 | 0 | Lexical conservative dispatch and unsupported exact authority inspected; full adapters, P2 fallbacks and graph closure remain open. |

## Selected source flows (conceptual summaries of pinned source slices)

P2 owns classification and protection; P3 owns lifecycle execution, plans, approvals, receipts and recovery; P4 owns producer-specific execution and qualification authority; P5 owns bounded accounting, pressure and coordination. SQLite is derived and cannot authorize lifecycle operations. The fixed budget remains 34,359,738,368 bytes (32 GiB), with integer 90%/70% hysteresis.

```mermaid
flowchart TD
  Producer["Producer-owned metadata and artifacts"] --> Inventory["Bounded inventory / exact dispatch"]
  Inventory --> Authority["Producer-specific authority and current proof"]
  Authority --> P2["P2 classification and protection"]
  P2 --> Accounting["P5 exact accounting projection"]
  Accounting --> SQLite["Derived SQLite / pressure"]
  P3["P3 plans, approvals, receipts and recovery"] --> Execution["Separate lifecycle execution"]
  P4["P4 scoped qualification and activation"] --> Execution
  P2 --> Execution
```

This diagram is not a complete call graph and does not assert an invariant ordering for all routes. The precise reviewed seam is [dev_storage_execution.py L362–435](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/bbcc79c460cbcfb6bad2297a0aad4500321fe9e4/scripts/dev/lite/dev_storage_execution.py#L362-L435) with P5 dispatch and SQLite slices in source-seams. The protected/unknown route is distinct from measured managed working data; unknown is not zero. No proof confers permission.

### Docs and browser derivative paths

```mermaid
flowchart LR
  Run["Managed docs/browser run"] --> Terminal["Owner and terminal evidence"]
  Terminal -->|Successful and drained| Derivative["Sanitized summary / report tree"]
  Terminal -->|Failed, interrupted or uncertain| Retained["Protected original evidence"]
  Derivative --> Exact["Exact class/profile and producer readback"]
  Exact --> P2["P2 decision"]
```

Docs runner, scratch lifecycle, browser wrapper and reporter slices in producer-paths establish distinct owner, terminal and derivative paths. Actual browser/docs execution is not established by synthetic fixtures. Full server cleanup, child drainage, reference closure, original report consumers and reverse entrypoints remain open.

### Component producers

```mermaid
flowchart LR
  Controller["Qualification controller"] --> Cleanup["Protected component terminal"]
  Runtime["Coordinated runtime"] --> Provenance["Run owner and cleanup terminal"]
  Validation["Security validation"] --> Receipt["Validation receipt"]
  Cleanup --> Summary["Exact sanitized component summary"]
  Provenance --> Summary
  Receipt --> Summary
  Summary --> Authority["Component readback authority"]
```

Controller and coordinated-runtime cleanup summaries must not confer successful qualification. Runtime managed owner persists exact root identity; [dev_storage_runtime_provenance.py L30–83](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/bbcc79c460cbcfb6bad2297a0aad4500321fe9e4/scripts/dev/lite/dev_storage_runtime_provenance.py#L30-L83) is authoritative for that lane. Terminal conflict and best-effort derivative publication are distinct. Security assurance original evidence remains protected. Full actual producer workload, consumer and negative branch traces are open.

### Source package and current trust

```mermaid
flowchart LR
  Producer["Managed source package"] --> Archive["Tracked archive and owner"]
  Archive --> Review["Sensitivity, closure and signature evidence"]
  Review --> Current["Current external anchor observation"]
  Current --> Readback["Exact accounting readback"]
  Readback --> P2["P2 classification"]
  Review --> Lifecycle["Separate copy-only lifecycle gates"]
```

Ordinary release dry-run calls the package CLI, which dispatches create or validation independently. [release_source_package.py L862–940](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/bbcc79c460cbcfb6bad2297a0aad4500321fe9e4/scripts/dev/lite/release_source_package.py#L862-L940) now appears as actual intermediate nodes rather than a direct shell-to-function edge. A managed source package differs from historical or promoted release material. F004 current-anchor/migration/SQLite current observation slices remain preserved; full signature service, trust transport, authority and consumer closure remain open.

### Tool cache

```mermaid
flowchart LR
  GH["GitHub-backed generation"] --> Payload["Exact payload and generation owner"]
  PyPI["PyPI wheelhouse and offline proof"] --> Payload
  Payload --> Readback["Cache authority / replacement binding"]
  Readback --> P2["P2 classification"]
  Unknown["Unknown readers or incomplete generation"] --> Protected["Protected / incomplete"]
```

The two generation entrypoints are distinct: pinned GitHub downloads versus PyPI wheelhouse and offline proof. Tool receipts, installed tools, replacement reverse holds, incomplete generations and unknown readers must not inherit verified payload eligibility. Cache producer/generation slices are recorded; reader and replacement authority full closure remains open.

### Release, historical and private evidence

```mermaid
flowchart LR
  Release["Production release and promoted evidence"] --> Protected["Protected / persistent evidence"]
  Historical["Historical archive"] --> Protected
  P3["P3 plans, approvals and receipts"] --> Private["Private lifecycle evidence"]
  Fixture["Synthetic qualification fixtures"] --> Isolated["Fixture-only authority"]
  P5["P5 coordination and reservation state"] --> Private
```

Production release workflow, immutable publishing and runtime promotion slices are recorded. Dry-run source packaging writes versioned release output, not established historical/archive ownership. Synthetic fixture and private evidence must remain excluded from ordinary producer authority. No runtime source or operational state was changed.

## Inventory and profiles

All selectors are explicitly declared at [dev_storage_inventory.py L12–30](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/bbcc79c460cbcfb6bad2297a0aad4500321fe9e4/scripts/dev/lite/dev_storage_inventory.py#L12-L30). The ledger records each selector, metadata pattern and adapter dispatch. Selector roots are not equivalent to canonical ownership; e.g. coordinated-runtime selection under validation is not automatically security-assurance ownership. Longest canonical namespace recognition and noncanonical-child rejection are at [dev_storage_policy.py L207–219](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/bbcc79c460cbcfb6bad2297a0aad4500321fe9e4/scripts/dev/lite/dev_storage_policy.py#L207-L219). Exact profile selection comes from [dev_storage_profiles.py L44–122](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/bbcc79c460cbcfb6bad2297a0aad4500321fe9e4/scripts/dev/lite/dev_storage_profiles.py#L44-L122). The nine tuples are recorded below; all end-to-end paths remain open.

| Producer | Artifact class | Profile |
|---|---|---|
| browser-tests | deterministic-completion-summary | p4-small-completion-summary/v1 |
| browser-tests | sanitized-test-report-tree | p4-generated-tree/v1 |
| coordinated-runtime | runtime-cleanup-summary | p4-small-completion-summary/v1 |
| developer-tool-cache | managed-cache-generation-payload | p4-managed-cache-payload/v1 |
| pocketlab-lite.docs-playwright | deterministic-completion-summary | p4-small-completion-summary/v1 |
| pocketlab-lite.docs-playwright | sanitized-test-report-tree | p4-generated-tree/v1 |
| qualification-controller | controller-cleanup-summary | p4-small-completion-summary/v1 |
| security-assurance | sanitized-validation-summary | p4-small-completion-summary/v1 |
| source-packaging | developer-source-package | p4-managed-compressed-package/v1 |

Synthetic tree and compressed-file profile lanes remain separate; compressed-file fixture support is not managed source package authority.

## Existing findings and new census items

Preserve F001–F005 from the [canonical authority audit](developer-storage-r01-authority-audit.md). The checkpoint includes selected source trace for F001 namespace, F002 exact class/profile and endpoints, F003 accounting/measurement binding, F004 current external observation and SQLite fence, and F005 synthetic fixture admission isolation. Their complete callers and current qualification are not established.

- CENSUS-001: managed runtime persisted root identity conflicts with unqualified registry description. The census records the scoped correction; the runtime registry is not changed because [dev_storage_qualification_preflight.py L44–68](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/bbcc79c460cbcfb6bad2297a0aad4500321fe9e4/scripts/dev/lite/dev_storage_qualification_preflight.py#L44-L68) binds its digest. Remaining consumer/fingerprint impact and legacy semantics require reconciliation.
- CENSUS-002: four directly observed docs dependencies absent from registry declaration are recorded separately: child session, dev-scratch shell, docs Playwright config, admission. Full source-contract consumer and transitive graph work remains.
- CENSUS-003: historical archive writer not established. Preserve conservative status, no invented writer or justified exclusion.

These are census items, not new production authority findings or closure of previous F001–F005.

## Test source and future tooling

Six R01 fixture definitions in producer-paths cover nine direct class lanes: browser summary/report, docs summary/report, three component summaries, package and cache. Synthetic repository and mocked dependencies, including package Syft skip and mocked GitHub download, are not actual workload qualification. Exact fixture body, helper, parameterization, skip and reverse test graph are still open. No test is reported as passing.

`scripts/dev/lite/r01_source_census.py` is a read-only tracked Git object/AST checker and metadata discovery helper; `tests/dev/test_r01_source_census.py` is authored pure regression source. Future invocation: `task lite:dev:storage:p5:r01:source-census`. It deliberately fails closed on open rows. It is not executed or independently validated here, does not import operational modules, and is not a semantic exhaustiveness oracle. Full checker gate coverage and final reinspection remain open.

## Closure gates

| Gate | Checkpoint status | Evidence / outstanding |
|---|---|---|
| A-G01 | in_review | Actual current registry resolved; 14 declarations, 31 namespaces and eight nested overlaps recorded; semantic reconciliation remains open. |
| A-G02 | in_review | All 14 producer rows populated; no complete producer. |
| A-G03 | in_review | 71 declared relationships present; individual source disposition still open. |
| A-G04 | in_review | 52/52 declared blobs retrieved exact-size; semantic coverage not closed. |
| A-G05 | in_review | 297 initial candidate files; 56 in review, 241 pending; discovery universe not closed. |
| A-G06 | in_review | 1,283 lexical declaration candidates, reviewed graph regions; exhaustive executable symbol disposition pending. |
| A-G07 | in_review | 17 pinned entrypoint records; full entrypoint discovery pending. |
| A-G08 | in_review | Selected forward paths recorded; transitive closure absent. |
| A-G09 | in_review | Reverse callers and consumers not completely reconciled. |
| A-G10 | in_review | Selected policy, authority, accounting, admission, reservation and schedule seams; infrastructure review incomplete. |
| A-G11 | in_review | 17 selectors mapped to dispatch source; adapter bodies, negative paths and projection not fully closed. |
| A-G12 | in_review | Nine real producer/class/profile combinations recorded; end-to-end routes incomplete. |
| A-G13 | in_review | Two synthetic profile declarations recorded; unsupported combinations not exhaustively reconciled. |
| A-G14 | in_review | Selected artifact and lifecycle flows recorded; full producer-specific transitions pending. |
| A-G15 | in_review | 66 branch records; applicable predicate and propagation denominator unknown. |
| A-G16 | in_review | Selected authority relationships recorded; complete ownership/dependency closure pending. |
| A-G17 | in_review | Six direct fixture definitions, nine class lanes, Taskfile references; full fixture/test universe pending. |
| A-G18 | pending | Internal edge discovery remains open; unresolved count null, not zero. |
| A-G19 | in_review | Four additional docs relationships and historical writer gap recorded; unexplained omissions not closed. |
| A-G20 | pending | No source exclusion treated as complete; full region dispositions pending. |
| A-G21 | pending | External interfaces not fully dispositioned. |
| A-G22 | in_review | Three census items recorded with source evidence; complete finding/negative-path disposition pending. |
| A-G23 | in_review | Release CLI graph and census associations corrected; registry wording remains open due digest binding. |
| A-G24 | in_review | Populated ledger, five graph shards, seven discovery shards, registry census; not exhaustive. |
| A-G25 | in_review | Static checker, regression source and narrow Taskfile task authored, not executed; final completeness gate coverage unvalidated. |
| A-G26 | in_review | Both canonical documents linked; dedicated source census and handover record partial status. |
| A-G27 | in_review | Selected new code and source reinspection; exhaustive final reinspection not done. |
| A-G28 | in_review | Package B preparatory handover committed, explicitly blocked pending A closure. |
| A-G29 | pending | PR completion evidence not available; publish partial disposition in existing draft PR. |
| A-G30 | pending | Final publication metadata verified separately after ref update; no self-reference in this ledger. |

Final PR metadata must record the actual publication commit/tree separately, not within a self-referential source artifact.

## Continuation and rollback

See [Package B preparatory handover](developer-storage-r01-package-b-handover.md). Package B is blocked pending A completion. Packages C–F and Q remain pending. No merge readiness, runtime performance, filesystem safety, qualification or activation is implied. Resume from the exact ledger rows, not the number of commits or lexical candidates. Use reviewed non-force revert of only this increment's commits if needed; preserve all existing producer, authority and evidence state. No operational cleanup is part of this rollback.

## Superseding Codex continuation — R01-001-A source closure

The preceding sections are preserved as the historical continuation checkpoint. This section supersedes the earlier partial disposition for Package A only.

**R01-001-A SOURCE RECONCILIATION CLOSED — IMPLEMENTATION COMPLETE — INDEPENDENT VALIDATION PENDING.** This is source implementation closure only. It does not establish runtime qualification, checker execution, producer execution, external trust, native filesystem behavior, merge readiness, or overall R01 closure. R01-001-B through R01-001-F and Package Q were not started.

### Exact source identity and method

- Original reviewed baseline: `bbcc79c460cbcfb6bad2297a0aad4500321fe9e4` / `e54403fc36d0d4628fedaa7624e7a4fc3859abba`.
- Continuation source-contract checkpoint: `22bf8ad0053cb213f666efa83998d7646990c0db` / `08e4e95d024e36af4ae879977ed0489012dcb6c3`.
- The final normalized census review revision is the exact `source_revision.commit` and `source_revision.tree` recorded in `contracts/dev-storage/audit/r01-001-a/ledger.json`; the final publication commit is intentionally recorded externally after push.
- Main at continuation start: `d6815700eaad9ea829b48c7b60a762659264aabd` / `edbe75e36f6ac44e06076d951e537c8e0d3c72a2`.
- Analysis read tracked Git blobs as data, used AST/token/static path analysis, resolved imports and source paths to a fixed point, retained dynamic dispatch candidates, built forward/reverse relationships, and performed manual source reinspection. No producer, service, test, build, browser, security, qualification, or operational command was executed.

### A-C1 through A-C8 implementation checkpoints

| Stage | Implementation and evidence | Disposition |
|---|---|---|
| A-C1 | Reconciled local/remote/PR identities, prior 16-commit history, registry wording, docs dependencies, historical-archive writer claim and historical artifact status. | Source-reconciled |
| A-C2 | Expanded the 297-file candidate to a fixed-point universe including configured test roots, binary fixtures, imported helpers, lock/config sources and task/workflow references. | Source-reconciled; `discovery-07.json` |
| A-C3 | Reconciled all 14 producers, 31 namespaces, eight overlaps, 74 direct relationships and conservative historical-archive no-writer handling. | Source-reconciled; `registry-contract-census.json` |
| A-C4 | Built normalized bidirectional graph records, dynamic dispatch records, shared authority seams and external boundaries. | Source-reconciled; `graph-closure.json` |
| A-C5 | Reconciled selectors, adapters, real profiles, synthetic isolation, unsupported combinations, lifecycle routes and positive/negative branches. | Source-reconciled; selector/profile/lifecycle/branch artifacts |
| A-C6 | Reconciled R01 fixtures, helpers and regression source; preserved F001–F005 and CENSUS-001–005. | Source-reconciled; execution deferred |
| A-C7 | Implemented the v2 deterministic source-bound fail-closed checker and pure regression source; retained the narrow Taskfile task. | Implemented in source; not executed |
| A-C8 | Reconciled canonical documentation, normalized artifacts, 30 gate records and the actionable Package B handover. | Source-reconciled |

### Coverage reconciliation

| Evidence category | Prior checkpoint | Final denominator | Final disposition |
|---|---:|---:|---|
| Producers | 14 | 14 | 14 source-reconciled |
| Namespaces / overlaps | 31 / 8 | 31 / 8 | Complete registry and overlap records |
| Declared relationships | 71 | 74 | All direct relationships dispositioned |
| Unique declared source files | 52 | 52 | All direct identities bound |
| Applicable tracked files | 297 | 2,591 | All dispositioned; 1,930 are binary browser resources |
| Executable symbols | 1,283 lexical | 9,609 | All dispositioned |
| Source regions | 63 | 12,200 | All dispositioned |
| Entrypoints | 17 | 54 | All registry/config/task/package routes dispositioned |
| Forward / reverse edges | 122 / unknown | 28,111 / 28,111 | Bidirectional closure recorded |
| Dynamic dispatch | Not recorded | 914 | Candidate declarations retained |
| Branch predicates | 66 | 30,502 | All dispositioned; 3,101 conservative/negative |
| Selectors | 17 | 17 | All dispositioned |
| Real profiles | 9 | 9 | Exact tuples dispositioned |
| Synthetic profiles | 2 | 2 | Fixture-only isolation dispositioned |
| Regression definitions | 6 direct fixtures | 2,248 | Source definitions dispositioned; not executed |
| External boundaries | Not closed | 10 | All source boundaries dispositioned |
| Exclusions | Not closed | 3,516 | Every excluded path has exact reason/blob |
| Findings | 3 census items plus F001–F005 | 10 | All preserved and dispositioned |
| Unresolved internal edges | Unknown | 0 | Supported by graph closure, not inferred |

The authoritative counts are machine-readable in `ledger.json` and the referenced v2 artifacts. Earlier checkpoint values remain historical and are not final denominators.

### Producer closure summary

These counts are source relationships and static graph/branch records, not runtime execution or qualification.

| Producer | Direct relationships | Files | Forward | Reverse | Branches | Regression definitions | Disposition |
|---|---:|---:|---:|---:|---:|---:|---|
| `pocketlab-lite.docs-playwright` | 17 | 17 | 2,449 | 2,449 | 2,734 | 251 | Source-reconciled; later integration deferred |
| `qualification-controller` | 3 | 3 | 727 | 727 | 547 | 1 | Source-reconciled; P4 deferred |
| `coordinated-runtime` | 4 | 4 | 331 | 331 | 189 | 1 | Source-reconciled; coordinator deferred |
| `browser-tests` | 15 | 15 | 4,051 | 4,051 | 2,229 | 2 | Source-reconciled; browser execution deferred |
| `source-packaging` | 6 | 6 | 457 | 457 | 295 | 1 | Source-reconciled; package trust deferred |
| `production-release` | 2 | 2 | 21 | 21 | 66 | 0 | Source-reconciled; release execution deferred |
| `release-evidence` | 3 | 3 | 580 | 580 | 532 | 0 | Source-reconciled; promotion deferred |
| `security-assurance` | 5 | 5 | 313 | 313 | 233 | 1 | Source-reconciled; execution deferred |
| `developer-tool-cache` | 8 | 8 | 667 | 667 | 324 | 1 | Source-reconciled; generation deferred |
| `historical-archive` | 0 | 0 | 0 | 0 | 0 | 0 | Protected recognition-only route; no current writer |
| `p3-lifecycle-evidence` | 2 | 2 | 702 | 702 | 287 | 0 | Source-reconciled; P3 deferred |
| `p3-qualification-fixture` | 4 | 4 | 997 | 997 | 394 | 0 | Source-reconciled; fixture execution deferred |
| `developer-storage-maintenance` | 5 | 5 | 541 | 541 | 370 | 0 | Source-reconciled; P5 operation deferred |
| `unknown` | 0 | 0 | 19,113 | 19,113 | 23,655 | 1,979 | Conservative shared-source association; no authority inferred |

The `unknown` row is intentionally retained for shared infrastructure and unsupported/no-owner routes. It is not a producer success claim.

### Selectors, profiles, lifecycle and negative paths

All 17 selectors are recorded in `selector-profile-census.json` with declaration, adapter, dispatch, reverse-consumer and negative-path references. The nine real tuples remain exactly declared. The two synthetic tuples remain fixture-only and cannot promote to real producer authority. Unsupported producer/class/profile combinations are represented for all 14 identities.

The 51 routes in `artifact-lifecycle.json` map creation, owner/namespace binding, metadata, active/terminal/failure/interruption/cancellation treatment, derivative/original separation, current versus historical proof, references/holds, replacement and P2/P3/P4/P5 authority boundaries. These are source maps, not cleanup or deletion permissions.

`branch-census.json` records 30,502 predicates, including conservative handling for unknown, missing, invalid, mismatched, active, protected, unsupported and unavailable routes where the source expresses those conditions. Defects owned by B–E are findings/handover items, not Package A runtime implementation.

### Findings and source-contract corrections

- F001–F005 remain canonical findings. Their source routes are reconciled, while authority interaction, producer/coordinator integration, external trust/current proof and native filesystem corrections remain assigned to B–E.
- CENSUS-001 corrected the coordinated-runtime registry wording to match persisted/rechecked managed root identity; later qualification must bind the corrected registry and digest.
- CENSUS-002 added the four direct docs dependencies and expanded the source-contract schema bound from 16 to 24; transitive sources remain normalized in the graph.
- CENSUS-003 removed the historical-archive dry-run source relationship because `scripts/dev/release-dry-run.sh` is a versioned source-packaging route, not an established historical writer. The historical namespace remains conservative recognition-only.
- CENSUS-004 and CENSUS-005 record the expanded configured test roots and transitive helper/config/lock sources.

No accounting result grants approval, activation, qualification, deletion, lifecycle, trust, or filesystem authority. SQLite remains derived. Unknown is not zero; current proof is not historical proof; protected originals are not disposable derivatives; synthetic authority is not real producer authority.

### All A-G01 through A-G30 closure gates

Every gate below is a source-only disposition. The qualification boundary for every gate is **IMPLEMENTED IN SOURCE — NOT EXECUTED — INDEPENDENT VALIDATION PENDING**.

| Gate | Acceptance requirement | Evidence / record IDs | Status |
|---|---|---|---|
| A-G01 | Registry, namespace and overlap reconciliation | `registry-contract-census.json`; `coverage:registry` | Source-reconciled |
| A-G02 | Every registered producer, including unknown | `ledger.json` producer rows; `coverage:producers` | Source-reconciled |
| A-G03 | Every declared producer/source relationship | registry census relationships; `coverage:declared_relationships` | Source-reconciled |
| A-G04 | Every registry-declared source file | `discovery-07.json`; `coverage:source_files` | Source-reconciled |
| A-G05 | Applicable source universe discovered/dispositioned | fixed-point iterations and exclusions | Source-reconciled |
| A-G06 | Executable symbols and source regions | `discovery-07.json`; `coverage:source_regions` | Source-reconciled |
| A-G07 | Entrypoint discovery | ledger entrypoints; `coverage:entrypoints` | Source-reconciled |
| A-G08 | Transitive forward graph | graph forward edges; `coverage:graph` | Source-reconciled |
| A-G09 | Reverse callers/readers/consumers | graph reverse edges; `coverage:graph` | Source-reconciled |
| A-G10 | Shared infrastructure and authority seams | ledger authority seams; graph | Source-reconciled |
| A-G11 | Inventory selector and adapter routes | selector/profile artifact; `coverage:selectors` | Source-reconciled |
| A-G12 | Real exact producer/class/profile routes | selector/profile artifact; `coverage:real_profiles` | Source-reconciled |
| A-G13 | Synthetic and unsupported profiles | selector/profile artifact; `coverage:synthetic_profiles` | Source-reconciled |
| A-G14 | Artifact lifecycle source census | lifecycle artifact; `coverage:lifecycle` | Source-reconciled |
| A-G15 | Positive/negative branch propagation | branch artifact; `coverage:branches` | Source-reconciled |
| A-G16 | Ownership/dependency/reference/authority relationships | graph and ledger authority seams | Source-reconciled |
| A-G17 | Regression fixture/helper/task/workflow source | regression artifact and Taskfile | Source-reconciled; not executed |
| A-G18 | Zero unresolved applicable internal edges | graph and ledger unresolved count `0` | Source-reconciled |
| A-G19 | Zero unexplained applicable source omissions | source-universe exclusions and iterations | Source-reconciled |
| A-G20 | Explicit evidence for every exclusion | source-universe exclusions | Source-reconciled |
| A-G21 | External boundaries without operational execution | external-boundaries artifact | Source-reconciled |
| A-G22 | Findings/discrepancy reconciliation | F001–F005 and CENSUS-001–005 | Source-reconciled |
| A-G23 | Package A corrections or later-package assignment | registry/schema correction and finding ownership | Source-reconciled |
| A-G24 | Deterministic traceable machine-readable census | v2 artifacts and exact source/tree binding | Source-reconciled |
| A-G25 | Checker, regression source and narrow task integration | checker, regression source, Taskfile | Implemented in source; not executed |
| A-G26 | Canonical engineering documentation | census, authority, lifecycle, handover | Source-reconciled |
| A-G27 | Final manual/source reinspection | source contract, graph, branch, selector/profile passes | Source-reconciled |
| A-G28 | Actionable Package B handover without starting B | Package B handover continuation | Ready for separately authorized B |
| A-G29 | Existing draft PR updated | PR #668 continuation and committed links | Publication readback required |
| A-G30 | Exact publication metadata verified | post-push Git and PR readback | Publication readback required |

A-G29 and A-G30 are not fabricated in the committed census; their final remote fields are completed by the final publication readback and final report.

### Tooling and validation boundary

The v2 checker is read-only with respect to operational state, independent of producer imports, deterministic, source-bound and fail-closed. It detects stale identities, invalid ranges, duplicate identifiers, broken graph endpoints, missing reverse edges, pending internal dynamic records, profile conflation, unjustified exclusions, coverage drift, false closure, missing gates, missing producer associations, stale publication identities and protected-evidence conflation. Pure regression fixtures for those rules are authored in `tests/dev/test_r01_source_census.py`.

The checker, regression source and all product/test/qualification tasks were **not executed**. A later authorized validation session may run:

```bash
task lite:dev:storage:p5:r01:source-census
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_r01_source_census.py
```

Those commands are future instructions only. No product tests, qualification tasks, builds, linters, browsers, security scans, external services, Server Phone, NATS, SQLite, PM2, FastAPI, Caddy, trust provisioning, maintenance workload or CI intervention was performed here.

### Storage and evidence boundary

The census was generated in a bounded disposable analysis process from tracked Git blobs. The applicable source universe represented 199,593,320 logical bytes; the largest transient static-analysis process measured approximately 278 MiB RSS, a documented bounded exception justified by the configured browser fixture universe. The generated audit directory is approximately 114 MiB and is required continuation evidence, not a disposable cache.

No session-owned disposable product artifacts were created. No protected or unknown `.pocketlab-dev` evidence was removed. No archive was created and no NAS destination was mutated; useful/protected evidence remains preserved locally. No credentials, private paths or destination identifiers are present in this document.

### Package B handover and rollback

The [Package B handover](developer-storage-r01-package-b-handover.md) is updated for a separately authorized Package B session. It contains the exact source baseline, producer/source map, authority seams, selectors/profiles, negative paths, F001–F005, CENSUS-001–005, existing test source and explicit C–F/Q deferrals. Package B itself was not started.

Rollback is non-destructive: review and revert only the continuation commits on the feature branch if required. Do not reset, rebase, force-push, delete protected evidence, or alter `main`. Prior PR history and original source evidence remain preserved.

## Superseding R01-001-C through F continuation

The historical A census, counts and source identities remain preserved above.
Current C–F source continuity is represented without copying the large A
artifacts:

- `contracts/dev-storage/audit/r01-001-c/producer-integration.json` records
  actual route and coordinator regression source.
- `contracts/dev-storage/audit/r01-001-d/trust-preservation.json` records
  current-proof, package-review, migration, reference and preservation source.
- `contracts/dev-storage/audit/r01-001-e/filesystem-accounting.json` records
  native allocation, overlap, pressure and convergence source.
- `contracts/dev-storage/audit/r01-001-f/requirement-traceability.json`
  records requirements, findings, current blobs, regression associations and
  the deferred Package Q handover.

These current records do not extend the historical A/B validation results to
the newer source. New tests and tasks remain unexecuted.

## Exact Package A validation and Package B transition

Under explicit authorization, the narrow Package A checker was executed against
the combined continuation checkpoint and returned zero errors, zero open items,
`source_complete: true` and `unresolved_internal_edges: 0` with the established
14/31/74/2,591/9,609/12,200/54/28,111/28,111/30,502/17/9/2/2,248/10
denominators. The dedicated Package A checker regression source also passed
14 tests with six subtests. These results validate source-census consistency;
they do not qualify producer behavior or runtime operation.

The user-authorized next scope is now Package B. Its source implementation is
the exact authority interaction matrix at
`contracts/dev-storage/audit/r01-001-b/authority-matrix.json`, with checker,
pure regression source and narrow Taskfile integration. Package B closes 14
producer dispositions, 15 authority axes, nine real tuples, two synthetic
lanes, 481 unsupported real combinations, 36 negative paths and ten external
boundaries. F001–F003 are confirmed source corrections carried into the matrix;
F004 and F005 remain deferred to D and C. The eight pure B checker regressions
passed and the B checker returned zero errors. No producer, coordinator,
lifecycle, external trust, native filesystem, security, Server Phone or CI
operation was executed.

Package B source completion does not close overall R01-001, R01-016 or R01-026
and does not begin Packages C–F or Q. Independent Package B qualification and
later-package implementation remain separately authorized work.

## Final current continuation pointer

The preceding Package A/B transition language is historical. The current
authorized continuation is the C–F source record linked above; Package C, D, E
and F source implementation is now represented in their package reports and
compact audit records, while Package Q remains prepared and deferred. No new
regression or qualification command has been executed.
