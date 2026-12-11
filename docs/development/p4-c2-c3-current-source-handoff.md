# P4 C2-to-C3 current-source handoff

This record defines the bounded handoff emitted after a fresh Standard C2
qualification. It is additive to the historical C2 and C3 records; it does
not reconstruct or replace the original retained custody package.

## Package boundary

`scripts/dev/lite/dev_storage_c2_c3_handoff.py` verifies an explicitly
provided, private evidence root, review root, public-key index, quiescence
record and SQLite reservation snapshot. It requires the current source HEAD
and tree, exactly the 22 `STANDARD_REQUIRED` producer/recovery receipts,
exactly one matching review per receipt, and exactly one released journal row
per receipt. Extra, missing, substituted, conflicting or unreferenced rows
fail closed.

The package contains no raw producer workspace and no private signing key.
The signer is recorded as a disposable development identity. It is not an
operational trust root and cannot close C3 independently.

## Human-readable evidence names

Receipt and review names are generated from the catalog case, producer lane,
artifact class and operation:

```text
Q4-001__docs-actual-publication.signed.json
Q8-008__browser-completion-summary-archive.signed.json
Q8-008__browser-completion-summary-archive.review.json
Q9-003__browser-completion-summary-interruption-recovery.signed.json
Q9-003__browser-completion-summary-interruption-recovery.review.json
```

The canonical package also includes `public-key-index.json`,
`journal/standard-reservations.sqlite3`, `journal-quiescence.json`,
`metadata/source.json`, `metadata/run.json`,
`metadata/workspace.json`, `metadata/catalog-policy-contract-digests.json`,
`metadata/case-classification.json`,
`metadata/journal-reconciliation.json`,
`C2-C3-HANDOFF-MANIFEST.json`, `C2-C3-HANDOFF-MANIFEST.sha256` and
`C2-C3-HANDOFF-STATUS.json`.

## Storage discipline

Raw producer output and the disposable signer remain outside the package and
must be removed only after the signed readback, journal reconciliation and
handoff export succeed. The bounded `archive` command creates a deterministic
gzip tarball with a sidecar SHA-256 file. Keep either the verified directory
for direct review or the verified archive for transport; do not delete an
unresolved journal or an unverified package merely to reduce space.

Example bounded commands:

```bash
PYTHON=.venv/bin/python
$PYTHON scripts/dev/lite/dev_storage_c2_c3_handoff.py verify \
  --handoff-root "$POCKETLAB_P4_C2_C3_HANDOFF_ROOT"
$PYTHON scripts/dev/lite/dev_storage_c2_c3_handoff.py archive \
  --handoff-root "$POCKETLAB_P4_C2_C3_HANDOFF_ROOT" \
  --output "$POCKETLAB_P4_C2_C3_HANDOFF_ROOT.tar.gz"
```

Before current-source C3 execution, the same verifier provides the narrow
read-only admission boundary. It rechecks the sealed manifest and archive
digests, all 22 signed receipts and reviews, the public-key index, the
quiesced packaged journal, exact release mappings and recovery-predecessor
lineage. It also preserves the 15 shared cases, protected Q2-001,
historical Q8-003 and deferred Enhanced classification. It accepts no key,
socket, operational trust reference or historical root:

```bash
$PYTHON scripts/dev/lite/dev_storage_c2_c3_handoff.py admit-current-source \
  --handoff-root "$POCKETLAB_P4_C3_CURRENT_HANDOFF_ROOT" \
  --manifest-digest "$POCKETLAB_P4_C3_MANIFEST_DIGEST" \
  --manifest-file-sha256 "$POCKETLAB_P4_C3_MANIFEST_FILE_SHA256" \
  --archive "$POCKETLAB_P4_C3_CURRENT_HANDOFF_ARCHIVE" \
  --archive-sha256 "$POCKETLAB_P4_C3_CURRENT_HANDOFF_ARCHIVE_SHA256" \
  --source-head "$POCKETLAB_P4_C3_SOURCE_HEAD" \
  --source-tree "$POCKETLAB_P4_C3_SOURCE_TREE" \
  --qualification-run-id "$POCKETLAB_P4_C3_QUALIFICATION_RUN_ID" \
  --workspace-identity "$POCKETLAB_P4_C3_WORKSPACE_IDENTITY" \
  --executor-id "$POCKETLAB_P4_C3_EXECUTOR_ID"
```

Successful admission is C3-A only. It does not establish independent
trust/transport, ten-boundary migration evidence or independent review.

The status is `READY_FOR_EXTERNAL_C3_REVIEW` only. An external C3 reviewer
must still establish custody acceptance, independent trust/transport and the
reviewed C3 migration/interruption matrix.

## Current-source qualification package

The final bounded Standard requalification was run against executable source
`3c28bc7fa40343965f79906ac70c6e37625b8c63` (tree
`f8a720397a0dfeaddc541a5c85d351b1e39e1e9f`) with run identity
`bb6bc57d4febee131b5fac7cc75f8143`, workspace identity
`c89e8918b406699c6461edc322925926d0c69e4ed4f94ccf1b64990993068a42`, and
development-only executor/signer identity
`db03d63c29a95113bde4410ece45f473af42bb4e649e8e01a1d375ecc58ecf49`.

The verified handoff is stored outside Git at:

```text
/home/dj/p4s/C2-C3-current-source-standard-20261211-3c28bc7f-bb6bc57d
/home/dj/p4s/C2-C3-current-source-standard-20261211-3c28bc7f-bb6bc57d.tar.gz
```

The package manifest claim digest is
`d385020a51d261d2a326d0a3a09eb04a3ff644b15d678aa9fa099da0db112a8c`;
the manifest file SHA-256 is
`7b2bb14f61ecae09cfebfddf93dd612a6b67ab287199beab3a642ed27c4ba107`;
the compressed archive SHA-256 is
`6d1f28a385ae8d4488fd652a5ab7090f2239203dd57d41ec488e40e7e083553a`.
The manifest records evidence-root identity
`c558ba2d09a69449f4f06a0509cc06269ee5c7509a3116a5e8eff0510e6e3ced` and
review-root identity
`c8cce3c60eca1a340b0886aa2a9c335f43ab016bc7dbdfd4e3908d36f8397b57`.
All 22 signed receipts and all 22 reviews are present. The read-only journal
passed integrity and quick checks with 22 unique rows, all `released`, and
one-to-one receipt mapping. Recovery rows intentionally preserve the
predecessor operation binding; `metadata/journal-reconciliation.json` records
this explicitly as `recovery_predecessor` (for example, Q9-003 → Q8-008), so
the relationship is not treated as a substituted or mismatched row.

This is a new current-source development package, not the missing original
C3 custody root. It does not repair or replace historical Q8-008/Q9-003
records, does not establish independently administered trust/transport, and
does not close C3. The 15 shared cases, protected Q2-001 and historical
Q8-003 remain explicitly classified in the package rather than being
silently treated as current-source Standard producer receipts.
