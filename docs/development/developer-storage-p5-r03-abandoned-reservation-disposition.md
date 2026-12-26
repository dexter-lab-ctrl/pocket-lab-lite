# P5 R03 abandoned-reservation disposition

This note documents the bounded historical-reservation disposition extension.
It is not a producer completion mechanism, an execution authorization, or a
physical reclamation claim.

## Evidence and assessment

The disposition path is separate from ordinary R03 terminal recovery. It
assesses only the source-package route and requires all of the following:

- the original reservation, owner binding, source commit and source tree are
  still identifiable;
- a producer-authored `p5-abandonment-closure.json` is present and unchanged;
- the wrapper is quiescent and the run root contains only the protected owner
  record and closure evidence;
- the current policy is unchanged, P3 has no unresolved operation, and R04 is
  still unenrolled;
- the retained owner record is measured independently from the release
  allowance.

An absent terminal, an empty directory, a stopped process, or a changed source
checkout never synthesizes the closure. The assessment therefore remains
blocked when authoritative historical evidence is missing.

## Authorization and accounting

An eligible assessment emits one exact proposal. Execution requires a separate
purpose-bound Owner approval sealed by the existing P3 local evidence store.
The exclusive P5 admission lock revalidates the proposal, records an immutable
receipt, and publishes the single slot transition to `abandoned` exactly once.

The receipt releases only the reservation allowance. It records retained owner
allocation, keeps `execution_authorization` and
`successful_completion_established` false, and explicitly disclaims cleanup,
archive, restore, quarantine, NAS, production, and physical-reclamation
authority. A durable pending record permits only exact replay after an
interruption; it cannot replace the live reservation with a different
transition.

Supported read-only interfaces are:

```bash
task lite:dev:storage:p5:r03:abandonment:status -- --reservation <id>
task lite:dev:storage:p5:r03:abandonment:proposal -- --reservation <id>
```

The isolated regression suite covers missing closure evidence, source-changed
historical eligibility with separate approval, exactly-once disposition, and
replay after slot publication interruption.
