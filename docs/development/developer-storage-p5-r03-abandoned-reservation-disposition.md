# P5 R03 abandoned-reservation disposition

This note documents the bounded historical-reservation disposition extension.
It is not a producer completion mechanism, an execution authorization, or a
physical reclamation claim.

## Evidence and assessment

The disposition path is separate from ordinary R03 terminal recovery. It
assesses only the source-package route and requires all of the following:

- the original reservation, owner binding, source commit and source tree are
  still identifiable;
- either an unchanged producer-authored `p5-abandonment-closure.json`, or an
  explicitly labeled retrospective assessment for a legacy run whose private
  root contains only the exact protected owner record;
- the wrapper, process and exclusive producer lease are quiescent, with the
  current root identity and custody still bound to the original reservation;
- the current policy is unchanged, P3 has no unresolved operation, and R04 is
  still unenrolled;
- the retained owner record is measured independently from the release
  allowance.

The source-package producer itself publishes closure evidence only for a
verified pre-effect interruption. It does not change the reservation slot or
authorize release. An absent terminal, an empty directory, an owner statement
alone, a stopped or uncertain process, or a changed source checkout never
synthesizes producer closure. The retrospective path is eligible only when its
independent no-effect predicates are all current; otherwise the reservation
remains blocked.

## Authorization and accounting

An eligible assessment emits one exact proposal. Execution requires a separate
purpose-bound Owner approval sealed by the existing P3 local evidence store.
The exclusive P5 admission lock revalidates the proposal, records an immutable
receipt, and publishes the single slot transition to `abandoned` exactly once.
Proposal issuance and expiry are immutable. Execution revalidates current
evidence without regenerating the proposal clock; changed evidence, expired or
substituted approval, and conflicting replay are refused.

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
