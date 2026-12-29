# What owns each decision

A developer starts with a lane or a local Git change. The [responsibility map](../../generated/development/assurance/reference.md#responsibilities)
links the source owners. Doctor and Plan are independent reads. A developer can use either without
preparing a run.

| Question | Read | Boundary |
| --- | --- | --- |
| Is this lane locally usable? | [Doctor flow](../../generated/development/assurance/reference.md#flow-doctor) | A verified fact has a narrow scope such as executable discovery. Server posture is unobserved. |
| Which checks follow a change? | [Selection flow](../../generated/development/assurance/reference.md#flow-selection) | The Change Impact Advisor supplies shared rules. The planner adds conservative mappings and dependency closure. |
| Will preparation see these inputs? | [Admission flow](../../generated/development/assurance/reference.md#flow-admission) | A proposal is compared again before requesting existing admission. Runtime evidence comes later. |
| Is the run finished? | Controller status, terminal evidence and Storage receipts | A reported outcome, cleanup, reservation settlement and qualification are separate facts. |

## Where work happens

The coordinated controller stages Git archives under its new private root. A temporary detached
worktree supplies the distinct baseline package. The controller retains its own PM2 shim, service
markers, private state, trust inputs and loopback service ports. Startup and promotion are separate
owner decisions. The [photo-backup isolated lane](../../validation/isolated-runtime-qualification-lane.md)
has its own detached candidate, HTTPS test fixture and evidence. Its admission interface is independent.

```mermaid
flowchart TD
    Request["Explicit managed prepare"] --> Gate["Controller and P5"]
    Gate -->|refusal| Stop["Keep evidence"]
    Gate -->|reserved| Stage["Stage both revisions"]
    Stage --> Evidence["Run manifest"]
    Evidence -->|separate start| API["Private FastAPI"]
    API --> Bus["Private JetStream"]
    Bus --> Workers["Worker and agents"]
    Workers --> API
    Workers -->|owned observations| Evidence
    Evidence --> Cleanup["Controller cleanup and R03"]
```

## Authority and capacity

The [qualification harness](../../validation/qualification-maintenance-harness.md) controls synthetic
principal challenges, profiles, purposes, targets, session lifetimes and proofs. A synthetic principal
cannot stand in for a human Owner. The server independently enforces default-off switches, loopback,
ordinary authorization, OPA and the production boundary. Local switch readback never inspects a key.
Only the [approved security workflow](../../validation/security-assurance/README.md) can qualify its
registered scenarios and account for findings.

[Development Storage](../storage/index.md) owns byte and inode floors, destination scope, conservative
full-peak demand, workspace coordination and recovery. R01 completeness and live free capacity answer
different questions. Unknown accounting stays unknown. A WSL guest and its physical backing require
independent observations. R02 samples supply no initial admission credit. An R04 refusal or R03
uncertainty cannot be resolved by replacing a plan.

## Scope of a claim

Source implemented describes authored code. Fixture-tested requires recorded synthetic results.
Native-qualified requires evidence from the named platform and revision. Operational authorization
requires a current decision by the appropriate owner. No one status implies the next.
See the [independent qualification handover](qualification.md).
