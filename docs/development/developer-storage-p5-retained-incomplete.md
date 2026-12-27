# P5 R03 retained-incomplete accounting

This note documents the bounded accounting path for a source-package run that
materialized protected evidence but did not complete successfully. It is
separate from successful R03 recovery and from the historical no-effect
abandonment path.

## Preconditions

The supported assessment verifies, without changing the reservation:

- the immutable `protected_incomplete` terminal and skipped SBOM association;
- the archive, provenance, owner and terminal records and their digests;
- producer, wrapper, writer, process and R04 quiescence;
- private root custody and a complete allocation inventory;
- dependency/reference and hold disposition;
- the original source binding and the current source identity, including any
  source or policy change; and
- an active R04 transaction bound to the same reservation.

Unknown members, uncertain effects, active ownership, unresolved references,
publication conflicts and incomplete allocation block the assessment. The
assessment never converts the producer outcome into success.

## Authorization and settlement

An eligible assessment emits one immutable, exact proposal. Execution requires
a separate purpose-bound Owner approval sealed by the existing P3 evidence
store. The proposal is revalidated against current evidence and the original
proposal lifetime; changed evidence, an expired or substituted approval and
conflicting replay fail closed.

The durable receipt publishes one `retained_incomplete` reservation state,
records the retained allocation and releases only the unused byte/inode
allowance. It keeps `execution_authorization` and
`successful_completion_established` false. The original terminal remains
unchanged. A pending publication record supports exact crash replay and cannot
settle a different reservation or release allowance twice.

After the local reservation receipt is durable, the existing R04 coordinator
settles the shared claim and R02 records an explicit `retained_incomplete`
observation. Neither result authorizes cleanup, archive, restore, quarantine,
NAS, production, Assisted or Automatic maintenance.

## Supported interfaces

```bash
task lite:dev:storage:p5:r03:retained-incomplete:status -- --reservation <id>
task lite:dev:storage:p5:r03:retained-incomplete:proposal -- --reservation <id>
task lite:dev:storage:p5:r03:retained-incomplete:execute \
  -- --proposal <proposal.json> --approval <sealed-approval.json>
```

The source-package producer resolves the verified repository Syft tool and an
approved temporary directory before taking a managed reservation. If either
precondition is unavailable, it blocks before reservation and artifact
creation. Existing runs with skipped SBOM evidence are never retried in place
or overwritten; they require this retained-incomplete disposition or remain
protected.

## Historical R02 measurement rollover

R02 measurement evidence is advisory and must not strand a later legitimate
producer because its single latest slot still names an older run. When the
latest source-package record names a different reservation, the supported
rollover path first requires an independently verified R03
`retained_incomplete` receipt and the matching terminal R04 history record.
The historical R02 record is then copied byte-for-byte into
`.pocketlab-dev/storage-p5/r02-measurements/history/<reservation>.json`, and a
separate `<reservation>.rollover.json` disposition records the measurement
digest, raw-byte digest, sequence, R03 receipt, R04 record and binding facts.

The rollover is evidence-preserving and crash/replay-safe. A private
`.next-rollover` intent is published before the historical copy; replay can
recover from the still-current latest record, verifies all digests and binding
fields, publishes the bounded history/disposition, and only then advances
`latest.json` to the new reservation. Existing history is bounded to 128
historical reservations. Active, uncertain, malformed or conflicting claims
fail closed and leave the latest record and reservation evidence untouched.

This mechanism does not release capacity, authorize execution, settle R03/R04,
or turn incomplete accounting into complete accounting. It only records a
verified historical disposition so the next producer can proceed through the
existing admission and coordination interfaces. Any current R02 measurement
remains explicitly sampled and incomplete until its own accounting and
freshness prerequisites are satisfied.
