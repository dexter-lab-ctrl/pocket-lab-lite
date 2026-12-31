---
title: "P5 maintenance and R01\u2013R05"
description: "Observe collects facts. Assisted can prepare review material. Automatic has a separate authorization gate. The default allowlist is empty. The scheduled path selects Observe only."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: bfcd1dd19044755bb4ca871319158077fe825d11c20b3d3e8e27535ea33aa76e
validation_status: generated
---

# P5 maintenance and R01–R05

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Observe collects facts. Assisted can prepare review material. Automatic has a separate authorization gate. The default allowlist is empty. The scheduled path selects Observe only.

## Observe publication {#view-observe}

The committed result is the boundary. Losing a derived observation or alert cannot turn a deferred result into approval.

```mermaid
flowchart TD
    accTitle: Observe publication
    accDescr: The committed result is the boundary. Losing a derived observation or alert cannot turn a deferred result into approval.
    Coordinate -->|"busy"| Defer
    Coordinate -->|"acquire"| Collect
    Collect -->|"time and metadata budget"| Evaluate
    Evaluate -->|"partial or complete"| Publish
    Publish -->|"committed"| Release
    Publish -->|"optional derived sample"| Insights
    Release -->|"derived alert"| Watch
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Coordinate | busy | Defer |
    | Coordinate | acquire | Collect |
    | Collect | time and metadata budget | Evaluate |
    | Evaluate | partial or complete | Publish |
    | Publish | committed | Release |
    | Publish | optional derived sample | Insights |
    | Release | derived alert | Watch |


Sources · [dev_storage_maintenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_maintenance.py) · [storage_observations.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_observations.py) · [storage_watch.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch.py)

## R01 allocation accounting {#view-coverage}

A page is one step in a generation. Repeated identities cannot safely be summed. Incomplete coverage keeps the overall figure unknown.

```mermaid
flowchart TD
    accTitle: R01 allocation accounting
    accDescr: A page is one step in a generation. Repeated identities cannot safely be summed. Incomplete coverage keeps the overall figure unknown.
    Generation -->|"namespace cursor"| Page
    Page -->|"bind observations"| ProofGroups
    ProofGroups -->|"identities and hardlinks"| Reconcile
    Reconcile -->|"complete disjoint allocation"| Total
    Reconcile -->|"alias conflict or missing proof"| Unknown
    Page -->|"budget exhausted"| Unknown
    Unknown -->|"continue or invalidate"| Generation
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Generation | namespace cursor | Page |
    | Page | bind observations | ProofGroups |
    | ProofGroups | identities and hardlinks | Reconcile |
    | Reconcile | complete disjoint allocation | Total |
    | Reconcile | alias conflict or missing proof | Unknown |
    | Page | budget exhausted | Unknown |
    | Unknown | continue or invalidate | Generation |


Sources · [dev_storage_accounting_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_sqlite.py) · [dev_storage_allocation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_allocation.py) · [dev_storage_maintenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_maintenance.py) · [dev_storage_pagination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_pagination.py)

## R02 peak fallback {#view-peak}

A stage sample is a lower bound on the observed peak. Reuse needs the original reservation and terminal lineage.

```mermaid
flowchart TD
    accTitle: R02 peak fallback
    accDescr: A stage sample is a lower bound on the observed peak. Reuse needs the original reservation and terminal lineage.
    Reservation -->|"stage boundary"| Sample
    Sample -->|"bind terminal"| Verify
    Verify -->|"fresh and comparable"| StageDemand
    Verify -->|"missing or stale"| FullPeak
    Verify -->|"historical lineage"| Rollover
    Rollover -->|"preserve previous evidence"| VerifyAgain
    VerifyAgain -->|"unproved"| FullPeak
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Reservation | stage boundary | Sample |
    | Sample | bind terminal | Verify |
    | Verify | fresh and comparable | StageDemand |
    | Verify | missing or stale | FullPeak |
    | Verify | historical lineage | Rollover |
    | Rollover | preserve previous evidence | VerifyAgain |
    | VerifyAgain | unproved | FullPeak |


Sources · [dev_storage_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_admission.py) · [dev_storage_r02_measurement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r02_measurement.py)

## R03 interrupted work {#view-interruption}

Process absence does not prove ownership or completion. A supported retained-incomplete settlement keeps the payload protected.

```mermaid
flowchart TD
    accTitle: R03 interrupted work
    accDescr: Process absence does not prove ownership or completion. A supported retained-incomplete settlement keeps the payload protected.
    Status -->|"active"| Wait
    Status -->|"stopped"| OriginalProof
    OriginalProof -->|"valid terminal"| Reconcile
    OriginalProof -->|"evidence missing"| Refuse
    OriginalProof -->|"eligible incomplete case"| Proposal
    Proposal -->|"exact separate approval"| Settlement
    Settlement -->|"retained incomplete"| Preserve
    Settlement -->|"identity changed"| Refuse
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Status | active | Wait |
    | Status | stopped | OriginalProof |
    | OriginalProof | valid terminal | Reconcile |
    | OriginalProof | evidence missing | Refuse |
    | OriginalProof | eligible incomplete case | Proposal |
    | Proposal | exact separate approval | Settlement |
    | Settlement | retained incomplete | Preserve |
    | Settlement | identity changed | Refuse |


Sources · [dev_storage_p5_abandonment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_abandonment.py) · [dev_storage_p5_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_recovery.py) · [dev_storage_p5_retained_incomplete.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_retained_incomplete.py) · [dev_storage_release_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_release_recovery.py)

## R04 shared coordination {#view-shared}

Enrollment links a workspace to its coordination domain. A competing operation waits while the first claim is unresolved.

```mermaid
flowchart TD
    accTitle: R04 shared coordination
    accDescr: Enrollment links a workspace to its coordination domain. A competing operation waits while the first claim is unresolved.
    Enrollment -->|"same domain"| SharedLock
    SharedLock -->|"ordered local admission"| Intent
    Intent -->|"shared slot"| Claim
    Claim -->|"other workspace"| Fence
    Claim -->|"terminal evidence"| Settle
    Fence -->|"exact transaction"| Reconcile
    Reconcile -->|"matching evidence"| Settle
    Reconcile -->|"conflict"| Fence
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Enrollment | same domain | SharedLock |
    | SharedLock | ordered local admission | Intent |
    | Intent | shared slot | Claim |
    | Claim | other workspace | Fence |
    | Claim | terminal evidence | Settle |
    | Fence | exact transaction | Reconcile |
    | Reconcile | matching evidence | Settle |
    | Reconcile | conflict | Fence |


Sources · [dev_storage_r04_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r04_coordination.py)

## R05 one-shot scheduling {#view-timer}

The optional timer is off by default. Check the existing user service before requesting a manual run.

```mermaid
flowchart TD
    accTitle: R05 one-shot scheduling
    accDescr: The optional timer is off by default. Check the existing user service before requesting a manual run.
    Disabled -->|"explicit enable"| UserTimer
    UserTimer -->|"daily"| OneShot
    OneShot -->|"paused or busy"| Defer
    OneShot -->|"scheduled trigger"| Observe
    Observe -->|"publish and exit"| Idle
    UserTimer -->|"disable"| Disabled
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Disabled | explicit enable | UserTimer |
    | UserTimer | daily | OneShot |
    | OneShot | paused or busy | Defer |
    | OneShot | scheduled trigger | Observe |
    | Observe | publish and exit | Idle |
    | UserTimer | disable | Disabled |


Sources · [dev_storage_maintenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_maintenance.py) · [dev_storage_schedule.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_schedule.py)

**p5-r03-recovery-status · status** · [p5-r03-recovery-status.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json)

`none`, `active`, `terminal_ready`, `stopped_incomplete`, `unresolved`, `completed`, `abandoned`, `retained_incomplete`

**p5-r04-coordination · state** · [p5-r04-coordination.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r04-coordination.schema.json)

`prepared`, `local_published`, `executing`, `interrupted`, `settlement_pending`, `completed`, `retained_incomplete`

[Check capacity](../../../development/storage/capacity.md) · [Recover an interrupted run](../../../development/storage/recover.md)
