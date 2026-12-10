# P4 C3 custodian intake and browser rerun

This record documents the bounded C3 custody implementation and the additive
Q8-008/Q9-003 rerun. It does not close C3 and does not replace the original
22-case custody requirement.

## Custodian boundary

`scripts/dev/lite/dev_storage_c3_custodian.py` is an intake and verification
tool, not an evidence repair tool. A human, service or coding agent may use it
with a private state directory outside the repository:

```text
provisioned private state
        |
        v
quiesced journal + sidecars + evidence + reviews + public-key index
        |
        v
existing retained verifier (exact historical 22-case contract)
        |
        +-- incomplete/substituted/mismatched --> fail closed
        |
        v
no-clobber sealed package + SHA-256 custody manifest
```

Provisioning records a mechanically distinct client UID only. It deliberately
reports `administrative_independence=not_attested`; same-UID fallback and
self-issued operational trust are not accepted. The seal path verifies the
quiescence record, SQLite bytes and sidecars before copying, rejects source
overlap, uses bounded no-clobber writes, and verifies the sealed readback. It
does not initialize a live WAL database, edit journal rows, reconstruct a
missing receipt, merge old records, or retain private signing material.

The focused task is:

```bash
task lite:dev:storage:p4:c3:custodian
```

## Browser qualification correction

The managed browser producer already had a validated external scratch hook,
`POCKETLAB_DEV_TMPDIR`, while the reviewed case runner propagated the
runner-scoped `POCKETLAB_P4_QUALIFICATION_TMPDIR` name. The targeted correction
accepts the latter at the producer boundary and preserves the ownership,
privacy and outside-root checks. This avoids Chromium Unix-socket path limits
without changing the browser budget or running a broad Playwright suite.

## Additive Q8/Q9 result

The fresh run used published source `6580f9540b2205da9e3736d0f5858b635b71a169`
and tree `c916b22f529bdfd0a91c2ab74638c96a9288da45` in a private clean
qualification checkout. Q8-008 passed actual browser publication and P3
archive. A separate Q8 seed used the reviewed `interrupt-after-executing`
seam; Q9-003 adopted its exact P3 operation and original archive boundary and
passed recovery with `cancel_no_effect`.

The journal reconciliation is additive and read-only:

```text
PRAGMA integrity_check = ok
rows = 2
all rows = released
Q8-008 receipt row binding = match
Q9-003 receipt row binding = match
unresolved P3 active operation = none (cleared sentinel has operation_id=null)
```

Sanitized evidence is retained outside Git at:
`/home/dj/p4s/c3-q8-q9-rerun-evidence-6580f9540`. The development private
signer was deleted after the public-key index and signed records were copied.
This package is explicitly labelled additive; it is not the missing original
22-case C3 custody root.

## C3 disposition

C3 remains `PARTIAL — NOT CLOSED`. The next C3 executor must first obtain the
original custody package and independently administered trust/transport. The
fresh two-case records may be used as supplemental evidence only if the
authoritative C3 reviewer accepts their exact source, run, workspace and
binding metadata. They cannot satisfy original-record custody by themselves.
