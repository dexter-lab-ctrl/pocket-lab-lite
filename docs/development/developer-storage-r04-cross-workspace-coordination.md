# Developer Storage P5 R04 — cross-workspace coordination

## Status

R04 adds a bounded, opt-in coordination layer for explicitly enrolled Pocket
Lab Lite checkouts in one trusted local Owner environment. It serializes one
managed producer admission across participating workspaces and does not grant
execution, production, release, device, NAS, or qualification authority.

The historical R03 local reservation remains governed by the existing exact
R03 recovery protocol. R04 never force-clears it, adopts it, or treats a
changed source identity as a valid settlement.

## Architecture

```mermaid
flowchart LR
  A[Enrolled workspace A] --> C[User-local R04 durable slot]
  B[Enrolled workspace B] --> C
  C --> P5[Existing local P5 reservation]
  P5 --> P3[Existing P3 accounting and lifecycle fences]
  P3 --> R03[Existing R03 producer owner and terminal settlement]
  R03 --> C
```

The coordinator is resolved from `XDG_STATE_HOME` when explicitly configured,
or the portable user-state default `~/.local/state`, under the private
`pocket-lab-lite/r04` directory. The lexical state location, descriptor
identity, owner UID/environment, and each checkout's workspace identity are
bound in schema-validated records. A changed environment variable, symlink,
mount alias, ownership boundary, or missing coordinator fails closed for an
enrolled checkout.

## Enrollment boundary

Enrollment is explicit and has no implicit migration path:

1. inspect the existing local P5 admission slot without creating it;
2. refuse enrollment if a local reservation or publication is unresolved;
3. initialize or verify the shared domain and its private member record;
4. publish the private local enrollment marker only after both identities are
   durable.

An unenrolled checkout retains its pre-R04 behavior and is outside the R04
guarantee. It must not be described as coordinated merely because another
checkout is enrolled.

## Durable transitions

The shared slot is never released because of age, PID disappearance, a missing
process, or a read-only observation. Its bounded state machine is:

```text
prepared
  -> local_published
  -> executing
  -> settlement_pending
  -> completed
```

`interrupted` is a retained non-terminal state. A crash between shared prepare
and local publication, between local publication and linkage, or after local
completion leaves a durable claim for explicit recovery. R04 reconciliation
uses the existing exact R03 owner/terminal route before publishing shared
settlement. Replaying a completed transaction is idempotent.

Completed records are retained in a bounded private history before the single
slot is reused. Safe completed coordinator metadata is compacted only through a
verified generation chain: the previous compaction, the next staged compaction,
and the exact eviction digests must agree before the next generation is
atomically published. Active, interrupted, uncertain, referenced, and
authoritative recovery evidence is retained. A transaction outside the retained
replay window has explicit `P5_R04_TRANSACTION_OUTSIDE_REPLAY_WINDOW` semantics;
it is never silently reconstructed from a digest summary.

Mutation entry points resume one exact pending rollover after validating the
enrollment, owner, custody, and prior generation. Read-only status does not
resume or rewrite a pending rollover and reports the state as uncertain. A
crash during staged compaction publication is therefore recoverable only through
the supported public mutation/reconciliation path. Local intents are retired
only after a completed local reservation has an exact terminal digest and
authoritative shared settlement proof. Pre-publication intents from refused or
ambiguous admissions remain fail-closed evidence; only an exact intent created
before a proven shared-slot refusal may be retired.

Corrupt, partial, mismatched, or unknown records are refused without overwrite.

## Lock and authority ordering

Managed R04 producer paths use:

```text
shared coordinator publication → workspace-local P5 admission → P3 domain → producer owner
```

R04 updates the shared record outside the local P5 publication critical
section, avoiding a local-to-shared lock inversion. P3 lifecycle operations
also publish a durable shared lifecycle claim while they run; an interrupted
claim remains blocking until its owning recovery path establishes completion.

Capacity remains the existing P5 full-peak calculation. R02 sampled telemetry
remains advisory, and WSL2 guest and Windows physical observations are never
added together. R04 does not introduce parallel capacity arithmetic or a new
daemon.

## Scope and evidence boundary

The source and focused fixtures cover common-domain enrollment, distinct
workspace binding, shared contention, prepared-publication persistence,
settlement-pending recovery, repeated history generations, interrupted staged
rollover recovery through public mutation, bounded local-intent retirement,
location/alias changes, malformed and unresolved state, read-only status, P3
lifecycle serialization and public receipt-backed reconciliation, and an
enrolled browser route using R03 owner binding and terminal replay.

Native Dev-PC qualification must still pin two disposable native workspaces to
the exact candidate source/tree and record independent storage observations.
External writers, other users, independent WSL distributions, independent
hosts, root-adversary resistance, production, and NAS-wide coordination remain
deferred.

## R05 consolidated qualification

The integrated R01–R05 reconciliation, residual maintenance/R04 seam correction
and final qualification matrix are recorded in
[Developer Storage P5 R05 — consolidated qualification](developer-storage-r05-consolidated-qualification.md).
