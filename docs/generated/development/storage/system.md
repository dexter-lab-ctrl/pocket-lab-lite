---
title: "Development storage system map"
description: "Start at the developer. Task connects the checkout to local producers. P0 investigated accumulation, P0.5 recorded emergency relief, P1A narrowed cleanup to owned scratch and P1B reconciled historical inventory. No diagram grants automatic compaction."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: 559c185e554b5b4fcbc93efbb194ea2ede587bfd568d46da897f5331396691b0
validation_status: generated
---

# Development storage system map

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Start at the developer. Task connects the checkout to local producers. P0 investigated accumulation, P0.5 recorded emergency relief, P1A narrowed cleanup to owned scratch and P1B reconciled historical inventory. No diagram grants automatic compaction.

## Where development data goes {#view-context}

A developer invokes local tooling. Only an approved lifecycle action can move an artifact to a separate destination.

<figure class="pl-architecture-diagram pl-architecture-diagram--system pl-architecture-diagram--wide pl-storage-map">
  <div class="pl-architecture-diagram__viewport">
    <a class="pl-architecture-diagram__link" href="../../../../assets/development-storage/context/light.svg" aria-label="Open full-size A developer invokes local tooling. Only an approved lifecycle action can move an artifact to a separate destination.">
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--light" src="../../../../assets/development-storage/context/light.svg" alt="A developer invokes local tooling. Only an approved lifecycle action can move an artifact to a separate destination." loading="lazy" decoding="async" />
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--dark" src="../../../../assets/development-storage/context/dark.svg" alt="A developer invokes local tooling. Only an approved lifecycle action can move an artifact to a separate destination." loading="lazy" decoding="async" />
    </a>
  </div>
  <figcaption>A developer invokes local tooling. Only an approved lifecycle action can move an artifact to a separate destination. <a href="../../../../assets/development-storage/context/light.svg">View full-size diagram</a></figcaption>
</figure>


[Light SVG](../../../assets/development-storage/context/light.svg) · [Dark SVG](../../../assets/development-storage/context/dark.svg)

Open either SVG for component links. Solid arrows show interactions, dotted arrows show evidence. Boxes group ownership.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | developer | selects | terminal |
    | terminal | invokes | producers |
    | checkout | supplies inputs | producers |
    | producers | own outputs | guest |
    | terminal | requests review | lifecycle |
    | lifecycle | approved preservation | destination |


Sources · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_capacity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_capacity.py) · [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py) · [dev_storage_provider.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_provider.py) · [dev_storage_references.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_references.py) · [storage_catalog.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_catalog.py)

## Local responsibilities {#view-components}

These are Python modules and contracts in a checkout. Earlier investigations explain the cleanup boundary. The arrows indicate responsibility and inputs.

<figure class="pl-architecture-diagram pl-architecture-diagram--system pl-architecture-diagram--wide pl-storage-map">
  <div class="pl-architecture-diagram__viewport">
    <a class="pl-architecture-diagram__link" href="../../../../assets/development-storage/components/light.svg" aria-label="Open full-size These are Python modules and contracts in a checkout. Earlier investigations explain the cleanup boundary. The arrows indicate responsibility and inputs.">
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--light" src="../../../../assets/development-storage/components/light.svg" alt="These are Python modules and contracts in a checkout. Earlier investigations explain the cleanup boundary. The arrows indicate responsibility and inputs." loading="lazy" decoding="async" />
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--dark" src="../../../../assets/development-storage/components/dark.svg" alt="These are Python modules and contracts in a checkout. Earlier investigations explain the cleanup boundary. The arrows indicate responsibility and inputs." loading="lazy" decoding="async" />
    </a>
  </div>
  <figcaption>These are Python modules and contracts in a checkout. Earlier investigations explain the cleanup boundary. The arrows indicate responsibility and inputs. <a href="../../../../assets/development-storage/components/light.svg">View full-size diagram</a></figcaption>
</figure>


[Light SVG](../../../assets/development-storage/components/light.svg) · [Dark SVG](../../../assets/development-storage/components/dark.svg)

Open either SVG for component links. Solid arrows show interactions, dotted arrows show evidence. Boxes group ownership.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | history | informs retention | policy |
    | history | limits cleanup | producers |
    | producers | ownership facts | policy |
    | policy | eligibility | lifecycle |
    | producers | leases and holds | lifecycle |
    | maintenance | asks for decisions | policy |
    | maintenance | requests plans | lifecycle |


Sources · [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py) · [dev_storage_maintenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_maintenance.py) · [dev_storage_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_policy.py) · [dev_storage_references.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_references.py) · [docs_scratch_lifecycle.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/docs_scratch_lifecycle.py)

## How a developer reaches the same tools {#view-routes}

Completions propose names. VS Code invokes Task. Display formatting does not expand authority or alter machine evidence.

```mermaid
flowchart TD
    accTitle: How a developer reaches the same tools
    accDescr: Completions propose names. VS Code invokes Task. Display formatting does not expand authority or alter machine evidence.
    Developer -->|"terminal"| Completion
    Developer -->|"editor"| IDE
    Completion -->|"suggests"| Task
    IDE -->|"invokes"| Task
    Task -->|"interactive"| Console
    Task -->|"diagnose"| Doctor
    Task -->|"advisory"| Preflight
    Task -->|"compare"| Insights
    Task -->|"supported machine output"| JSON
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Developer | terminal | Completion |
    | Developer | editor | IDE |
    | Completion | suggests | Task |
    | IDE | invokes | Task |
    | Task | interactive | Console |
    | Task | diagnose | Doctor |
    | Task | advisory | Preflight |
    | Task | compare | Insights |
    | Task | supported machine output | JSON |


Sources · [storage_catalog.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_catalog.py) · [storage_console.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_console.py) · [storage_insights.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_insights.py) · [storage_productivity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_productivity.py) · [storage_terminal.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_terminal.py)

**storage-productivity · status** · [storage-productivity.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json)

`healthy`, `warning`, `deferred`, `unknown`, `blocked`, `recovery_required`, `proceed`, `proceed_with_warning`, `partial`, `complete`, `no_matches`

## Component catalog

### R01 accounting {#component-allocation}

Reconciles unique allocations. Boundary **local**. [dev_storage_accounting_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_sqlite.py)

### Git checkout {#component-checkout}

Supplies source and policy. Boundary **local**. [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml)

### R04 coordination {#component-coordination}

Fences enrolled workspaces. Boundary **local**. [dev_storage_r04_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r04_coordination.py)

### Desktop helper {#component-desktop}

Accepts an opt-in message. Boundary **external**. [Program.cs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage-watch/windows/Program.cs)

### Optional destination {#component-destination}

Requires separate admission. Boundary **external**. [dev_storage_provider.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_provider.py)

### Developer {#component-developer}

Chooses scope and reviews outcomes. Boundary **user**. [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml)

### Linux workspace {#component-guest}

Holds private files and inodes. Boundary **local**. [dev_storage_capacity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_capacity.py)

### P0 to P1B {#component-history}

Investigation and producer hygiene. Boundary **local**. [docs_scratch_lifecycle.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/docs_scratch_lifecycle.py)

### Insights JSON {#component-insights}

Compares bounded history. Boundary **local**. [storage_insights.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_insights.py)

### P3 lifecycle {#component-lifecycle}

Binds approval to one effect. Boundary **local**. [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py)

### P5 maintenance {#component-maintenance}

Observes within budget. Boundary **local**. [dev_storage_maintenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_maintenance.py)

### R02 peak {#component-peaks}

Samples stage demand. Boundary **local**. [dev_storage_r02_measurement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r02_measurement.py)

### Backing volume {#component-physical}

Has independent free space. Boundary **external**. [dev_storage_pressure.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_pressure.py)

### P2 policy {#component-policy}

Classifies and protects. Boundary **local**. [dev_storage_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_policy.py)

### P4 producers {#component-producers}

Own work and references. Boundary **local**. [dev_storage_references.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_references.py)

### R03 recovery {#component-recovery}

Checks original terminal proof. Boundary **local**. [dev_storage_p5_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_recovery.py)

### R05 timer {#component-schedule}

Requests Observe only. Boundary **user**. [dev_storage_schedule.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_schedule.py)

### Task and IDE {#component-terminal}

Routes explicit commands. Boundary **user**. [storage_catalog.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_catalog.py)

### Qualification custody {#component-trust}

Binds protected work to approval. Boundary **protected**. [qualification_trust_capsule.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_trust_capsule.py)

### Watch SQLite {#component-watch}

Records alerts and delivery state. Boundary **local**. [storage_watch_db.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_db.py)

[Runtime component catalog](../../production/architecture/component-catalog.md) · [Codebase Map](../knowledge/codebase-map.md)
