# P4 Stage 2C — Standard qualification handover

Date: 2026-12-11. **PREPARED, NOT EXECUTED.** This handover is source-bound to the Stage 2B executable candidate. It does not grant qualification, execution authority, operational trust, or permission to execute Enhanced cases.

## Exact source and contract identity

| Property | Value |
| --- | --- |
| Stage 2B executable source | `20cdb05174479e193c79854daff23fcf5458d3d3` |
| Stage 2B executable tree | `934121fc5f3fbbf141501d908045b8b242b4717f` |
| Published documentation HEAD | `b6d93c7c2f5fd68b6db6d7b71f1f86bb82b1f887` |
| Published documentation tree | `979b233f2749cd39e48748c21523b08fa35b6cd0` |
| Contract fingerprint | `448a4bb37cdfb1d43debc006fed5a4bfafb0ddb64d8bceb3859e56fa87b2a7ef` |
| Selection-schema digest | `70674474ed380e90e5d68a3f53270b0740c175023313ac2788ad1f03e5df64a3` |
| Integration digest | `a74e017a6c13e5e4ae20557d50ba50ad7571972cf24c6b1dbf67f82f4ee9b275` |
| Authority flags | `execution_authorization=false`, `operational_trust=false`, `qualification_granted=false` |
| Reviewer | Existing automated development reviewer; not an independent human or operational authority |

The final documentation/reconciliation commit is a child of this executable source identity. Qualification evidence must bind to the exact source and tree used by the future run, not merely to the later documentation commit.

## Required preflight

Run from a clean checkout of the exact candidate using the repository Python environment:

```bash
cd /home/dj/pocket-lab-lite
git status --short --branch
git rev-parse HEAD
git rev-parse 'HEAD^{tree}'
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_dev_storage_p4_qualification.py
task lite:dev:storage:p4:c4:qualify
task lite:dev:storage:p4:c5:qualify
task lite:dev:storage:p4:c6:qualify
task lite:dev:storage:p4:c4-c6:qualify
```

The four Taskfile targets are read-only selectors. They must emit `PREPARED_FOR_STAGE2C_NOT_EXECUTED`, the exact source identity, catalog digest, expected receipt count and `formal_qualification: NOT_EXECUTED`. They are not substitutes for the formal case runner.

The current selector counts are 17 C4 rows, 35 C5 rows, 21 C6 rows and 39 rows for the complete applicable Standard inventory. The complete selection expects 39 case receipts. The authoritative catalog must be re-read at execution time; a count, digest, classification, source, contract or fixture drift is a hard stop.

## Applicable case inventory

The 39 Standard cases selected by the complete plan are:

```text
Q0-001 Q1-001 Q2-001 Q3-001 Q3-002 Q5-001 Q6-001 Q7-001 Q7-002
Q8-001 Q8-002 Q8-003 Q9-001 Q10-001 Q11-001 Q11-002 Q12-001
Q4-001 Q4-002 Q4-003 Q4-004
Q8-004 Q8-005 Q8-006 Q8-007 Q8-008 Q8-009 Q8-010 Q8-011 Q8-012 Q8-013
Q8-018 Q8-019
Q9-002 Q9-003 Q9-004 Q9-005 Q9-010 Q9-011
```

The first 17 rows are shared, protected-rejection or historical-compatibility requirements; the remaining 22 rows are producer-specific Standard requirements. The 20 Enhanced cases remain explicitly excluded:

```text
Q4-005 Q4-006 Q4-007 Q4-008
Q8-014 Q8-015 Q8-016 Q8-017 Q8-020 Q8-021 Q8-022 Q8-023
Q8-024 Q8-025 Q8-026 Q8-027
Q9-006 Q9-007 Q9-008 Q9-009
```

No command may reinterpret an Enhanced case as Standard or invoke an equivalent actual producer operation outside the catalog.

## Execution and evidence contract

Formal Stage 2C requires a separately reviewed and authorized run context using the existing infrastructure:

1. Bind the exact source HEAD/tree, contract fingerprint, catalog digest, run ID, fixture ownership and profile.
2. Preflight the bounded environment, resource limits, reservations, protected roots and process-cleanliness requirements.
3. Execute only the selected Standard cases through the existing case runner and existing P2/P3 lifecycle authority. Do not call producer or lifecycle helpers directly to bypass the runner.
4. For every case, retain the source-bound receipt, resource/reservation observation, independent before/after effect observation, journal lineage, recovery result, protected-rejection evidence where applicable, cleanup evidence and deterministic review record.
5. Use `scripts/dev/lite/dev_storage_case_runner.py` for the existing collect/sign/assemble contract, `dev_storage_case_evidence.py` for evidence validation, the existing C2/C3 authority and reviewer, and the existing aggregate verification path. A future Stage 2C implementation must supply the separately reviewed run orchestration and aggregate invocation; this Stage 2B selector intentionally does not execute them.
6. Reconcile all receipts, reservations, journals, recovery fences, manifests, source identity and cleanup before any disposition is considered.

Expected formal closure requires all 39 selected cases, no duplicate or substituted receipt, exact current source and contract identity, complete review records, independent effect/resource evidence, no unresolved reservation or journal state, no protected mutation, clean owned-process termination, and false authority flags. Any mismatch is `BLOCKED` or `UNQUALIFIED`, not a passing result.

## Workstream and gate requirements

| Workstream | Formal requirement | Stage 2B state |
| --- | --- | --- |
| C4 | Shared/protected Standard-compatible rows only; actual Q4-007/Q4-008 and Q8-014–Q9-009 Enhanced rows remain excluded. | Source and synthetic regressions validated; formal C4 qualification not executed. |
| C5 | Q4-001/Q4-002/Q4-003 plus applicable shared, lifecycle, recovery and protected-rejection rows. | Source and targeted regressions validated; formal Standard evidence pending. |
| C6A | Q4-004 plus package lifecycle/recovery and shared/protected rows. | Source and targeted regressions validated; formal Standard evidence pending. |
| C6B | No actual GitHub/PyPI cache publication, lifecycle or recovery operation in Stage 2C Standard. | Synthetic source regressions only; Enhanced actual qualification deferred. |

The canonical reconciliation records every C4-A01–C6B-A08 / S2B-C4-01–08 association and all 51 gate statuses. The gate status is evidence-specific: targeted regression, source-compatible, formal pending, Enhanced deferred, or protected—not a blanket qualification result.

## Environment, cleanup and archival gate

Use only an isolated, explicitly owned Dev-PC fixture with existing resource and process limits. Do not provision new privileged services, alter system security, access production devices/NAS contents, access live caches or active installations, or use operational signing material. Preserve raw/protected evidence and unknown consumers.

The post-qualification archive is a separate conditional action. It may begin only after a read-only verification confirms every applicable selected case is formally complete, source-bound, reviewed, reconciled and inactive, with no resumable or ambiguous run. The archive must preserve local originals, use the repository archive mechanism with `.partial`/no-clobber semantics, create a deterministic manifest and atomically copy only qualified referenced evidence. Failed, partial, blocked, quarantined, unknown, active or unreferenced records must stop the archive. At this Stage 2B boundary the prerequisite is not met, so no archive was created.

## Final disposition

- `FORMAL STANDARD QUALIFICATION: NOT EXECUTED`
- `ENHANCED QUALIFICATION: DEFERRED — UNQUALIFIED — FAIL-CLOSED`
- `EXECUTION AUTHORIZATION: FALSE`
- `OPERATIONAL TRUST: FALSE`
