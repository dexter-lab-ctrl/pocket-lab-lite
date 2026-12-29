---
title: Development Storage Framework
description: Check disk pressure, review a producer and recover interrupted work in a development checkout.
audience: development
---

# Development Storage Framework

[Check local prerequisites and plan a change](../assurance/index.md) before selecting a qualification route.

A documentation run leaves a report. A failed browser run can leave a trace. A source package needs space for intermediate files. This handbook helps you decide **what can start, what must stay and who can act** in a Pocket Lab Lite checkout.

<div class="grid cards" markdown>

-   :material-compass-outline: **I'm new**

    ---

    [Spend five minutes inspecting storage](first.md). Learn what an unknown total means before you run a producer.

-   :material-code-braces: **I'm developing**

    ---

    [Check today's workload](everyday.md), [preview capacity](capacity.md) and [run a managed producer](produce.md).

-   :material-lifebuoy: **Something went wrong**

    ---

    [Start with the symptom](troubleshooting.md). If a producer stopped, [preserve its evidence](recover.md) before you retry.

-   :material-file-tree-outline: **I'm maintaining the framework**

    ---

    [Trace a decision](../../generated/development/storage/system.md), [check its evidence](../../generated/development/storage/evidence.md) and [extend the handbook](contribute.md).

</div>

!!! warning "A preview grants no authority"
    Free space alone cannot release a reservation. An expired retention period only opens a review. If ownership or evidence is uncertain, leave the artifact in place.

## Find a fact

[Task reference](../../generated/development/storage/everyday.md) · [Producer registry](../../generated/development/storage/producers.md) · [Settings and schemas](../../generated/development/storage/configuration.md) · [Reason codes](../../generated/development/storage/reasons.md)

The [historical engineering records](../developer-storage-lifecycle.md) preserve the original dated decisions, including interim reports later superseded by bounded qualification.

## Words you'll see

| Term | In a checkout |
| --- | --- |
| Producer / artifact | A job such as the docs browser suite / a file or tree it creates. |
| Ownership / protected | Proof linking output to a producer / a hold, uncertainty or policy that prevents an effect. |
| Allocation / reservation | Blocks already in use / capacity promised to an admitted run. |
| Retention / authority | When review can start / who can approve a specific action. |
| Evidence / terminal | Records supporting a decision / the producer's final recorded outcome, even on failure. The Storage Console is a terminal interface in a different sense. |
| Observe / deferred | A run that refreshes evidence / work postponed because a condition or budget prevented completion. |
| Unknown | The answer cannot be established. Never substitute zero. |
| Recovery / coordinated workspace | Resolving interrupted work from its original records / an enrolled checkout sharing admission with other participants. |

This is local development tooling. The [application architecture](../../generated/production/architecture/index.md) remains separate.
