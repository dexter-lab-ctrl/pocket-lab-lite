---
title: "Policy and lifecycle"
description: "P2 applies protection before eligibility. P3 binds a reviewed plan to identity, action, provider, clock and custody. Never use a preservation receipt as a retirement approval."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: 559c185e554b5b4fcbc93efbb194ea2ede587bfd568d46da897f5331396691b0
validation_status: generated
---

# Policy and lifecycle

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

P2 applies protection before eligibility. P3 binds a reviewed plan to identity, action, provider, clock and custody. Never use a preservation receipt as a retirement approval.

## P2 retention decision {#view-decision}

A protected signal wins. Passing the review date only makes an artifact eligible for a separate decision.

```mermaid
flowchart TD
    accTitle: P2 retention decision
    accDescr: A protected signal wins. Passing the review date only makes an artifact eligible for a separate decision.
    Classify -->|"unknown or inconsistent"| Protect
    Classify -->|"known owner and class"| References
    References -->|"hold or consumer or lease"| Protect
    References -->|"no veto"| Retention
    Retention -->|"no deadline or too soon"| Keep
    Retention -->|"eligible for review"| Review
    Review -->|"any protection still wins"| Protect
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Classify | unknown or inconsistent | Protect |
    | Classify | known owner and class | References |
    | References | hold or consumer or lease | Protect |
    | References | no veto | Retention |
    | Retention | no deadline or too soon | Keep |
    | Retention | eligible for review | Review |
    | Review | any protection still wins | Protect |


Sources · [dev_storage_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_policy.py)

## P3 plan and effect {#view-transaction}

Review the immutable plan and expiration. Archive creates a preservation record. Retirement needs a separate plan. Recovery follows the original operation.

```mermaid
stateDiagram-v2
    accTitle: P3 plan and effect
    accDescr: Review the immutable plan and expiration. Archive creates a preservation record. Retirement needs a separate plan. Recovery follows the original operation.
    Plan --> Approval: exact intent
    Approval --> Revalidate: fresh binding
    Revalidate --> Refuse: expired or changed
    Revalidate --> Archive: preserve
    Revalidate --> Retire: approved retirement
    Revalidate --> Restore: restore target proven
    Archive --> Receipt: verified
    Retire --> Receipt: recorded
    Restore --> Receipt: recorded
    Archive --> Recovery: effect uncertain
    Retire --> Recovery: effect uncertain
    Restore --> Recovery: effect uncertain
    Recovery --> Receipt: reconcile original journal
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Plan | exact intent | Approval |
    | Approval | fresh binding | Revalidate |
    | Revalidate | expired or changed | Refuse |
    | Revalidate | preserve | Archive |
    | Revalidate | approved retirement | Retire |
    | Revalidate | restore target proven | Restore |
    | Archive | verified | Receipt |
    | Retire | recorded | Receipt |
    | Restore | recorded | Receipt |
    | Archive | effect uncertain | Recovery |
    | Retire | effect uncertain | Recovery |
    | Restore | effect uncertain | Recovery |
    | Recovery | reconcile original journal | Receipt |


Sources · [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py) · [dev_storage_planning.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_planning.py) · [dev_storage_receipts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_receipts.py) · [dev_storage_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_recovery.py)

**p3-operation · state** · [p3-operation.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-operation.schema.json)

`planned`, `approved`, `revalidating`, `blocked`, `executing`, `archive_verified`, `quarantined`, `completed`, `failed`, `interrupted`, `recovery_required`, `cancelled`

[Review a plan](../../../development/storage/preserve.md) · [Configuration](configuration.md)
