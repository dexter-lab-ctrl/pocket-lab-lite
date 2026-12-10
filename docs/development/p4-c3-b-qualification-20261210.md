# POCKET LAB LITE — P4 C3-B BOUNDED QUALIFICATION RECORD

Date: 2026-12-10

Status: `PARTIAL` — C3 is not closed. Source-bound historical receipt readback and bounded development migration/rollback checks passed. Supporting review/journal reconciliation and independently administered operational trust remain incomplete or blocked.

This record is a sanitized reconciliation. Private evidence roots, private keys, raw receipts, SQLite copies and raw logs are not committed here.

## Repository identities

The synchronized session started clean at:

| Identity | HEAD | tree |
| --- | --- | --- |
| Session start / C3-A published parent | `a18e5cf75c8050b3e3a4d257c6511c8a8ceca324` | `4fb4b5eea913b65b7d5d8f02dc4bacc8070ff5e6` |
| C3-A source baseline | `0da2d9506db3bb6b9654555f1f7722d2e4107524` | `86bcfb434f0c02f3aec09a10f7b9ae4db4ab30e0` |
| C3-A executable source | `8e179333bb0ec3e63c2b5838f9db2cc5abe1f157` | `4e14e8e3f9937c6b7237f0266e455cd5a1e3afec` |
| Original Standard C2 executable | `3c30926389e370d1d5deb2a1a2431b70502abc47` | `a446557b64744ee7883d4f9e7bc0b3c705ff214f` |
| C3-B executable source before this continuation | `3b604085981b08e8fa628b76f92fea99c312756d` | `588b2291701ec86f18d7b2ee00cf07cf2e03ad65` |
| C3-B executable source after targeted continuation | `46eab83602e9b39a245fc97908d44886d726a6c0` | `236563fc46d6266bc81d9fd7750e293a06e0711d` |

The C3-A published parent was verified against the requested branch and remote before the source commit. The C3-B executable candidate is the source-correction commit above; this record is its documentation-only publication child.

## Targeted source correction

The historical Standard catalog contains an intentionally partial reviewed scope: it represents the 22 explicitly retained Standard cases, not a current complete qualification scope. The verifier previously applied the current complete-coverage rule to that historical catalog and blocked valid source-bound readback.

The candidate adds an explicit `historical=True` path to `required_cases`. It is used only by historical bundle/receipt verification and retained C2 readback. Current case collection, activation and authority callers retain the complete source-coverage requirement. A focused regression proves both behaviors: historical partial scope resolves 20 reviewed cases, while current admission still raises `P4_QUALIFICATION_CASE_COVERAGE_INCOMPLETE`.

The continuation also added optional, read-only retained-review and SQLite-journal verification to `dev_storage_c3_retained.py`. The default receipt-only command remains deliberately false for both flags. When explicit private review and copied journal roots are supplied, the verifier binds review identity fields to each receipt, checks SQLite integrity and journal identity, checks stored binding digests and terminal payloads, and evaluates each snapshot independently. It never rewrites or unions evidence.

This bounded continuation adds three targeted corrections. Historical supporting
bundles now fail closed at the bundle boundary when any receipt has a different
source, run or binding identity. Local migration intent is read back after its
durable no-clobber write before any external import may proceed. Retained
journal verification now rejects reservations that are not referenced by the
22 selected receipts. These changes do not make source-unbound v1 migration
eligible, repair retained evidence, or provide independent transport trust.

Changed files:

- `scripts/dev/lite/dev_storage_case_evidence.py`
- `scripts/dev/lite/dev_storage_activation.py`
- `scripts/dev/lite/dev_storage_c3_retained.py`
- `tests/dev/test_dev_storage_p4_c3_historical.py`
- `tests/dev/test_dev_storage_p4_trust_anchor.py`
- `tests/dev/test_dev_storage_p4_authority.py`

No production activation, operational signing, operational rotation, service provisioning or architecture expansion was added.

## Retained Standard C2 evidence

The pinned `increment_8_c2_standard_closure` digest inventory was used to build a separate private index with exactly these 22 case IDs:

```text
Q4-001, Q4-002, Q4-003, Q4-004,
Q8-004, Q8-005, Q8-006, Q8-007, Q8-008, Q8-009, Q8-010, Q8-011,
Q8-012, Q8-013, Q8-018, Q8-019,
Q9-002, Q9-003, Q9-004, Q9-005, Q9-010, Q9-011
```

The original public-key provenance was read from the prior reviewed C2 records. No private key was read or copied. The selected receipts were checked against the original C2 executable HEAD/tree, the pinned per-case digests, the historical schemas and catalog, the reconstructed original profile/integration binding, the original signer identity and terminal `released` reservation state.

Command:

```bash
timeout 900 .venv/bin/python scripts/dev/lite/dev_storage_c3_retained.py \
  --evidence-root "$EVIDENCE_ROOT" --index "$C3_INDEX"
```

Result: `VERIFIED`, 22/22 receipt entries, elapsed 14.96 seconds. The report retained the deliberate boundaries `execution_authorization=false`, `current_source_qualification=false`, `journal_verified=false` and `review_records_verified=false`.

An independently selected disposable SQLite snapshot was then opened read-only, without a write-capable initializer or SQLite immutable mode. The read-only check returned `integrity_check=ok`, 22 journal rows and 22 `released` rows. Receipt-level checks returned 22/22 digest, signature, historical-schema, source/tree and terminal-release matches.

The supporting records are not complete enough for a full historical-evidence PASS:

- 20/22 retained review records match the receipt identity fields.
- Q8-008 has a retained review with a different qualification run/workspace.
- Q9-003 has no retained matching review record.
- The exact copied journal has 22 rows and 22 released states, but only 15/22 receipt-to-reservation bindings are correct: Q8-008 and Q9-003 reservation IDs are absent, and five Q9 rows bind to another case ID. A separate live copied snapshot has Q8-008 correctly bound but binds Q9-003 to Q8-008; it does not repair the exact snapshot.

Those discrepancies remain `BLOCKED` evidence, not substituted or repaired records. A prior session record contains temporary Q8-008/Q9-003 review inputs, but those files are not retained review evidence and were not promoted or reconstructed into the private root.

## Bounded execution results

All commands below ran sequentially against the executable candidate source commit and used the pinned repository `.venv`.

| Requirement | Command or identity | Result | Elapsed |
| --- | --- | --- | ---: |
| Affected-module compilation | `python -m py_compile` on the nine requested files | `PASS` | 0.12 s |
| Contract schema checks | 13 requested Draft 2020-12 schemas plus reconciliation JSON parse | `PASS` | 0.52 s |
| Historical C3 lane | `timeout 600 task lite:dev:storage:p4:c3:historical` | `PASS`, 14 tests | 1.29 s |
| C3 regression lane | `timeout 600 task lite:dev:storage:p4:c3:regression` | `PASS`, 31 tests | 6.27 s |
| Direct C2 compatibility regressions | five requested modules | `PASS`, 37 tests | 3.02 s |
| Disk-backed anchor/interruption subset | three requested tests | `PASS`, 3 tests | 0.76 s |
| Retained C2 receipt readback | `dev_storage_c3_retained.py` with the private 22-entry index | `PASS`, 22 receipts; deliberate journal/review false flags | 14.94 s |
| Retained review/journal verifier | explicit private review root and exact copied SQLite snapshot | `PARTIAL`, reviews 20/22; exact journal binding 15/22 | 14.83 s |

No `task lite:check`, `task lite:docs:check`, full suite, broad browser build, heavy scan, documentation generation or continuous CI polling was run.

## Migration, continuity, rollback and rotation

The existing C3 regression and focused disk-backed tests exercised real disposable SQLite and in-process Ed25519 exchanges. They are development qualification, not independent transport or operational assurance.

Verified development observations include:

- source-bound v2 historical reconstruction and genuine original Git-object checks;
- missing original Git object and incorrect original tree rejection;
- partial historical scope acceptance without widening current admission;
- missing, mutated or substituted supporting evidence rejection in the signed-association tests;
- historical admission remaining separate from current privilege and activation;
- durable local intent before import/reconciliation and exact retry after restart;
- ordered external-prefix atomicity, including an interruption that leaves no partial imported prefix;
- later-checkpoint predecessor/origin continuity and conflicting checkpoint rejection;
- stale, conflicting, divergent, wrong-workspace, replayed and missing-reference fail-closed paths;
- valid dual-signed development rotation, wrong-authority/signature/review/predecessor and replay rejection;
- external commit-response loss followed by exact migration and rotation retry;
- local intent readback after private-directory reopen before external import;
- rejection of source/run/binding-substituted supporting bundles and unreferenced journal reservations;
- historical generation verification after revocation;
- interrupted rotation resuming only the exact event.

The full requested interruption and later-rotation matrix was not established. In particular, the tests do not constitute independently administered transport qualification, and no operational anchor state, signer, client UID or service was provisioned. The existing migration and administrator CLI surfaces were therefore not invoked with invented review or association values.

Local anti-rollback rejection is verified for the exercised disposable state. It cannot prove the independently protected operational property that a party restoring every local trust reference and all local state to the same older snapshot is detectable by an external authority.

## C3-B gate assessment

| Gate | Assessment | Evidence boundary |
| --- | --- | --- |
| B1 Historical source and format compatibility | `PASS` for the bounded source-bound v2 path | 22 historical receipts, original Git objects, schemas, catalog and reconstructed binding verified; source-unbound v1 and unsupported forms remain blocked. |
| B2 Supporting-evidence integrity | `BLOCKED` | Receipt integrity is 22/22, but Q8-008/Q9-003 review evidence and seven exact-snapshot reservation bindings do not reconcile. |
| B3 Historical admission/current privilege separation | `PASS` development | Historical readback reports no execution authorization/current qualification; authority regressions pass. |
| B4 Ordered migration/exact intent | `PASS` development-bounded | Review-before-intent, ordered transaction, atomic prefix and exact retry seams pass in disposable fixtures. |
| B5 Durable reconciliation | `PARTIAL` | Local disk reopen and reconciliation paths pass; independent offline-import proof of local durable intent remains absent. |
| B6 Later-checkpoint continuity | `PASS` development-bounded | Superseded migration origin, later checkpoint, predecessor and missing-lineage rejection tests pass. |
| B7 Anti-rollback rejection | `PASS` local development | Stale/conflicting/divergent local states reject; external anti-rollback assurance is not claimed. |
| B8 Replay/conflicting-transition protection | `PASS` development-bounded | Exact idempotent retry and conflicting/replayed transition cases pass. |
| B9 Reviewed rotation/historical key continuity | `PARTIAL` | Dual-signed disposable rotation and historical-generation checks pass; full adversarial matrix and independent trust review remain unavailable. |
| B10 Interruption/exact recovery | `PARTIAL` | Selected intent, SQLite-prefix, reconciliation and rotation interruption seams pass; all requested boundaries were not covered. |
| B11 Standard C2 compatibility | `PASS` for targeted compatibility | 37 new-source compatibility tests pass; original C2 closure remains at its original executable source and was not requalified as current. |
| B12 Enhanced separation | `PASS` | Enhanced C2 remains `DEFERRED — UNQUALIFIED — FAIL-CLOSED`; no Enhanced cases or infrastructure were run. |
| B13 Qualification evidence completeness | `BLOCKED` | Private receipt readback is complete, but review/journal reconciliation is incomplete and independent transport evidence is absent. |
| B14 Required independent operational trust | `BLOCKED` | No independently administered UID, transport, operational signer, trust service, rotation or activation was performed. |

Because B2, B5, B9, B10, B13 and B14 remain incomplete or blocked, C3 is not closed.

## Remaining source defects and limitations

The following remain explicit source or qualification work, not implied by the passing bounded tests:

- Original source-unbound supporting-artifact provenance remains fail-closed and unqualified.
- Full original historical fixture and nested-verifier semantics remain only partially reconstructed.
- Offline administrator import still lacks independent proof of local durable-intent persistence.
- The full adversarial later-rotation and interruption matrix remains incomplete.
- Automated retained journal/review verification is now implemented and fail-closed, but it correctly reports the currently retained evidence as incomplete: two review records do not reconcile and seven exact-snapshot reservation bindings do not reconcile.
- Independent transport and operational trust qualification remain required before any current activation claim.

Original Standard C2 remains historically closed at `3c30926389e370d1d5deb2a1a2431b70502abc47` / `a446557b64744ee7883d4f9e7bc0b3c705ff214f`, with its 22/22 historical cases, 7/7 documentation and browser/security/package evidence, 40 focused historical regressions, four browser reporter regressions, 59 total cases, 39 Standard cases and 20 Enhanced cases preserved as separate evidence. No old signature was transferred to current qualification. Q8-003 remains virtual proof, not physical enforcement.

Enhanced C2 remains deferred and no C4–C8 work was started.

## Cleanup and residual state

After process-quiescence review, the two exact marker-owned disposable qualification roots used for the receipt index and read-only journal snapshots were removed with no residual path. No persistent process was left running. Retained evidence roots, retained SQLite evidence, review records, the original public-key provenance and private signing material were not deleted or committed.

The preceding publication worktree contained only the intended source correction commit and this sanitized record. No private evidence, signing key, database copy or raw log is in Git.

## Published final-head continuation — 2026-12-10

`C3 PARTIAL — NOT CLOSED.` The reviewed custody-intake and browser-boundary
changes were published before this final-head bounded qualification:

- Executable source: `9bd30a3cfae526a685ffd9dd00623d8cab9eebe3`; tree `09278c6826b098454a23209db1a963e70b0563b7`.
- The additive root `/home/dj/p4s/c3-q8-q9-rerun-evidence-6580f9540` contains only Q8-008/Q9-003 evidence. It is not the original C3 custody set and was not used as a substitute.
- Final-head bounded results: 15 schema checks and compilation `PASS` in `0.54s`; historical `14 PASS` in `1.10s`; C3 regression `31 PASS` in `6.55s`; custodian intake `4 PASS` in `0.63s`; browser scratch `5 PASS` in `0.42s`; targeted C2 compatibility `37 PASS` in `3.17s`; disk-backed anchor subset `3 PASS` in `0.78s`.
- `EVIDENCE_ROOT`, `C3_INDEX`, `REVIEW_ROOT` and `JOURNAL_SNAPSHOT` were not supplied. The original 22-case retained verifier therefore was not run against an unknown or substituted root.
- No independently administered non-same-UID trust/transport environment or independent reviewer was available. Development fixtures remain development evidence only.

The remaining mandatory prerequisites are the original 22-case custody package
with exact Q8-008/Q9-003 review and journal records, independently administered
trust/transport evidence, the ten-boundary migration/rotation/recovery records,
and an independent review of the final reconciliation. No historical record was
reconstructed, merged, edited or substituted.

## Next-stage readiness

`PARTIAL — NOT READY FOR C3 CLOSURE.` The next bounded continuation must resolve or independently retain the missing/mismatched review and journal evidence, complete the remaining source gaps, and obtain separately administered trust/transport evidence. Until then, current-source activation, operational signing/rotation and production activation remain prohibited.
