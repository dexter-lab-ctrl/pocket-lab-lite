# Pocket Lab Lite | Developer Storage Lifecycle — Phase P4

[![Phase: C1–C3 partial source](https://img.shields.io/static/v1?label=Phase&message=P4-C1–C3%20partial%20source&color=2563eb&style=flat-square&logo=github&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/tree/ddcd8e7633d11da703207b0479ff39766ec86bd9)
[![Git: Existing feature branch](https://img.shields.io/static/v1?label=Git&message=Existing%20feature%20branch&color=64748b&style=flat-square&logo=git&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/tree/ddcd8e7633d11da703207b0479ff39766ec86bd9)
[![GitHub Actions: CI assessment deferred](https://img.shields.io/static/v1?label=GitHub%20Actions&message=CI%20assessment%20deferred&color=b45309&style=flat-square&logo=githubactions&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/actions)
[![Python: Source authored unvalidated](https://img.shields.io/static/v1?label=Python&message=Source%20authored%20unvalidated&color=3776ab&style=flat-square&logo=python&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_activation.py)
[![JSON Schema: Contracts authored](https://img.shields.io/static/v1?label=JSON%20Schema&message=Contracts%20authored&color=64748b&style=flat-square&logo=jsonschema&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-qualification-evidence.schema.json)
[![pytest: Tests authored - not run](https://img.shields.io/static/v1?label=pytest&message=Tests%20authored%20-%20not%20run&color=b45309&style=flat-square&logo=pytest&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/tests/dev/test_dev_storage_p4_authority.py)
[![Playwright: Managed mocked lane authored](https://img.shields.io/static/v1?label=Playwright&message=Managed%20mocked%20lane%20authored&color=64748b&style=flat-square&logo=playwright&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/playwright.managed.config.ts)
[![MkDocs: Generation pending](https://img.shields.io/static/v1?label=MkDocs&message=Generation%20pending&color=b45309&style=flat-square&logo=materialformkdocs&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/developer-storage-lifecycle.md)
[![GitHub: Draft - do not merge](https://img.shields.io/static/v1?label=GitHub&message=Draft%20-%20do%20not%20merge&color=b45309&style=flat-square&logo=github&logoColor=white)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/667)

## 01 — Executive disposition

**PHASE P4 — C1–C3 CONTINUATION: SUBSTANTIAL SOURCE IMPLEMENTATION PUBLISHED — NOT VALIDATED OR QUALIFIED.**

| Workstream | Current source disposition |
|---|---|
| C1 — Shared reference/lease authority | Exact P3 artifact and destination coordination plus multi-namespace readback authored. Remaining actual consumer/dependency and adversarial closure. |
| C2 — Independent evidence/resource accounting | One-cgroup measured before/operation/after and independently signed exact virtual allocation Q8-003 authored. Actual-producer effects/accounting, independent service resources and mount qualification remain. |
| C3 — Historical trust | Ordered atomic v3 migration, terminal reconciliation, bounded historical implementation reconstruction and independent rotation review authored. Unsupported legacy association and exhaustive history/recovery coverage remain. |
| C4–C8 | Remaining source engineering |
| Qualification and CI | NOT EXECUTED / DEFERRED — not assessed |
| New activation | Zero |

**9 forward-only commits, 34 changed files in this continuation; 25 authored subordinate cases, eight actual observation lanes, 20 partial real operation scopes.** Do not merge, release, activate or hand over for qualification-only. [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md) preserves the entire previous description. [Canonical source-reconciliation ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-source-reconciliation.json) and [Developer Storage Lifecycle](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/developer-storage-lifecycle.md) are the current authority.

---

## 02 — Verified baseline and publication

| Property | Verified GitHub metadata |
|---|---|
| Repository | `dexter-lab-ctrl/pocket-lab-lite` |
| Base branch | `main` |
| Feature branch | `feat/dev-storage-p4-producer-integration` |
| Starting continuation HEAD | [`e75a8290dfb966bc5ed411bcbc465d08e2b10a77`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/e75a8290dfb966bc5ed411bcbc465d08e2b10a77) |
| Final published HEAD | [`ddcd8e7633d11da703207b0479ff39766ec86bd9`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/ddcd8e7633d11da703207b0479ff39766ec86bd9) |
| Final tree | `6548cd935ca29de646e42da4cba0601ce3e05463` |
| Current main | [`8ee0453a8db88792c0cf6e17c0b3b0e5a93a7d57`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/8ee0453a8db88792c0cf6e17c0b3b0e5a93a7d57) |
| Continuation commits / files | 9 / 34 |
| PR total commits / files | 78 / 122 |
| Ahead / behind main | 78 / 0 |
| PR | Open, draft, unmerged |
| History | Forward-only; no rebase, squash or force update |

[Continuation comparison](https://github.com/dexter-lab-ctrl/pocket-lab-lite/compare/e75a8290dfb966bc5ed411bcbc465d08e2b10a77...ddcd8e7633d11da703207b0479ff39766ec86bd9) · [Full comparison](https://github.com/dexter-lab-ctrl/pocket-lab-lite/compare/8ee0453a8db88792c0cf6e17c0b3b0e5a93a7d57...ddcd8e7633d11da703207b0479ff39766ec86bd9) · [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md)

---

## 03 — Source authority and architecture

### C1–C3 architecture and authority boundaries

```mermaid
flowchart TD
  A[Registered producer / immutable artifact] --> B[Descriptor-bound identity and cooperative references]
  B --> C[Existing P2 advisory / P3 exact plan]
  C --> D[Existing capability and external trust admission]
  D --> E[Existing P3 executor / immutable lineage]
  E --> F[Independent bounded case observation]
  F --> G[Existing signed receipt and bundle contracts]
  H[External monotonic anchor] --> D
  I[Unknown readers or incomplete exact resource evidence] --> J[Protected / deny applicable authority]
```

C1 reuses receipt and cache lock domains; C2 adds only a narrowly bounded synthetic fixture/effect observer; C3 extends existing trust and activation authorities. No generic removal engine, second lifecycle manager, parallel registry or production-control-plane changes. All new code is unvalidated. Shared source foundations are partial rather than independent permission grants.

<details>
<summary>Previous cumulative engineering record (historical; current disposition above takes precedence)</summary>

Existing P2 advisory policy and P3 exact-plan manager remain authoritative. No independent generic deletion executor; no production runtime/UI/agent changes. New cache authority uses fresh registered producer identity, independently scoped admission, exact replacement binding, quarantine lineage, immutable receipts and shared recovery. All 20 case scopes remain partial and cannot issue new qualified activation.

</details>

### Continuation boundary

P3 remains the sole lifecycle executor and P2 remains advisory. The new allocation service is a bounded qualification-only virtual filesystem; it is not an independent lifecycle executor or a production runtime. The independent anchor remains authoritative; migration reconciliation and rotation review add denial gates rather than an alternate authority.

---

## 04 — Mandatory requirement reconciliation

All seventeen canonical P4 requirements, the twelve original blocker identities and Q0–Q12 remain in [Canonical source-reconciliation ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-source-reconciliation.json). No real scope is promoted to complete.

| Requirement group | Continuation contribution | Outstanding |
|---|---|---|
| P4.0, P4.8, P4.10 | Exact artifact/destination/recovery locks; multi-artifact read transaction | Cross-producer dependencies and actual participant closure; C7 |
| P4.1, P4.11, P4-Q, P4-R1/R4 | Q8-003 signed exact virtual allocation; one cgroup; ordered historical trust and independent rotation review | Actual producer effects/resources, legacy source association, exhaustive cases; C8 |
| P4.2–P4.7, P4.9, P4-R2/R3 | Existing derivative observations now share common coordination; no new mutation rights | C4–C6 actual ownership, consumers, effects and sensitivity/retirement closure |
| Q0–Q12 | 25 authored cases; Q8-003 synthetic scope only | All 20 real operation scopes still partial |

Prior detailed requirement history: [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md). Current file/function/case-level mappings: [Canonical source-reconciliation ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-source-reconciliation.json).

---

## 05 — Registered producers and capabilities

### C1 producer/consumer coverage

| Observation lane | Integrated source | Remaining boundary |
|---|---|---|
| Managed documentation | Existing summary publication lock and shared derivative readback | Supported raw/retained-component readers and writers (C5) |
| Managed browser | Existing report/summary authority, shared view and readback | Retained report/child consumers and external sessions (C5) |
| Validation evidence | Existing component copy-only summary/view | Audit/investigation and additional eligible assurance derivatives (C5) |
| Compressed source package | Existing package authority inherits shared view/readback | Promotion/release/package consumers (C6) |
| GitHub-release cache | Shared namespace/generation lock, ordered compare/replacement | Actual external readers/installer dependencies (C6) |
| PyPI wheelhouse | Same shared cache scope and replacement lineage | Wheelhouse consumers/active installation closure (C6) |
| Qualification controller | Existing cleanup-summary view/readback | Actual retained components/consumer authority (C4) |
| Coordinated runtime | Existing cleanup-summary view/readback | Actual service/keep-root/recovery authority (C4) |

Only supported current derivative/readback paths are integrated. Unowned, raw, production and unresolved external domains remain protected. Shared leases do not prove global closure.

<details>
<summary>Previous cumulative engineering record (historical; current disposition above takes precedence)</summary>

Docs/browser: deterministic summary and sanitized report tree, copy-only archive/restore/recover. Controller/runtime: cleanup summary, not actual component authority. Assurance: validation summary, not all eligible derivatives. Source package: actual compressed artifact copy-only archive/restore/recover. Cache: exact fresh reusable payload archive/quarantine/retire/restore/recover authored, no active grants; ordinary caches and proof environments protected. Synthetic P3 fixture authority preserved.

</details>

### Continuation reader boundary

All existing actual Q4 observation lanes now share a bounded namespace/artifact read transaction across their selected publications. This is not proof of unmanaged reader absence and does not change any capability grant. C4–C6 actual consumer and retained-component hooks remain required.

---

## 06 — Managed browser and documentation lifecycle

The shared `SummaryAuthority.reference_status` and `facts` projection applies to existing managed summary and report derivative authorities. The readback uses shared namespace and artifact locks. Existing upstream ownership and gated-child rules remain. C5 still must integrate actual supported docs/browser consumers, retained artifacts and publication/recovery paths.

<details>
<summary>Previous cumulative engineering record (historical; current disposition above takes precedence)</summary>

Existing dedicated Linux subreaper and protected raw report boundaries preserved. Complete eligible retained components, reader/hold closure and interrupted operation cases remain required.

</details>

## 07 — Qualification controller and coordinated runtime

Existing controller/runtime cleanup summaries inherit the reference view. Their actual retained components, runtime service dependencies and keep-root protection are **not** replaced by summary evidence. C4 must integrate actual component authority and independent effects; same-UID process-reference checks do not prove global reader closure.

<details>
<summary>Previous cumulative engineering record (historical; current disposition above takes precedence)</summary>

New [scripts/dev/lite/dev_storage_run_quiescence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/41e17a2076a33a4094263a71564ec90129fddf28/scripts/dev/lite/dev_storage_run_quiescence.py) adds bounded same-UID process-reference observation after existing shutdown; uncertainty preserves owned roots. Q4-007 observes actual controller prepare/retained cleanup with exact first-parent baseline; Q4-008 observes actual isolated runtime retained cleanup. No promotion, production or arbitrary root deletion. Actual eligible component inventory, authority, effects and recovery remain unfinished. The guard does not prove global reader closure.

</details>

## 08 — Security assurance and validation derivatives

Existing sanitized validation summary derivative is within the common view/readback path. Raw assurance output remains protected. C5 must implement exact eligible derivative, audit/investigation and publication consumer closure.

<details>
<summary>Previous cumulative engineering record (historical; current disposition above takes precedence)</summary>

Existing actual validation-summary observation preserved. Other eligible sanitized assurance derivatives, audit/investigation reader integration and interrupted publication recovery remain source blockers.

</details>

## 09 — Managed compressed source-package lifecycle

Existing compressed package copy-only authority inherits the shared view and readback. This does not prove package release/promotion references or real archive/restore qualification. Complete C6 package consumers, exact resource accounting and independent lifecycle effects remain.

<details>
<summary>Previous cumulative engineering record (historical; current disposition above takes precedence)</summary>

Existing exact compressed package authority, independent classification, pinned source/tree and SBOM verification, copy-only operations preserved. Promotion and consumer closure, full resource admission and independently observed actual archive/restore/recovery remain incomplete.

</details>

## 10 — Developer tool cache lifecycle

### C1 cache protection and coordination

[scripts/dev/lite/dev_storage_fs.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/e75a8290dfb966bc5ed411bcbc465d08e2b10a77/scripts/dev/lite/dev_storage_fs.py) defines `descriptor_lease` and `ordered_artifact_leases`. [scripts/dev/lite/dev_storage_receipts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/e75a8290dfb966bc5ed411bcbc465d08e2b10a77/scripts/dev/lite/dev_storage_receipts.py) and [scripts/dev/lite/dev_storage_cache_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/e75a8290dfb966bc5ed411bcbc465d08e2b10a77/scripts/dev/lite/dev_storage_cache_coordination.py) reuse the same kernel flock primitive. [scripts/dev/lite/dev_storage_cache_payload.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/e75a8290dfb966bc5ed411bcbc465d08e2b10a77/scripts/dev/lite/dev_storage_cache_payload.py) shares namespace and sibling reader leases; [scripts/dev/lite/dev_storage_cache_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/e75a8290dfb966bc5ed411bcbc465d08e2b10a77/scripts/dev/lite/dev_storage_cache_authority.py) orders replacement sibling writers, preserves existing reverse holds and validates inbound binding. Unresolved external closure now keeps cache `reference_complete=false` and reference status protected; no operation scope is activated. Existing cache 513-member, 256 MiB file, 2 GiB total limits and seven-day grace remain. No automatic retirement. C6 must prove actual active consumer and promotion closure; do not replace the shared foundation or weaken the fail-closed state.

<details>
<summary>Previous cumulative engineering record (historical; current disposition above takes precedence)</summary>

New [scripts/dev/lite/dev_storage_cache_payload.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/41e17a2076a33a4094263a71564ec90129fddf28/scripts/dev/lite/dev_storage_cache_payload.py) and [scripts/dev/lite/dev_storage_cache_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/41e17a2076a33a4094263a71564ec90129fddf28/scripts/dev/lite/dev_storage_cache_authority.py): fresh GitHub and PyPI payload ownership, descriptor readback, exact later compatible replacement comparison, explicit sealed replacement binding and durable reverse hold. Distinct `managed-cache-generation-payload` / `p4-managed-cache-payload/v1` profile (513 members incl. root; 256 MiB/file; 2 GiB total). Shared manager supports separate archive, quarantine, retire, restore, recover admission source. Verified archive, matching quarantine lineage and seven-day retirement grace required. No whole-generation deletion, ordinary installer/legacy cache adoption or proof-environment retirement. Complete active/external readers and lifecycle/recovery cases remain mandatory.

</details>

## 11 — Operation profiles, execution and historical recovery

### C1 exact plan integration and C7 dependency

[scripts/dev/lite/dev_storage_references.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/e75a8290dfb966bc5ed411bcbc465d08e2b10a77/scripts/dev/lite/dev_storage_references.py) creates a versioned, non-persisted shared view of owner/workspace/root/profile/run, existing hold and reference digests. [scripts/dev/lite/dev_storage_summary_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/e75a8290dfb966bc5ed411bcbc465d08e2b10a77/scripts/dev/lite/dev_storage_summary_authority.py) includes its digest in P2 facts, hence existing P3 exact plan/re-admission material. The existing execution manager and immutable lineage remain authoritative. Reader/writer and hold writers coordinate through the shared descriptor primitive. Domain/namespace/sibling order is authored; a complete destination/recovery/global multi-resource hierarchy and all reader/writer hooks are not. Unknown closure and cache mutation remain fail-closed. C7 must complete shared execution and fenced recovery after remaining C1 and producer work.

<details>
<summary>Previous cumulative engineering record (historical; current disposition above takes precedence)</summary>

Capability-specific cache qualification, immutable replacement binding and exact shared plan/lineage integrate with original historical recovery path. Full fault injection, independent actual operation receipts, cross-producer concurrency and historical trust/source transitions remain incomplete.

</details>

### Continuation — exact source and destination lock ordering

- P3 manager plan/approve/apply/recover now coordinate the domain, namespace, exact artifact/replacement identities and external provider/internal quarantine and restore destinations.
- Local provider readback takes a shared lease; mutators take exclusive leases and recheck provider association. The recovery path uses the same hierarchy and original exact-plan admission.
- Qualification readback holds all selected namespaces and artifacts together, rejects aliases by device/inode and rechecks the pathname association.
- Unknown readers remain protected; complete durable cross-producer dependency coverage and fault/alias/recovery regressions remain.

---

## 12 — Independent qualification and trust infrastructure

### C2 — One resource scope and exact virtual filesystem allocation

Q8-002 and Q8-003 before/operation/after commands are separately gated into one delegated Linux cgroup with cumulative elapsed/output budgets and original parent-held baseline. Actual Q4 publication lanes use the same observer pattern.

Q8-003 introduces a separate-UID Linux qualification-only fixed-block FUSE allocation filesystem. Each committed mutation and exact virtual data/inode high-water update share a SQLite transaction. Sparse blocks, staging role transfers, retained unlinked inodes and hard limits are explicitly modeled. The independent signed challenge protocol fixes mount identity, candidate, case/run, reviewed scope and allocation key. Version 2 resource evidence carries signed baseline and frozen terminal proof, verified by the receipt verifier and re-read before independent signing.

| Metric | Authored bound |
|---|---|
| Data/inode charge | 4096 bytes |
| Temporary / staging incremental limit | 64 MiB each |
| Archive/restore incremental limit | 128 MiB |
| Aggregate incremental limit | 256 MiB |
| Virtual capacity / inode count | 4 GiB / 8192 |
| Virtual minimum reserve | 2 GiB / 4096 inodes |
| Host backing capacity | 4 GiB startup, sampled 2 GiB / 4096 inodes during mutations |

The exact measure is **committed virtual filesystem allocation**, not host physical disk allocation. Unsupported normal filesystems retain v1 unavailable-exact receipts. The independent service itself and underlying physical backing are not included in the exact case attribution. No FUSE installation/mounting/provisioning or qualification occurred. Actual producer-specific operation effects and resource accounting remain open.

### C3 — Historical trust and recovery

- Independently reviewed history yields deterministic v3 initial trust, rotation and activation/revocation checkpoints. Entire ordered prefix and signed review commit atomically; the ledger reconstructs the prefix and rejects incompleteness/change. Exact-current retry is idempotent.
- The local sealed terminal migration receipt binds exact external state, original source/tree and reviewed history. New admission/rotation and historical recovery are gated on reconciliation when the current external checkpoint is a migration checkpoint.
- Original Git integration/profile values are reconstructed using a bounded, restricted known-expression grammar without executing historical code. Unsupported historical forms and digest-only records remain blocked from new migration.
- New rotation prepare/commit requires an independently signed offline review of the exact dual-signed event, old public key, current checkpoint and review time. Exact pending/committed retry is retained.
- Existing historical authorization remains separate from new activation. No anchor provisioning, review signing, actual migration or rotation occurred.

Independent service/signer and mount prerequisites: [Developer Storage Lifecycle](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/developer-storage-lifecycle.md). Prior detailed trust and resource history: [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md).

---

## 13 — Qualification and regression source

| Case / regression | Continuation disposition |
|---|---|
| Q3-001/002 | Ordered atomic historical replay, prefix tamper/rollback, independent rotation review and exact retries authored |
| Q6-001 | Shared exact multi-namespace/artifact reader transaction and writer/duplicate alias contention authored |
| Q8-002 | Measured before/operation/after copy observation in one delegated cgroup |
| Q8-003 | **New:** independently signed exact virtual allocation proof for synthetic P3 archive/restore; not real producer qualification |
| Q11-002 | Resource verifier and original Git schema/integration/profile association source extended |
| Q4-001–008 | All eight actual publication observation lanes preserved; measured before/after collector |

Existing case IDs and all twenty partial real operation scopes remain unchanged except Q8-003 association. Targeted and comprehensive Taskfile regression source now includes `tests/dev/test_dev_storage_p4_allocation_fs.py`. New tests cover sparse/transient high-water, role transfer, unlinked open file, budget rollback, signed proof replay/tamper and backing reserve failure. **25 cases authored; zero executed.** Full C8 coverage and independent execution remain.

[Case catalog](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-qualification-cases.json) · [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md)

---

## 14 — Original twelve blocker categories

The original blocker IDs remain authoritative; none is globally closed. [Canonical source-reconciliation ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-source-reconciliation.json) records the exact remaining source requirements.

| ID | Updated source contribution | Remaining source |
|---:|---|---|
| 1 | Q8-003 signed virtual peaks; one-cgroup observers | Actual producer effects/attribution, full service and host accounting |
| 2 | Ordered v3 migration, sealed local reconcile, original Git bindings, independent rotation consent | Legacy association, unsupported history formats, comprehensive adversarial interruption source |
| 3 | Exact artifact/destination coordination and multi-namespace readback | Complete supported actual dependency/consumer closure and alias/recovery coverage |
| 4 | Managed docs/browser copy derivative read transaction | C5 retained and external consumer closure |
| 5 | Controller observation coordination | C4 actual component authority/effects |
| 6 | Runtime observation coordination | C4 actual services/keep-root/recovery |
| 7 | Package copy derivative source/destination coordination | C6 promotion/sensitivity and actual effects |
| 8 | Validation-summary coordinated readback | C5 eligible raw-to-derivative/consumer closure |
| 9 | Ordered cache source/replacement and readback | C6 active/installed/external reader closure |
| 10 | Protected cache lifecycle, ordered destination locks | C6/C7 actual safe retirement and effects |
| 11 | Shared P3 exact-plan locks, measured synthetic and historical trust source | C7 actual coordinated recovery and adversarial cases |
| 12 | 25 authored subordinate cases | C8 complete exact scope coverage |

All remain partial, not executed or validated. [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md) preserves previous detailed twelve-blocker reconciliation.

---

## 15 — Session commit ledger

### Continuation commits (forward-only)

| Commit | Responsibility |
|---|---|
| [`2bb8cdfa`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/2bb8cdfaba119d21d68dd98ff29dc55a78b76edf) | P3 exact artifact and destination leases |
| [`8399a321`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/8399a321a1f360476c18c0b23e3c41fe51774bf5) | Ordered atomic migration and local reconciliation gate |
| [`af2a71f1`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/af2a71f180205c90f2b138bd1d9e3a740ced8837) | Aggregate measured fixture observers |
| [`44d9acd1`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/44d9acd1ac839ffb9ce617534b8f4d648e2f5f99) | Bounded exact virtual allocation filesystem |
| [`6d977bab`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/6d977bab355ae698a14d31100dae2c5c5b81388b) | Independent signed allocation service |
| [`9b25318c`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/9b25318c09f7434c40a2642dcca53b4d91f475a9) | Q8-003 collector/receipt integration |
| [`98700715`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/9870071503a4cc1029c2247054b4278a5c9d91cf) | Historical source binding and independent rotation consent |
| [`950ef08a`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/950ef08ad1b399df9399288097259c5a9203a91b) | Multi-artifact read transaction and accounting contracts |
| [`ddcd8e76`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/ddcd8e7633d11da703207b0479ff39766ec86bd9) | Canonical reconciliation, prerequisites and prior PR preservation |

[Continuation comparison](https://github.com/dexter-lab-ctrl/pocket-lab-lite/compare/e75a8290dfb966bc5ed411bcbc465d08e2b10a77...ddcd8e7633d11da703207b0479ff39766ec86bd9). Prior six continuation commits and complete earlier history: [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md).

---

## 16 — Changed-file ledger

### Continuation changed-file inventory (34 distinct files)

| Path | GitHub comparison status |
|---|---|
| [`Taskfile.yml`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/Taskfile.yml) | modified |
| [`contracts/dev-storage/p4-allocation-proof.schema.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-allocation-proof.schema.json) | added |
| [`contracts/dev-storage/p4-anchor-rotation-review.schema.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-anchor-rotation-review.schema.json) | added |
| [`contracts/dev-storage/p4-qualification-case-bundle.schema.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-qualification-case-bundle.schema.json) | modified |
| [`contracts/dev-storage/p4-qualification-case-catalog.schema.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-qualification-case-catalog.schema.json) | modified |
| [`contracts/dev-storage/p4-qualification-case-receipt.schema.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-qualification-case-receipt.schema.json) | modified |
| [`contracts/dev-storage/p4-qualification-cases.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-qualification-cases.json) | modified |
| [`contracts/dev-storage/p4-source-reconciliation.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-source-reconciliation.json) | modified |
| [`contracts/dev-storage/p4-synthetic-copy-observation.schema.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-synthetic-copy-observation.schema.json) | modified |
| [`contracts/dev-storage/p4-trust-anchor-checkpoint.schema.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-trust-anchor-checkpoint.schema.json) | modified |
| [`docs/development/developer-storage-lifecycle.md`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/developer-storage-lifecycle.md) | modified |
| [`docs/development/p4-pr-667-history-at-e75a8290.md`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md) | added |
| [`scripts/dev/lite/dev_storage_activation.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_activation.py) | modified |
| [`scripts/dev/lite/dev_storage_allocation.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_allocation.py) | added |
| [`scripts/dev/lite/dev_storage_allocation_fs.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_allocation_fs.py) | added |
| [`scripts/dev/lite/dev_storage_anchor_service.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_anchor_service.py) | modified |
| [`scripts/dev/lite/dev_storage_archive.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_archive.py) | modified |
| [`scripts/dev/lite/dev_storage_authority.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_authority.py) | modified |
| [`scripts/dev/lite/dev_storage_cache_authority.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_cache_authority.py) | modified |
| [`scripts/dev/lite/dev_storage_case_evidence.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_case_evidence.py) | modified |
| [`scripts/dev/lite/dev_storage_case_runner.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_case_runner.py) | modified |
| [`scripts/dev/lite/dev_storage_execution.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_execution.py) | modified |
| [`scripts/dev/lite/dev_storage_provider.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_provider.py) | modified |
| [`scripts/dev/lite/dev_storage_real_case.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_real_case.py) | modified |
| [`scripts/dev/lite/dev_storage_recovery.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_recovery.py) | modified |
| [`scripts/dev/lite/dev_storage_references.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_references.py) | modified |
| [`scripts/dev/lite/dev_storage_summary_authority.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_summary_authority.py) | modified |
| [`scripts/dev/lite/dev_storage_synthetic_case.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_synthetic_case.py) | modified |
| [`scripts/dev/lite/dev_storage_trust_anchor.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/scripts/dev/lite/dev_storage_trust_anchor.py) | modified |
| [`tests/dev/test_dev_storage_p4_allocation_fs.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/tests/dev/test_dev_storage_p4_allocation_fs.py) | added |
| [`tests/dev/test_dev_storage_p4_authority.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/tests/dev/test_dev_storage_p4_authority.py) | modified |
| [`tests/dev/test_dev_storage_p4_cache_coordination.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/tests/dev/test_dev_storage_p4_cache_coordination.py) | modified |
| [`tests/dev/test_dev_storage_p4_case_runner.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/tests/dev/test_dev_storage_p4_case_runner.py) | modified |
| [`tests/dev/test_dev_storage_p4_trust_anchor.py`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/tests/dev/test_dev_storage_p4_trust_anchor.py) | modified |

Full cumulative PR inventory: [Files changed](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/667/files). Previous detailed session file ledger: [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md).

---

## 17 — Documentation and historical records

[Developer Storage Lifecycle](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/developer-storage-lifecycle.md) and [Canonical source-reconciliation ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-source-reconciliation.json) reflect current source and operational boundaries. [Previous complete PR description](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/docs/development/p4-pr-667-history-at-e75a8290.md) preserves the complete previous professional PR description; prior historical records remain immutable. Generated outputs and exact-head CI reconciliation remain pending independent qualification. No generation was performed.

---

## 18 — Validation restrictions, rollback and Dev-PC synchronization

**Source-only restriction preserved.** No compilation, tests, static/schema checks, qualification, real lifecycle work, CI inspection/remediation, trust/allocator provisioning, signing, actual migration, rotation, activation, Server Phone or NAS access, release or merge. Source rollback uses reviewed forward revert commits; never roll back an independently advanced trust state.

Dev-PC synchronization only; preserve local work and stop if fast-forward is unsafe:

```bash
cd ~/pocket-lab-lite
git status --short --branch
git fetch origin --prune
git switch feat/dev-storage-p4-producer-integration
git merge --ff-only origin/feat/dev-storage-p4-producer-integration
git rev-parse HEAD
git status --short --branch
git log -10 --oneline
```

Expected HEAD: `ddcd8e7633d11da703207b0479ff39766ec86bd9`. Do not merge into main, run qualification or enable authority.

---

## 19 — Final disposition

**PARTIAL SOURCE IMPLEMENTATION PUBLISHED — NOT VALIDATED OR QUALIFIED.**

| Gate | Disposition |
|---|---|
| C1 | Exact shared coordination and readback authored; remaining actual dependency/consumer and adversarial closure |
| C2 | Signed exact synthetic virtual allocation path authored; actual-producer accounting/effects and end-to-end qualification remain |
| C3 | Ordered migration/local reconciliation and independent rotation consent authored; unsupported legacy association/history formats and comprehensive interruption cases remain |
| C4–C8 | Source engineering remaining |
| Qualification | Pending |
| New activation | Zero |
| PR #667 | Open, draft, unmerged |
| Qualification-only Codex handover | Not yet ready |

No scope-complete or production-ready claim. [Canonical source-reconciliation ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/ddcd8e7633d11da703207b0479ff39766ec86bd9/contracts/dev-storage/p4-source-reconciliation.json) is the current reconciliation authority.

---

## Current takeover addendum — C1–C3 update

The historical snapshot above remains preserved as the record at `ddcd8e76`. This addendum records the subsequent single-agent takeover work; it does not rewrite the historical disposition or promote any P4 scope to qualification or activation. The live PR description and its nine badges are the current publication-status surface for PR #667.

### Verified source disposition at `21ded50d3c3bf1599941ed351dc9e70280633ec8`

| Workstream | Current source update | Mandatory boundary that remains |
|---|---|---|
| C1 — Consumer and durable reference closure | Supported producer/readback paths now carry exact producer, run, artifact, generation, profile and workspace identity through durable direct/reverse dependency records and consumer-session leases. Package classification/writer participation, managed tool resolution and executable/path identity guards use the existing coordination domains. | The complete supported consumer graph, unknown external readers, filesystem alias/mount transitions and exhaustive changed-reference/interrupted-publication recovery remain protected or incomplete. Cache retirement remains fail-closed. |
| C2 — Actual producer resources and effects | All eight Q4 publication lanes retain independently observed publication evidence; v5 preservation rejects an empty/incomplete baseline. Whole-case cgroup/resource evidence, bounded synthetic fixed-block allocation proof and read-only exact P3-fixture effect observation are regression-covered. | Publication is not lifecycle-effect evidence. Actual producer archive/restore/quarantine/retirement/recovery effects, exact physical/backing-store allocation and independently attributable service resources remain unsupported. Q8-003 remains synthetic only. |
| C3 — Historical source and trust continuity | Historical source association, bounded legacy-expression reconstruction, ordered external migration, durable intent, terminal reconciliation and later-checkpoint continuity are bound to exact reviewed identities. Malformed, incomplete, stale, conflicting and ambiguous evidence fails closed. | Broader historical formats, complete independently reviewed association evidence, exhaustive interruption/replay coverage and operationally administered rotation/migration remain open. Historical association never grants activation. |

### Dev-PC evidence and operational boundary

- The existing local Temurin JDK `/home/dj/.local/share/pocketlab/jdks/temurin-17.0.20.1+1` was verified as `17.0.20.1` and used for the Java-dependent repository checks.
- The bounded P3 regression suite passed `175` tests and the bounded P4 regression suite passed `138` tests. The final full readiness gate recorded `20/20` passing gates at `e4619d861b8040c234a3a3f2e509f69216bed5c8`; the subsequent source corrections were rechecked with focused lifecycle/docs tests, including `74` documentation-browser tests on `21ded50d`.
- No production Server Phone or NAS operation, privileged infrastructure provisioning, real independent signing, trust migration, qualifier rotation, activation, release or merge occurred. PR #667 remains open, draft and unmerged.

The canonical reconciliation ledger remains authoritative for all 17 requirement identities, all 12 blocker categories, Q0–Q12, the 25 subordinate cases, the 20 registered real operation scopes and the eight actual producer publication lanes. C1–C3 remain a partial implementation with mandatory source blockers; C4–C8 and independent operational qualification remain separate outstanding work.


## Increment 1 C1-A addendum — actual consumer and durable dependency closure

This record is appended to the preserved historical PR description. It does
not overwrite the `ddcd8e76` snapshot or promote the PR to qualification,
activation or merge.

### Source disposition

The Increment 1 source commit is
[`31d73d4f7b6b1f497622b67575fd69cf39a1f453`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/31d73d4f7b6b1f497622b67575fd69cf39a1f453).
The bounded C1-A source closure covers the source-derived Q4-001 through
Q4-008 consumer census:

| Boundary | Implemented behavior |
|---|---|
| Actual entry points | `dev_storage_real_case.readback` and `preserved_artifacts` now use stable consumer identities and hold `consumer_read_leases` across the descriptor-bound read window. |
| Durable identity | The dependency authority persists exact producer/run/artifact/generation/profile/workspace endpoints, direct/reverse projections and acquisition-bound release lineage. |
| Transactions | Nested sessions receive unique acquisition instances; multi-artifact acquire/release transactions are bounded, durable and protective when partially committed. |
| Completeness | Publication alone is incomplete. `reference_coverage` is an explicit bounded-cooperative fact; unknown/unmanaged readers remain protected. |
| P3 integration | `Manager._dependency_reasons` and recovery preparation consume the status projection without setting execution authorization or adding a lifecycle executor. |
| Safety | Registry reads validate schema, immutable IDs, semantic endpoint identity, lineage, transaction state, capacity and tamper evidence under one snapshot. |

The canonical source census is
[`p4-consumer-census.json`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/31d73d4f7b6b1f497622b67575fd69cf39a1f453/contracts/dev-storage/p4-consumer-census.json).
It preserves the eight real publication lanes and explicitly states that
unmanaged readers, aliases/mount transitions and broader lifecycle closure
are outside this bounded integration.

### Targeted Dev-PC validation

| Command or check | Result |
|---|---|
| `task lite:dev:storage:p4:c1:regression` | `62 passed` |
| `task lite:dev:storage:p4:qualification:static` | compile passed; `5 passed` |
| dependency authority | `15 passed` |
| producer and real-readback paths | `40 passed` |
| P3 execution and recovery | `31 passed` |
| contract JSON parsing | 4 documents parsed |
| Temurin JDK | `/home/dj/.local/share/pocketlab/jdks/temurin-17.0.20.1+1` — `17.0.20.1` |

These are focused source/development checks. The broad
`task lite:docs:generate`, `task lite:docs:check` and `task lite:check`
gates are intentionally deferred to the final documentation/gate increment;
no generated projection is claimed here. C1-B alias/mount and interruption
recovery, C2/C3 closure, C4–C8 engineering and independent operational
qualification remain open. PR #667 remains open, draft and unmerged.

## Increment 2 C1-B source update — 2026-12-07

This preserved PR-history record supplements the earlier C1-A entry; it does
not rewrite the historical baseline at `ddcd8e76`.

The bounded C1-B source commit is
[`1084b2098b74f3d27dbbf0513a111c236eaa852e`](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/1084b2098b74f3d27dbbf0513a111c236eaa852e).

The shared C1-B implementation closes the bounded filesystem and reference
recovery source scope. Coverage assertions are now bound to the executable
source-derived consumer census and its contract digest, so arbitrary
participant lists cannot establish `reference_complete`. Durable consumer
transaction phases persist acquisition preparation, active consumption,
release preparation and terminal release, with exact process start, group,
session and boot identity. Uncertain or prepared transactions remain
protective across process restart; process-only PID disappearance is not
accepted as terminal proof.

Descriptor-bound consumers now verify owner root identity, parent continuity,
mount/device/inode lease ordering, final descriptor identity and alias
rejection. Existing P3 exact-plan re-admission and recovery observations bind
the current dependency snapshot digest, so changed reference facts invalidate
stale approval rather than being silently reused.

Focused evidence for this increment is `69 passed` in the bounded C1 task,
`7 passed` in the new C1-B regression module, `175 passed` in the serial P3
regression task and `13 passed` in the actual readback/effect suites. The local
Temurin JDK is available at
`/home/dj/.local/share/pocketlab/jdks/temurin-17.0.20.1+1` and reports
`17.0.20.1`. The Increment 2 contract defers local docs generation/check and
the broad `task lite:check`; no operational qualification, activation,
production operation, merge or release was performed.

The eight Q4 lanes, Q0–Q12 cases, seventeen requirement identities and twelve
blocker categories remain preserved. C2-A, C3, C4–C8, independent
qualification and operational approval remain separate work.

## Increment 3 C2-A source update — 2026-12-07

This addendum preserves the historical PR snapshot and the Increment 1 and
Increment 2 records above. It records the forward-only C2-A implementation that
started from feature HEAD
`b06df9fa8fac64bf43dec17736447dc0e744ce60`. The implementation source was
validated at `2737fa27fc0a52662c8a42bf145fd0514e28a9e6` with tree
`46861356a84a221f01ae0a88c95a51d0264fc37d`, before this authored-record
addendum was committed.

### C2-A source result

The source now supplies a narrowly scoped, signed qualification-only execution
context bound to the exact case, registered producer scope, profile, operation,
source revision, contract digest, artifact generation and private isolated
workspace. It is single-use, expiry checked, production-root rejecting and
cannot grant production activation. Ordinary production admission and the P2
and P3 safety boundaries remain unchanged.

The existing P3 manager remains the lifecycle executor. The actual lifecycle
adapter invokes the registered producer, performs descriptor-bound readback,
records source-derived bounded reference coverage, captures an independent
baseline, obtains qualification-scoped plan/approval, executes P3 and captures
independent terminal state. The observer now distinguishes publication from
operation-specific archive, restore, quarantine, retirement and recovery
effects, binds exact plan/approval/receipt lineage, and compares a complete
protected-artifact preservation envelope before and after the operation.

The qualification catalog retains all original cases and adds executable
actual-lifecycle bindings `Q8-004`–`Q8-027` plus recovery bindings
`Q9-002`–`Q9-011`. The eight actual producer lanes and twenty registered
operation scopes remain represented. Unsupported raw security evidence,
unknown-reader, production-cache, retained-artifact and production-runtime
transitions remain protected. C2-B resource and allocation evidence is a
separate required interface, not implied by lifecycle-effect success.

### Actual Dev-PC evidence

A fresh independent clone executed the real `security-assurance` producer for
a sanitized validation summary and then the existing P3 archive operation in
an isolated private fixture. The run produced publication digest
`d56bfd3db9065d6ee10ba0338bf25257f3334a9b96a7d8fd949b63ce5e6f354c`, plan
`2ff1e124b7b985f81b60649b2643f66e213400a77a8a6c03b2afa2c64ed16d26`, approval
`19692e98e80a2f4a369d1202243f8679502f6a1b12a53cf47d3d01c901e577a1`, terminal
outcome `completed` / `archive_published`, and independent observation digest
`3cdebe1a9324f2dc2ec48de6a62b3cb58763fcda13406b7c595845ccbe06d891`.
No production root, Server Phone, NAS, real release storage, operational
signing key, activation or external trust authority was used.

The implementation and focused regressions establish the bounded source
integration, but this record does not claim every actual lane, mutation
variant, interruption boundary or operational qualification. Those remain
explicitly classified in the canonical reconciliation ledger. Local generated
documentation and the broad final gate remain deferred by the increment
contract.

## Increment 4 C2-B source update — 2026-12-07

This record preserves the earlier `ddcd8e76` snapshot and the Increment 1,
Increment 2 and Increment 3 records. It records the forward-only C2-B work
starting at feature HEAD
`f9d1bf8cd5a9e4a651ce941d36aa49d82527ad69`; it does not rewrite the prior
C2-A partial disposition.

### Source result

The actual lifecycle case runner now carries a dedicated, versioned actual
accounting scope through the existing producer/P3/effect path. The scope binds
the exact case, qualification run, source commit/tree, producer/profile,
operation, private workspace, artifact generation, cgroup resource identity,
initial and terminal filesystem state, and independently observed lifecycle
effect. The final resource record is emitted only after accounting finalization
and terminal effect verification. Historical resource versions and synthetic
Q8-003 exact virtual allocation remain compatible and semantically separate.

The supported actual accounting boundary is descriptor-bound local `ext4`
filesystem block observation for the private producer-state,
temporary/staging and archive/restore roots, with initial/final inventories and
sampled transition high-water peaks. It is not a device-level physical proof,
continuous peak proof, metadata/journal proof or shared-service attribution.
Those claims are explicitly unavailable without an independently reviewed
backing boundary and are rejected rather than guessed. Evidence output is
outside the exact filesystem allocation boundary because draft construction
occurs after accounting finalization; cgroup output and capacity observations
remain separate safeguards.

The implementation does not alter P2/P3 admission, C1 reference protection,
qualification-only authority, production activation or independent signer
boundaries. It does not provision cgroups, FUSE, quota, mounts, allocation
services or physical backing infrastructure.

### Development validation

The final serial focused results were C2-B `34 passed`, C1 `69 passed`, P3
`175 passed`, P4 `163 passed`, static qualification compile plus `5 passed`,
and `229` contract JSON files parsed with schema metaschema validation. The
new C2-B tests cover finalized accounting, independent terminal readback,
tampering and physical/service fail-closed behavior, actual-lifecycle v3
resource requirements and preservation of Q8-003 synthetic semantics.

The fresh actual-producer accounting path was not executed because the Dev-PC
does not expose the required delegated writable case cgroup to the unprivileged
runner. The source path fails closed with
`P4_CASE_RESOURCE_DELEGATION_REQUIRED`. No historical C2-A receipt or actual
producer run is reused as C2-B evidence. Physical backing allocation,
independent service attribution, all-lane actual accounting, interrupted
accounting recovery and independent operational qualification remain
unvalidated or protected as applicable.

### Current disposition

**INCREMENT 4 — C2-B PARTIAL IMPLEMENTATION — MANDATORY C2 SOURCE/VALIDATION
BLOCKERS REMAIN.** Shared C2 is not closed: the bounded source integration and
regressions pass, but delegated whole-case resource execution, independent
physical/service attribution and the remaining actual-producer lifecycle and
recovery coverage are not established. C3 and C4–C8 remain separate work.
Local `task lite:docs:generate`, `task lite:docs:check` and `task lite:check`
remain deferred by the increment boundary. PR #667 remains open, draft and
unmerged; no operational qualification, activation, merge, release, Server
Phone, NAS or production operation occurred.

## Increment 4 C2-B blocker continuation — 2026-12-08

This forward-only continuation preserves the preceding C2-B partial
disposition. It records targeted corrections made after the first C2-B
validation pass; it does not convert unavailable infrastructure or unexecuted
actual-producer cases into qualification evidence.

The descriptor-bound actual accounting scope now includes the case-owned
evidence-output root and requires independent terminal readback of producer,
archive/restore, evidence and qualification-context roots. Finalization binds
the exact lifecycle action, artifact identity, source/destination state,
member digest and destination identity in addition to the existing plan,
approval/receipt and effect digests. The resource scope consumes the same
monotonic case deadline used by the collector, and new case evidence records a
whole-case elapsed bound without claiming that the collector or signer has
been placed inside the delegated child cgroup.

`p4-independent-accounting-proof/v1` is now an executable verifier boundary
for a future separately administered physical-backend or service-resource
authority. It requires a trusted authority key, exact case/source/tree,
producer/generation, lifecycle receipt/effect, resource scope and backing
boundary binding; incomplete, self-declared, mis-bound and replayed proofs
are rejected. The current Dev-PC has no authorized physical backing or
independent service authority, so no physical or service proof was produced.

The focused C2-B task passes `38` tests; serial C1, P3 and P4 regressions pass
with `69`, `175` and `167` tests respectively; static qualification passes
compilation plus `5` tests; and `230` contract JSON files parse with `59`
schema metaschemas valid. A fresh actual-producer accounting case remains
blocked by the unavailable delegated writable case cgroup. Full collector and
signer resource enforcement, independent physical/service attribution,
all-lane actual lifecycle/accounting execution, interrupted recovery and
independent operational qualification remain open. Local broad generation and
`task lite:check` remain deferred; PR #667 remains open, draft and unmerged.

## Increment 4 C2-B blocker continuation — 2026-12-08 (boundary and authority correction)

This continuation records the next forward-only correction without rewriting
the preceding partial disposition. The reviewed qualification context now
accepts a separately trusted accounting-authority identity only after exact
public-key and boundary validation. Signer readback requires the same authority
binding, and lifecycle accounting binds the exact artifact generation in both
the qualification context and independent effect evidence.

The actual resource contract now distinguishes
`delegated_child_processes_only` from `complete_case_boundary`. Lifecycle
qualification rejects the former, so a child-only cgroup cannot be presented
as complete whole-case CPU, memory, process, deadline or output enforcement.
The accounting verifier also rejects missing, self-declared, replayed or
mis-bound physical/backing-store and service-resource proofs. No privileged
cgroup, physical backing boundary or independent service authority was
provisioned on Dev-PC.

The current focused validation is `40` C2-B tests, `69` C1 tests, `175` P3
tests, `170` P4 tests, static compilation plus `5` tests, `231` contract JSON
files parsed with `60` schema metaschemas valid, and `10` direct actual-accounting
fixture tests. A fresh actual-producer accounting run remains unexecuted because
the required delegated writable case cgroup is unavailable; complete-case
resource enforcement, physical/service attribution, broader actual-lane and
interrupted recovery execution, and independent operational signing remain
unvalidated or protected. Broad local generation and `task lite:check` remain
deferred; PR #667 remains open, draft and unmerged.

## Increment 4 C2-B source-closure continuation — 2026-12-08

This forward-only record preserves both preceding C2-B partial dispositions
and records the completion-order corrections required before shared C2 can be
described as source-closed. It does not promote development evidence to
independent operational qualification or production activation.

The prepared-reference path now performs read-only exact publication readback
without sampling the mutable lifecycle reference registry while its durable
read leases are held. An incomplete actual-accounting snapshot is reduced to
the schema-valid historical resource shape, or omitted, rather than emitting a
v3 record with v1 semantics. Qualification-scoped summary restore admission
is bound to the exact restore action. The bounded C2 Taskfile selection now
includes the existing C2-A effect and qualification suites, so the carry-forward
gate cannot pass while those tests are omitted.

The fresh isolated `security-assurance` path then executed both sides of the
supported copy boundary through the actual producer and existing P3 manager:
Q8-012 archive produced `archive_published`, and Q8-013 consumed that exact
archive lineage and produced `restore_published`. Both receipts carried
`pocketlab-lite.p4-case-resources/v3` with `complete_case_boundary`, independent
descriptor-bound filesystem accounting and operation-specific effect
readback. Q8-013 also passed test-key signer readback. The test key is not an
independently administered operational authority.

These results close the shared source path for the supported bounded local
accounting boundary. Physical backing allocation, metadata/journal attribution,
independent service resources, enforcement-grade continuous filesystem peaks,
broader lane execution, interrupted mutation/recovery execution and independent
operational qualification remain explicitly unvalidated, protected or blocked
by their stated prerequisites. Q8-003 remains synthetic virtual allocation
evidence and cannot satisfy those physical claims. Local broad documentation
generation/checks and `task lite:check` remain deferred by the increment
boundary.

The fresh exact-head run used source `7d784048265212febf411e548428561eb9d145e1`
and tree `52fe44f74309309f0adfb1a36d4cad355d5625b7`. Q8-012 archive and Q8-013
restore both finalized `pocketlab-lite.p4-case-resources/v3` evidence under
`complete_case_boundary`; their sampled aggregate incremental peaks were
`303104` and `270336` bytes respectively. The archive and restore operation
identities, effect observations, producer generation, preservation readbacks
and test-key signer readbacks were exact-bound and verified. The authoritative
record remains limited to the supported local ext4 accounting boundary and
does not claim physical backing, metadata/journal, shared-service or
independent operational qualification.

## C2 remaining source continuation — dedicated accounting protocol (unvalidated)

Starting HEAD `7cb6cd3f9cbc5661308ba64db4a89f546d3b6e0a`, tree `63883edba08f93e030bb8df12d7f03860267dd95`. Added an independently signed begin/recover/finish transaction interface, reviewed mount/storage and exact case binding, exclusive category peak semantics, capacity and reserve rejection, residual allocation/process rejection, and terminal replay/conflict handling. Local sampled ext4 blocks and synthetic Q8-003 remain separate. Legacy terminal-only proofs cannot satisfy mandatory allocation-time enforcement. The existing case runner rejects mandatory physical/service cases before collection because no independent transport is provisioned. The interface is not a quota implementation or evidence of operational enforcement.

The transaction verifier is a source building block, not completed C2 closure: protected trust and external transport, durable service journal, complete terminal receipt/approval/preservation readback, dual physical/service proof composition, broader actual producer interruption/recovery cases and operational qualification remain prerequisites. No production capabilities activated. No tests, CI, builds, generators or qualification executed. Focused source test task: `task lite:dev:storage:p4:c2:authority:regression` (deferred).
