---
title: "Producer integration and authority"
description: "Inspect the namespace owner, supported profile, references and active leases together. A producer can write a report without being authorized to retire it."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: 9f0f5f154840efe6280f458e26307dbd20422bacc3ac4f58ff71d861479e89b9
validation_status: generated
---

# Producer integration and authority

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Inspect the namespace owner, supported profile, references and active leases together. A producer can write a report without being authorized to retire it.

## Who can authorize an effect {#view-authority}

Follow the producer through shared admission and resource accounting. A reference or lease can veto the action even with a supported profile.

<figure class="pl-architecture-diagram pl-architecture-diagram--system pl-architecture-diagram--wide pl-storage-map">
  <div class="pl-architecture-diagram__viewport">
    <a class="pl-architecture-diagram__link" href="../../../../assets/development-storage/authority/light.svg" aria-label="Open full-size Follow the producer through shared admission and resource accounting. A reference or lease can veto the action even with a supported profile.">
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--light" src="../../../../assets/development-storage/authority/light.svg" alt="Follow the producer through shared admission and resource accounting. A reference or lease can veto the action even with a supported profile." loading="lazy" decoding="async" />
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--dark" src="../../../../assets/development-storage/authority/dark.svg" alt="Follow the producer through shared admission and resource accounting. A reference or lease can veto the action even with a supported profile." loading="lazy" decoding="async" />
    </a>
  </div>
  <figcaption>Follow the producer through shared admission and resource accounting. A reference or lease can veto the action even with a supported profile. <a href="../../../../assets/development-storage/authority/light.svg">View full-size diagram</a></figcaption>
</figure>


[Light SVG](../../../assets/development-storage/authority/light.svg) · [Dark SVG](../../../assets/development-storage/authority/dark.svg)

Open either SVG for component links. Solid arrows show interactions, dotted arrows show evidence. Boxes group ownership.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | producers | shared admission | coordination |
    | producers | stage samples | peaks |
    | producers | consumer closure and leases | lifecycle |
    | trust | profile evidence | lifecycle |
    | lifecycle | demands original proof | recovery |
    | allocation | coverage facts | maintenance |
    | producers | dirty scopes | maintenance |


Sources · [dev_storage_accounting_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_sqlite.py) · [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py) · [dev_storage_maintenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_maintenance.py) · [dev_storage_p5_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_recovery.py) · [dev_storage_r02_measurement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r02_measurement.py) · [dev_storage_r04_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r04_coordination.py) · [dev_storage_references.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_references.py) · [qualification_trust_capsule.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_trust_capsule.py)

## From admission to cleanup {#view-execution}

Only the producer can remove its own eligible scratch. A report or interrupted run needs a different decision.

```mermaid
flowchart TD
    accTitle: From admission to cleanup
    accDescr: Only the producer can remove its own eligible scratch. A report or interrupted run needs a different decision.
    Preview -->|"advisory only"| Admission
    Admission -->|"floor or fence fails"| Stop
    Admission -->|"current capacity proven"| Reserve
    Reserve -->|"bind owner"| Run
    Run -->|"terminal evidence"| Account
    Account -->|"successful owned scratch"| Finalize
    Run -->|"interrupted"| Preserve
    Account -->|"diagnostic report"| Preserve
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | Preview | advisory only | Admission |
    | Admission | floor or fence fails | Stop |
    | Admission | current capacity proven | Reserve |
    | Reserve | bind owner | Run |
    | Run | terminal evidence | Account |
    | Account | successful owned scratch | Finalize |
    | Run | interrupted | Preserve |
    | Account | diagnostic report | Preserve |


Sources · [dev_storage_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_admission.py) · [dev_storage_package_producer.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_package_producer.py) · [docs_scratch_lifecycle.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/docs_scratch_lifecycle.py)

## Resource profiles and activation

Limits are code expressions in [dev_storage_profiles.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_profiles.py). MIB and GIB use powers of 1024. A class still needs current, separately scoped [activation evidence](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_activation.py).

??? info "p4-managed-cache-payload/v1"

    | Limit | Expression |
    | --- | --- |
    | max_members | 513 |
    | max_depth | 1 |
    | max_path | 200 |
    | max_file_bytes | 256 * MIB |
    | max_total_bytes | 2 * GIB |
    | max_inventory_bytes | 128 * 1024 |
    | max_archive_bytes | 2 * GIB + 16 * MIB |
    | work_seconds | 900 |
    | hash_seconds | 120 |
    | execution_integrated | True |


??? info "p4-managed-compressed-package/v1"

    | Limit | Expression |
    | --- | --- |
    | max_members | 1 |
    | max_depth | 0 |
    | max_path | 200 |
    | max_file_bytes | 4 * GIB |
    | max_total_bytes | 4 * GIB |
    | max_inventory_bytes | 1024 |
    | max_archive_bytes | 4 * GIB + 16 * MIB |
    | work_seconds | 1800 |
    | hash_seconds | 600 |
    | execution_integrated | True |


??? info "p4-small-completion-summary/v1"

    | Limit | Expression |
    | --- | --- |
    | max_members | 1 |
    | max_depth | 0 |
    | max_path | 200 |
    | max_file_bytes | 4096 |
    | max_total_bytes | 4096 |
    | max_inventory_bytes | 1024 |
    | max_archive_bytes | 2 * MIB |
    | work_seconds | 120 |
    | hash_seconds | 30 |
    | execution_integrated | True |


??? info "p4-generated-tree/v1"

    | Limit | Expression |
    | --- | --- |
    | max_members | 768 |
    | max_depth | 16 |
    | max_path | 200 |
    | max_file_bytes | 256 * MIB |
    | max_total_bytes | 2 * GIB |
    | max_inventory_bytes | 128 * 1024 |
    | max_archive_bytes | 2 * GIB + 16 * MIB |
    | work_seconds | 600 |
    | hash_seconds | 120 |
    | execution_integrated | True |


??? info "p4-large-compressed-file/v1"

    | Limit | Expression |
    | --- | --- |
    | max_members | 1 |
    | max_depth | 0 |
    | max_path | 200 |
    | max_file_bytes | 4 * GIB |
    | max_total_bytes | 4 * GIB |
    | max_inventory_bytes | 1024 |
    | max_archive_bytes | 4 * GIB + 16 * MIB |
    | work_seconds | 1800 |
    | hash_seconds | 600 |
    | execution_integrated | True |


Base P4 scopes · archive, restore. Additional cache-only scopes · quarantine, retire. Recovery remains bound to the original capability.

| Component producer | Summary class |
| --- | --- |
| security-assurance | sanitized-validation-summary |
| qualification-controller | controller-cleanup-summary |
| coordinated-runtime | runtime-cleanup-summary |


Docs and browser summaries use `deterministic-completion-summary`, with `sanitized-test-report-tree` for qualifying report trees. Source packages use `developer-source-package`. Tool caches use `managed-cache-generation-payload`.

## Ownership by namespace

Match by `longest-canonical-namespace`. Registration describes accountability. Actual operations additionally require a supported class, current activation and no veto. [producer-registry.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.json) · [dev_storage_profiles.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_profiles.py)

### pocketlab-lite.docs-playwright {#producer-pocketlab-lite.docs-playwright}

| Responsibility | Declared scope |
| --- | --- |
| display name | Managed documentation |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | .pocketlab-dev/validation/docs-scratch, .pocketlab-dev/tmp/playwright |
| artifact types | successful_managed_scratch, abandoned_scratch, failed_diagnostics, routine_report, lifecycle_metadata, interrupted, regenerable_scratch |
| sensitivity | potentially_sensitive |
| capability | supported |
| manifest types | docs manifest v2, p4-summary-owner, p4-report-owner |
| receipt types | docs receipt v2 |
| lifecycle authority | P1A producer finalization |
| state normalization | running/failed/interrupted/completed; scratch removal separate from reports |
| consumer reference sources | preserved_artifacts, persistent evidence, fixed copy-only summary reference closure and sealed holds |
| promotion reference sources | explicit promoted manifest |
| lease process sources | active_leases, owner_process, owned_subprocesses |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | mixed |
| dependencies | producer toolchain |
| storage tiers | local_working, protected_local, independent_backup |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | Only newly produced deterministic summaries and sanitized test-report derivatives with closed reference contracts may use independently signed, renewable copy-only local authority; original reports and legacy metadata remain protected |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [docs_scratch_lifecycle.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/docs_scratch_lifecycle.py) · [run-docs-tests.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-docs-tests.py) · [dev_storage_child_session.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_child_session.py) · [dev-scratch.sh](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev-scratch.sh) · [playwright.docs.config.ts](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/playwright.docs.config.ts) · [dev_storage_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_admission.py) · [docs_mkdocs_server.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/docs_mkdocs_server.py) · [dev_storage_summary_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_summary_authority.py) · [dev_storage_activation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_activation.py) · [dev_storage_references.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_references.py) · [dev_storage_report_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_report_authority.py) · [p4-playwright-report.ts](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/p4-playwright-report.ts) · [dev_storage_case_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_evidence.py) · [dev_storage_trust_anchor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_trust_anchor.py) · [dev_storage_anchor_service.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_anchor_service.py) · [dev_storage_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_runner.py) · [dev_storage_retained_reports.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_retained_reports.py)

    2, pocketlab-lite.p4-completion-summary/v1, pocketlab-lite.p4-summary-reference-closure/v1, pocketlab-lite.p4-activation-event/v2, pocketlab-lite.p4-sanitized-report-tree/v1, pocketlab-lite.p4-report-reference-closure/v1


### qualification-controller {#producer-qualification-controller}

| Responsibility | Declared scope |
| --- | --- |
| display name | Qualification controller |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | .pocketlab-dev/qualification-runs, .pocketlab-dev/qualification-components |
| artifact types | qualification_environment, recovery_state, lifecycle_metadata, regenerable_scratch |
| sensitivity | restricted |
| capability | partial |
| manifest types | qualification-run.json, p4-protected-root |
| receipt types |  |
| lifecycle authority | controller manifest and lease |
| state normalization | phase, outcome, cleanup, root existence separate |
| consumer reference sources | explicit owner and consumer records, fixed component summary manager namespace lock and holds |
| promotion reference sources | explicit promoted manifest |
| lease process sources | expires_at, services, trust_services |
| checkpoint recovery sources | next_action, recovery, package |
| regeneration cost | high |
| dependencies | producer toolchain |
| storage tiers | protected_local, local_working |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | New deterministic isolated component summaries are copy-only after independent scoped qualification; raw inputs, roots, evidence, references and leases remain protected. |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [qualification_controller.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_controller.py) · [dev_storage_protected.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_protected.py) · [dev_storage_component_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_component_authority.py)

    pocketlab.coordinated-runtime-qualification/v2, pocketlab-lite.p4-component-summary/v1


### coordinated-runtime {#producer-coordinated-runtime}

| Responsibility | Declared scope |
| --- | --- |
| display name | Coordinated preflight |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | .pocketlab-dev/validation/coordinated-runtime, scratch/coordinated-runtime |
| artifact types | qualification_environment, recovery_state, routine_report, lifecycle_metadata, regenerable_scratch |
| sensitivity | restricted |
| capability | partial |
| manifest types | p4-protected-root, coordinated run owner |
| receipt types | coordinated-runtime-preflight.json, coordinated run terminal |
| lifecycle authority | producer-owned evidence only |
| state normalization | cleanup.root_removed and retained-root semantics; managed owner root identity is persisted and rechecked |
| consumer reference sources | explicit owner and consumer records, fixed component summary manager namespace lock and holds |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | high |
| dependencies | producer toolchain |
| storage tiers | protected_local, local_working |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | New deterministic isolated component summaries are copy-only after independent scoped qualification; raw inputs, roots, evidence, references and leases remain protected. |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [run-coordinated-runtime-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-coordinated-runtime-qualification.py) · [dev_storage_protected.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_protected.py) · [dev_storage_runtime_provenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_runtime_provenance.py) · [dev_storage_component_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_component_authority.py)

    1, pocketlab-lite.p4-coordinated-run/v1, pocketlab-lite.p4-component-summary/v1


### browser-tests {#producer-browser-tests}

| Responsibility | Declared scope |
| --- | --- |
| display name | Managed and unmanaged browser outputs |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | .pocketlab-dev/test-results, .pocketlab-dev/playwright-report, .pocketlab-dev/raw-har, .pocketlab-dev/validation/docs-scratch/unmanaged, .pocketlab-dev/browser-runs, .pocketlab-dev/browser-summaries, .pocketlab-dev/browser-report-trees |
| artifact types | unmanaged, routine_report, failed_diagnostics, lifecycle_metadata, regenerable_scratch |
| sensitivity | potentially_sensitive |
| capability | partial |
| manifest types | managed-browser-owner, p4-summary-owner, p4-report-owner |
| receipt types | managed-browser-terminal |
| lifecycle authority | Producer-owned immutable owner and terminal records for opt-in managed mocked runs; direct invocations remain unmanaged |
| state normalization | incomplete evidence protected |
| consumer reference sources | explicit owner and consumer records, fixed copy-only summary reference closure and sealed holds |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | mixed |
| dependencies | producer toolchain |
| storage tiers | protected_local |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | Only newly produced deterministic summaries and sanitized test-report derivatives with closed reference contracts may use independently signed, renewable copy-only local authority; original reports and legacy metadata remain protected |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [playwright.config.ts](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/playwright.config.ts) · [playwright.docs.config.ts](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/playwright.docs.config.ts) · [dev_storage_browser.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_browser.py) · [playwright.managed.config.ts](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/playwright.managed.config.ts) · [dev_storage_summary_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_summary_authority.py) · [dev_storage_activation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_activation.py) · [dev_storage_references.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_references.py) · [dev_storage_report_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_report_authority.py) · [p4-playwright-report.ts](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/p4-playwright-report.ts) · [dev_storage_case_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_evidence.py) · [dev_storage_trust_anchor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_trust_anchor.py) · [dev_storage_anchor_service.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_anchor_service.py) · [dev_storage_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_runner.py) · [dev_storage_child_session.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_child_session.py) · [dev_storage_retained_reports.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_retained_reports.py)

    pocketlab-lite.managed-browser-run/v1, pocketlab-lite.p4-completion-summary/v1, pocketlab-lite.p4-summary-reference-closure/v1, pocketlab-lite.p4-activation-event/v2, pocketlab-lite.p4-sanitized-report-tree/v1, pocketlab-lite.p4-report-reference-closure/v1


### source-packaging {#producer-source-packaging}

| Responsibility | Declared scope |
| --- | --- |
| display name | Source packaging |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | .pocketlab-dev/releases |
| artifact types | historical_archive, routine_report, lifecycle_metadata, regenerable_scratch |
| sensitivity | potentially_sensitive |
| capability | partial |
| manifest types | source archive provenance, managed developer package owner |
| receipt types | managed developer package terminal |
| lifecycle authority | producer-owned evidence only |
| state normalization | incomplete evidence protected |
| consumer reference sources | explicit owner and consumer records |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | mixed |
| dependencies | producer toolchain |
| storage tiers | protected_local, local_working |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | Raw and historical source archives remain protected. New exact developer packages require signed sensitivity, namespace closure, qualified capability, external anchor and reviewed P3 plan for copy-only archive/restore/recovery; no promotion, retirement or extraction. |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [release_source_package.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/release_source_package.py) · [release-dry-run.sh](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/release-dry-run.sh) · [release_source_sbom.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/release_source_sbom.py) · [dev_storage_package_producer.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_package_producer.py) · [dev_storage_package_integrity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_package_integrity.py) · [dev_storage_package_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_package_authority.py)

    pocketlab-lite.source-archive/v1, pocketlab-lite.p4-developer-package/v1


### production-release {#producer-production-release}

| Responsibility | Declared scope |
| --- | --- |
| display name | Production release |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | dist.zip, checksums.txt, pocketlab-lite-release.json, pocketlab-lite-source.zip |
| artifact types | promoted_evidence |
| sensitivity | restricted |
| capability | recognized_unvalidated |
| manifest types |  |
| receipt types |  |
| lifecycle authority | producer-owned evidence only |
| state normalization | incomplete evidence protected |
| consumer reference sources | explicit owner and consumer records |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | high |
| dependencies | producer toolchain |
| storage tiers | protected_local |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | Recognition alone grants no ownership or disposal eligibility |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [release-dist.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.github/workflows/release-dist.yml) · [publish_trusted_release.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/publish_trusted_release.py)



### release-evidence {#producer-release-evidence}

| Responsibility | Declared scope |
| --- | --- |
| display name | Promoted release evidence |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | contracts/generated/releases, .pocketlab-dev/release-evidence |
| artifact types | promoted_evidence, recovery_state |
| sensitivity | restricted |
| capability | recognized_unvalidated |
| manifest types |  |
| receipt types |  |
| lifecycle authority | producer-owned evidence only |
| state normalization | incomplete evidence protected |
| consumer reference sources | explicit owner and consumer records |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | irreplaceable |
| dependencies | producer toolchain |
| storage tiers | protected_local, independent_backup |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | Recognition alone grants no ownership or disposal eligibility |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [publish_trusted_release.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/publish_trusted_release.py) · [backend_runtime_promotion.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/backend_runtime_promotion.py) · [coordinated_runtime_promotion.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/coordinated_runtime_promotion.py)



### security-assurance {#producer-security-assurance}

| Responsibility | Declared scope |
| --- | --- |
| display name | Security assurance and diagnostics |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | .pocketlab-dev/validation |
| artifact types | security_evidence, failed_diagnostics, regenerable_scratch |
| sensitivity | restricted |
| capability | partial |
| manifest types |  |
| receipt types | p4-validation-receipt |
| lifecycle authority | producer-owned evidence only |
| state normalization | incomplete evidence protected |
| consumer reference sources | explicit owner and consumer records, fixed component summary manager namespace lock and holds |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | high |
| dependencies | producer toolchain |
| storage tiers | protected_local, local_working |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | New deterministic isolated component summaries are copy-only after independent scoped qualification; raw inputs, roots, evidence, references and leases remain protected. |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [security_assurance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/security_assurance.py) · [security_assurance_report.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/security_assurance_report.py) · [validation_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/validation_evidence.py) · [dev_storage_protected.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_protected.py) · [dev_storage_component_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_component_authority.py)

    pocketlab-lite.p4-validation-receipt/v1, pocketlab-lite.p4-component-summary/v1


### developer-tool-cache {#producer-developer-tool-cache}

| Responsibility | Declared scope |
| --- | --- |
| display name | Reusable toolchain and caches |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | .pocketlab-dev/tools, .pocketlab-dev/tmp, .venv, node_modules |
| artifact types | reusable_cache, regenerable_scratch, abandoned_scratch, lifecycle_metadata |
| sensitivity | potentially_sensitive |
| capability | partial |
| manifest types | managed-cache-generation-owner, managed-cache-payload-owner |
| receipt types | tool-installation-receipt, managed-cache-generation-terminal |
| lifecycle authority | Exact registered fresh cache payload only; verified replacement binding and durable reverse hold; separate scoped qualification, external anchor, P2 review and exact P3 approval required. |
| state normalization | incomplete evidence protected |
| consumer reference sources | explicit owner and consumer records, immutable exact replacement binding, reverse hold and explicit operator holds |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred, bounded exclusive installer cache-root descriptor lock, managed namespace writer/readback and lifecycle descriptor lock |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | high |
| dependencies | pinned tools, network may be required |
| storage tiers | local_working, protected_local |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | Historical caches, ordinary installers, proof environments, unknown readers and whole generations remain protected. Fresh exact reusable payload only; separate scoped archive/quarantine/retire/restore/recovery qualification pending. No automatic deletion. |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


??? info "Contracts and versions"

    [documentation_security_tools.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/documentation_security_tools.py) · [dev-scratch.sh](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev-scratch.sh) · [dev_storage_protected.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_protected.py) · [dev_storage_cache_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_cache_coordination.py) · [dev_storage_cache_generation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_cache_generation.py) · [dev_storage_pypi_generation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_pypi_generation.py) · [dev_storage_cache_payload.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_cache_payload.py) · [dev_storage_cache_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_cache_authority.py)

    p4-tool-receipt/v1, pocketlab-lite.p4-cache-generation/v1, pocketlab-lite.p4-cache-generation/v2, pocketlab-lite.p4-pypi-wheelhouse/v1, pocketlab-lite.p4-cache-payload-owner/v1


### historical-archive {#producer-historical-archive}

| Responsibility | Declared scope |
| --- | --- |
| display name | Historical and externally migrated archives |
| owner | Pocket Lab Lite repository maintainers |
| namespaces | historical/archive |
| artifact types | historical_archive |
| sensitivity | restricted |
| capability | recognized_unvalidated |
| manifest types |  |
| receipt types |  |
| lifecycle authority | producer-owned evidence only |
| state normalization | incomplete evidence protected |
| consumer reference sources | explicit owner and consumer records |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | irreplaceable |
| dependencies | producer toolchain |
| storage tiers | protected_local, restricted_archive, independent_backup |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | Recognition alone grants no ownership or disposal eligibility |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


### p3-lifecycle-evidence {#producer-p3-lifecycle-evidence}

| Responsibility | Declared scope |
| --- | --- |
| owner | Pocket Lab Lite repository maintainers |
| manifest types | P3 private ownership record |
| receipt types | P3 immutable operation receipt |
| consumer reference sources | P3 operation journal |
| promotion reference sources |  |
| lease process sources | private P3 domain lock |
| checkpoint recovery sources | P3 operation journal |
| dependencies |  |
| containment | canonical relative namespace; no symlink or mount traversal |
| policy version | pocketlab-lite.dev-storage-policy/v1 |
| display name | P3 lifecycle evidence |
| namespaces | .pocketlab-dev/storage-p3 |
| artifact types | lifecycle_metadata, recovery_state |
| sensitivity | restricted |
| capability | partial |
| lifecycle authority | P3 private immutable records; no automatic retirement |
| state normalization | preserve approval, operation and recovery evidence |
| regeneration cost | irreplaceable |
| storage tiers | protected_local |
| limitations | Evidence is not executable inventory; history and recovery are bounded, no automatic purge. |


??? info "Contracts and versions"

    [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py) · [dev_storage_receipts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_receipts.py)

    1


### p3-qualification-fixture {#producer-p3-qualification-fixture}

| Responsibility | Declared scope |
| --- | --- |
| owner | Pocket Lab Lite repository maintainers |
| manifest types | P3 private ownership record |
| receipt types | P3 immutable operation receipt |
| consumer reference sources | P3 operation journal |
| promotion reference sources |  |
| lease process sources | private P3 domain lock |
| checkpoint recovery sources | P3 operation journal |
| dependencies |  |
| containment | canonical relative namespace; no symlink or mount traversal |
| policy version | pocketlab-lite.dev-storage-policy/v1 |
| display name | P3 isolated qualification fixture |
| namespaces | .pocketlab-dev/storage-p3/fixtures, .pocketlab-dev/storage-p3/quarantine, .pocketlab-dev/storage-p3/restores |
| artifact types | regenerable_scratch |
| sensitivity | routine |
| capability | supported |
| lifecycle authority | P3 isolated qualification authority, producer namespace lock and deterministic member inventory |
| state normalization | exact generated regular file, compressed file or directory tree and durable operation lineage |
| regeneration cost | low |
| storage tiers | local_working, protected_local |
| limitations | Synthetic isolated fixture only; never registers/imports existing developer or historical artifacts. |


??? info "Contracts and versions"

    [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py) · [dev_storage_receipts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_receipts.py) · [dev_storage_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_authority.py) · [dev_storage_tree.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_tree.py)

    1


### developer-storage-maintenance {#producer-developer-storage-maintenance}

| Responsibility | Declared scope |
| --- | --- |
| owner | Pocket Lab Lite repository maintainers |
| manifest types | P5 workspace-bound local configuration, P5 bounded observation cursor |
| receipt types | P5 non-authoritative latest review summary, P5 serialized producer reservation and terminal digest |
| consumer reference sources |  |
| promotion reference sources |  |
| lease process sources | P5 private directory lease |
| checkpoint recovery sources | P5 unresolved reservation slot |
| dependencies |  |
| containment | canonical relative namespace; no symlink or mount traversal |
| policy version | pocketlab-lite.dev-storage-policy/v1 |
| display name | P5 maintenance convenience state |
| namespaces | .pocketlab-dev/storage-p5 |
| artifact types | lifecycle_metadata, recovery_state |
| sensitivity | restricted |
| capability | partial |
| lifecycle authority | No lifecycle execution authority; preserve unresolved publication |
| state normalization | Bounded non-authoritative observation and hints |
| regeneration cost | irreplaceable |
| storage tiers | protected_local |
| limitations | No inventory adoption, automatic retirement or qualification grant. |


??? info "Contracts and versions"

    [dev_storage_maintenance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_maintenance.py) · [dev_storage_schedule.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_schedule.py) · [dev_storage_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_admission.py) · [dev_storage_pressure.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_pressure.py) · [dev_storage_reservation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_reservation.py)

    1


### unknown {#producer-unknown}

| Responsibility | Declared scope |
| --- | --- |
| display name | Unknown artifact |
| owner | Pocket Lab Lite repository maintainers |
| namespaces |  |
| artifact types | unknown |
| sensitivity | unknown |
| capability | unknown |
| manifest types |  |
| receipt types |  |
| lifecycle authority | producer-owned evidence only |
| state normalization | incomplete evidence protected |
| consumer reference sources | explicit owner and consumer records |
| promotion reference sources | explicit promoted manifest |
| lease process sources | producer run evidence; absence not inferred |
| checkpoint recovery sources | producer checkpoints and recovery records |
| regeneration cost | unknown |
| dependencies | producer toolchain |
| storage tiers | protected_local |
| containment | canonical relative namespace; no symlink or mount traversal |
| limitations | Recognition alone grants no ownership or disposal eligibility |
| policy version | pocketlab-lite.dev-storage-policy/v1 |


### storage-insights {#producer-storage-insights}

| Responsibility | Declared scope |
| --- | --- |
| namespace | .pocketlab-dev/storage-insights |
| members | observations.json, .next-observations.json |
| owner | scripts/dev/lite/storage_observations.py |
| classification | private-derived |


### storage-watch {#producer-storage-watch}

| Responsibility | Declared scope |
| --- | --- |
| namespace | .pocketlab-dev/storage-watch |
| members | alerts.sqlite3, alerts.sqlite3-journal |
| owner | scripts/dev/lite/storage_watch_db.py |
| classification | private-derived |
| limits | {'database': 4194304, 'journal': 4325376, 'active': 64, 'events': 512, 'deliveries': 256} |
| lifecycle authority | none |


Derived stores · [derived-producer-registry.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/derived-producer-registry.json). The release-dry-run reservation label is a separate admission identity. Never infer a P4 producer profile from that label.

[Managed work](../../../development/storage/produce.md) · [Read accounting](data.md)
