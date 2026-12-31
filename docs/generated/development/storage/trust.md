---
title: "Trust and deployment"
description: "Developer identity, protected qualification custody and external providers have separate owners. QTC host enrollment, QL-I readiness and QL-V execution are distinct. A review grant cannot authorize a run."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: bfcd1dd19044755bb4ca871319158077fe825d11c20b3d3e8e27535ea33aa76e
validation_status: generated
---

# Trust and deployment

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Developer identity, protected qualification custody and external providers have separate owners. QTC host enrollment, QL-I readiness and QL-V execution are distinct. A review grant cannot authorize a run.

## Linux and WSL2 deployment {#view-topology}

A Linux workspace can sit on a separate Windows backing volume. A desktop adapter is optional and cannot measure the guest or grant admission.

<figure class="pl-architecture-diagram pl-architecture-diagram--system pl-architecture-diagram--wide pl-storage-map">
  <div class="pl-architecture-diagram__viewport">
    <a class="pl-architecture-diagram__link" href="../../../../assets/development-storage/topology/light.svg" aria-label="Open full-size A Linux workspace can sit on a separate Windows backing volume. A desktop adapter is optional and cannot measure the guest or grant admission.">
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--light" src="../../../../assets/development-storage/topology/light.svg" alt="A Linux workspace can sit on a separate Windows backing volume. A desktop adapter is optional and cannot measure the guest or grant admission." loading="lazy" decoding="async" />
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--dark" src="../../../../assets/development-storage/topology/dark.svg" alt="A Linux workspace can sit on a separate Windows backing volume. A desktop adapter is optional and cannot measure the guest or grant admission." loading="lazy" decoding="async" />
    </a>
  </div>
  <figcaption>A Linux workspace can sit on a separate Windows backing volume. A desktop adapter is optional and cannot measure the guest or grant admission. <a href="../../../../assets/development-storage/topology/light.svg">View full-size diagram</a></figcaption>
</figure>


[Light SVG](../../../assets/development-storage/topology/light.svg) · [Dark SVG](../../../assets/development-storage/topology/dark.svg)

Open either SVG for component links. Solid arrows show interactions, dotted arrows show evidence. Boxes group ownership.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | schedule | Observe only | maintenance |
    | maintenance | checks guest | guest |
    | maintenance | separate host observation | physical |
    | maintenance | if configured | destination |
    | maintenance | bounded sample | insights |
    | maintenance | committed result | watch |
    | watch | one opted-in adapter | desktop |


Sources · [dev_storage_capacity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_capacity.py) · [dev_storage_maintenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_maintenance.py) · [dev_storage_pressure.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_pressure.py) · [dev_storage_provider.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_provider.py) · [dev_storage_schedule.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_schedule.py) · [Program.cs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage-watch/windows/Program.cs) · [storage_insights.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_insights.py) · [storage_watch_db.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_db.py)

## Trust zones and custody {#view-zones}

The current user can request a review. Protected evidence requires its own custodian. A failed identity or approval check stops before effects.

<figure class="pl-architecture-diagram pl-architecture-diagram--system pl-architecture-diagram--wide pl-storage-map">
  <div class="pl-architecture-diagram__viewport">
    <a class="pl-architecture-diagram__link" href="../../../../assets/development-storage/zones/light.svg" aria-label="Open full-size The current user can request a review. Protected evidence requires its own custodian. A failed identity or approval check stops before effects.">
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--light" src="../../../../assets/development-storage/zones/light.svg" alt="The current user can request a review. Protected evidence requires its own custodian. A failed identity or approval check stops before effects." loading="lazy" decoding="async" />
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--dark" src="../../../../assets/development-storage/zones/dark.svg" alt="The current user can request a review. Protected evidence requires its own custodian. A failed identity or approval check stops before effects." loading="lazy" decoding="async" />
    </a>
  </div>
  <figcaption>The current user can request a review. Protected evidence requires its own custodian. A failed identity or approval check stops before effects. <a href="../../../../assets/development-storage/zones/light.svg">View full-size diagram</a></figcaption>
</figure>


[Light SVG](../../../assets/development-storage/zones/light.svg) · [Dark SVG](../../../assets/development-storage/zones/dark.svg)

Open either SVG for component links. Solid arrows show interactions, dotted arrows show evidence. Boxes group ownership.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | developer | explicit request | lifecycle |
    | trust | independently bound proof | lifecycle |
    | lifecycle | revalidate custody | guest |
    | lifecycle | provider boundary | destination |
    | developer | opt in | watch |
    | watch | fixed messages only | desktop |


Sources · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_capacity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_capacity.py) · [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py) · [dev_storage_provider.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_provider.py) · [qualification_trust_capsule.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_trust_capsule.py) · [Program.cs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage-watch/windows/Program.cs) · [storage_watch_db.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_db.py)

[Platform prerequisites](../../../development/storage/platforms.md) · [Evidence scope](evidence.md)
