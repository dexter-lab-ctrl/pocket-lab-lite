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

The status is `READY_FOR_EXTERNAL_C3_REVIEW` only. An external C3 reviewer
must still establish custody acceptance, independent trust/transport and the
reviewed C3 migration/interruption matrix.
