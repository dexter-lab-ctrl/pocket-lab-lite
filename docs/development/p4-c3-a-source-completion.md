# P4 C3-A source continuation — 2026-12-10

**PARTIAL SOURCE IMPLEMENTATION — AUTHORED, NOT EXECUTED. C3 is not closed.**

Starting source `0da2d9506db3bb6b9654555f1f7722d2e4107524`, tree `86bcfb434f0c02f3aec09a10f7b9ae4db4ab30e0`.
Last executable source `8e179333bb0ec3e63c2b5838f9db2cc5abe1f157`, tree `4e14e8e3f9937c6b7237f0266e455cd5a1e3afec`.
Final publication identity is recorded in PR #667 Section 36, avoiding a self-referential hash.

## Authority and source-derived historical inventory

P2 stays advisory, P3 remains sole lifecycle execution/recovery authority, P4 remains producer integration and qualification authority. Existing signed schemas, catalog and C2 closure are not rewritten. Format families below are from repository source, not a claim that every historical artifact has been located or verified.

| Format family | Original context | Current source disposition |
|---|---|---|
| Qualification envelope v1 | Early source-unbound scenario digest envelope | Already-fenced historical recovery only, original signer/time. No imported authority from bare declarations; original supporting artifact formats not reconstructed. |
| Envelope v2 / case bundle v1 | Source-bound original commit/tree and producer scope | Original schema/catalog/profile/integration; complete signed receipt chain, manifest and bounded private bundle. |
| Receipt v1 | Descriptor/shared and older real cases | Original schema and case digest; legacy descriptor exception historical-only. |
| Receipt v2/v3 | Earlier observed real publication and resources | Original receipt schema, existing fixture/resource verification against original catalog. |
| Receipt v4 | Synthetic copy Q8-002/Q8-003 | Original schema, scope; Q8-003 exact virtual fixed-block semantics, not physical. |
| Receipt v5 | Real publication and preservation | Original schema, producer, artifact, fixture and preservation digests. |
| Receipt v6 | Real lifecycle effect/accounting | Original schema, original profile/classification, reservation and existing effect verifier. |
| Resource v1/v2/v3 | Sampled supervision, virtual fixed block, lifecycle accounting | Original receipt/catalog; pre-split strict verifier branch does not qualify Enhanced. |
| Activation v2 / imported checkpoint v3 | Existing activation and externally reviewed ordered history | Original event/key/time and retained signed anchor lineage. |
| Migration history v1, review v2, intent v1, reconciliation v1/v2, lineage v1 | Existing reviewed migration and local durable reconciliation | Original signed bytes unchanged; v1 local receipt compatibility constrained. |

Original Git objects are bounded via the existing Git helper; no historical Python import or execution. Historical fixture lane definitions and some nested validators still depend on current implementation; unsupported grammar and unproven evidence block. The inventory is partial for source-unbound provenance.

## Actual source changes

| File | Change |
|---|---|
| dev_storage_activation.py | Mandatory origin-linked receipt/intent/association/lineage, exact pending promotion, terminal readback; historical association requires actual bounded bundle digest; unsupported implementation or source-unbound migration denied. |
| dev_storage_case_evidence.py | Exact commit object/tree; original schema, catalog and profile reconstruction; original assurance classification; source-bound receipt validation; Q8-003 virtual path preserved. |
| dev_storage_trust_anchor.py | Required nonce-bound signed migration_origin and current checkpoint readback; older anchor responses fail closed. |
| dev_storage_anchor_service.py | Derive original terminal migration checkpoint from verified retained imported prefix; expose in signed response across later checkpoints. |
| dev_storage_c3_retained.py | Explicit private-root 22 historical C2 receipt readback against pinned digest set; no current authorization. |
| test_dev_storage_p4_trust_anchor.py | Digest binding negatives and real disk-backed SQLite restart/later revoke/replay regression. |
| test_dev_storage_p4_migration_continuity.py | Wrong origin, missing receipt and exact pending continuity regression. |
| test_dev_storage_p4_authority.py | Synthetic fixture adapted to original-source checks, existing cryptographic checks retained. |
| test_dev_storage_p4_c3_historical.py | Genuine original Git-object and bounded path rejection regressions. |
| Taskfile.yml | Added lite:dev:storage:p4:c3:historical; existing C3 regression task unchanged. |

Source files are under scripts/dev/lite or tests/dev as appropriate. All changes are SOURCE IMPLEMENTED — NOT EXECUTED, except broader requirements explicitly partial.

Commits:
- a4bd0230e39621efdc3689d041e9425f4c059e8c / 2b374bd34fb2684fd93fa218e95160013e69dfc9 — signed migration origin and local lineage.
- f23fa81c5eb00451840bd54d6fc9b38f1edd6c4f / 92fe4e14f9c0446d96310661304ef5587d090f99 — historical source-bound bundle verification.
- 8e179333bb0ec3e63c2b5838f9db2cc5abe1f157 / 4e14e8e3f9937c6b7237f0266e455cd5a1e3afec — retained readback and durable qualification fixtures.

The existing external anchor service signs its original migration origin alongside current and pending state. Local migration receipt/intent/association/lineage is required when that origin exists; exact predecessor/pending fields are checked and lineage promotion read back. Rotation retains the existing dual-signed independent approval. Coordinate client/service upgrade; no insecure legacy fallback.

Historical v2 association supporting_evidence_digests must equal the canonical digest of exactly one actual bundle in the existing content-addressed private store. The original bundle verifier subsequently verifies each receipt and its original source/scope/trust. V1 source-unbound proof and any other support type are blocked for migration; existing already-fenced historical recovery remains separate. A reviewed declaration is not proof of artifact readback.

The local signed-review-derived intent is required before terminal reconciliation. The offline external import API accepts the independent signed review and does not itself attest local durable intent persistence. This is an open source gap. Existing ordered atomic prefix import, predecessor checks, independent reviewer and exact retry mechanisms are reused.

```mermaid
flowchart TD
    H[Historical activation and retained bundle] --> G[Original Git objects and schemas]
    G --> A[Original source or exact reviewed association]
    A --> M[Ordered history and independent signed review]
    M --> I[Durable local migration intent]
    M --> T[Independent anchor offline import]
    I --> R[Local terminal reconciliation]
    T --> R
    T --> O[Signed current checkpoint and original migration origin]
    R --> L[Durable lineage]
    O --> L
    L --> V[Existing activation and recovery verifier]
    L --> B[Reject stale or conflicting state]
```

The diagram does not imply that the offline import can verify local intent persistence. Same-UID disk-backed qualification does not prove independent operational transport or protection against whole-state rollback.

## C2 preservation

Historical C2 closed at `3c30926389e370d1d5deb2a1a2431b70502abc47`, tree `a446557b64744ee7883d4f9e7bc0b3c705ff214f`: 22/22 actual cases, 22 released, historical 40 focused tests and 4 browser reporter tests. The catalog remains 59 cases, 39 Standard-classified (22 actual, 15 shared, one protected, one historical), 20 Enhanced, 20 scopes, eight lanes and eleven Q9 identities. No C2 signature, reservation architecture, P3 authority, policy or catalog identity changed. Enhanced deferred/unqualified/fail-closed.

New source modifies integration-bound files. Historical readback and targeted new-source regression are required; any current-source activation requires all exact-source cases for its applicable scope. Do not rerun all 22 merely to establish historical C2 closure; do not waive mandatory new-source cases.

## Reconciliation

| C3-A | Source disposition |
|---|---|
| 01 | Partial — source-unbound original support provenance incomplete |
| 02 | Implemented, not executed — original Git/schema/profile; historical fixture semantics partial |
| 03 | Partial — v2 bounded supporting bundle; v1/other support formats blocked |
| 04 | Implemented, not executed — historical admission does not grant new authority |
| 05 | Partial — signed review and local intent; offline import persistence attestation missing |
| 06 | Implemented, not executed — later checkpoint origin and lineage |
| 07 | Implemented, not executed — stale/conflict/replay guards; independent trust prerequisite |
| 08 | Partial — existing independent dual signature; broader later rotation matrix |
| 09 | Partial — exact reconciliation/disk reopen; all interruption seams not covered |
| 10 | Implemented, not executed — C2 history and profile separation |
| 11 | Partial — focused tests and readback; full adversarial/journal/review automation incomplete |
| 12 | Implemented, not executed — additive reconciliation and handover |

A1/A2/A4/A6/A8/A10: PARTIAL SOURCE. A3/A5/A7/A9: SOURCE IMPLEMENTED — NOT EXECUTED. All local qualification pending. Existing authoritative P4.1, P4.9, P4.10, Q3, Q6, Q12 and blocker 2/11 dispositions remain; see additive increment_9_c3_a_source_continuation in the existing ledger.

## Next qualification

Use [C3-B handover](p4-c3-b-codex-handover.md) for exact commands and remaining bounded source gaps. The readback tool verifies original signed receipts against a pinned public digest inventory and requires explicit private evidence root/index, original public keys and full original Git objects. It does not verify journal or review records. No tests, compilation, schemas, lint, CI, migration, rotation, anchor provisioning, docs generation or local qualification executed. Separate protected trust reference, pinned key and independent reviewer remain mandatory where applicable; never substitute a wholly local journal. No new persistent architecture, VM, operational signing, activation, merge, release, C4–C8 or Enhanced expansion.

Original Sections 1–35 and badges are archived verbatim in [historical PR body](p4-pr-667-history-at-0da2d950.md).
