---
title: "Policy, lifecycle and recovery"
description: "Source-derived reference for the local development checkout."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: d68acfecae7f54e686c538efb66e6d82dafb335e4d6a4a9ddf5bcfc25b1107a0
validation_status: generated
---

# Policy, lifecycle and recovery

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Source-derived reference for the local development checkout.

138 storage definitions and 39 adjacent definitions across the reference. [Everyday storage commands](everyday.md) · [Maintenance and producer commands](operations.md) · [Policy, lifecycle and recovery](recovery.md) · [Hygiene and policy qualification](baseline.md) · [Producer assurance](assurance.md) · [Maintenance qualification](qualification.md) · [Protected host and adjacent tasks](adjacent.md)

Run from the Linux checkout with Task and the locked development environment. A Task error may wrap the handler exit. Exit 0 alone never grants permission. Templates marked with angle brackets describe prerequisites, not commands to paste. Read [platforms](../../../development/storage/platforms.md) and [qualification limits](evidence.md) first.

| Task | Boundary |
| --- | --- |
| [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain) | Read-only inspection |
| [lite:dev:storage:history](recovery.md#task-lite_c_dev_c_storage_c_history) | Read-only inspection |
| [lite:dev:storage:inventory](recovery.md#task-lite_c_dev_c_storage_c_inventory) | Read-only inspection |
| [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal) | Read-only inspection |
| [lite:dev:storage:p5:r03:abandonment:status](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_status) | Read-only inspection |
| [lite:dev:storage:p5:r03:reconcile](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_reconcile) | Recovery mutation |
| [lite:dev:storage:p5:r03:retained-incomplete:execute](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_execute) | Approval-bound effect |
| [lite:dev:storage:p5:r03:retained-incomplete:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_proposal) | Read-only inspection |
| [lite:dev:storage:p5:r03:retained-incomplete:status](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_status) | Read-only inspection |
| [lite:dev:storage:p5:r03:status](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_status) | Read-only inspection |
| [lite:dev:storage:p5:r04:enroll](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_enroll) | Workspace enrollment |
| [lite:dev:storage:p5:r04:reconcile](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_reconcile) | Recovery mutation |
| [lite:dev:storage:p5:r04:status](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_status) | Read-only inspection |
| [lite:dev:storage:plan](recovery.md#task-lite_c_dev_c_storage_c_plan) | Read-only inspection |
| [lite:dev:storage:policy:evaluate](recovery.md#task-lite_c_dev_c_storage_c_policy_c_evaluate) | Read-only inspection |
| [lite:dev:storage:policy:explain](recovery.md#task-lite_c_dev_c_storage_c_policy_c_explain) | Read-only inspection |
| [lite:dev:storage:policy:validate](recovery.md#task-lite_c_dev_c_storage_c_policy_c_validate) | Read-only inspection |


## `lite:dev:storage:explain` {#task-lite_c_dev_c_storage_c_explain}

Explain exact P3 artifact (POCKETLAB_STORAGE_MANIFEST and POCKETLAB_STORAGE_ARTIFACT_ID).

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `<reviewed prerequisites> task lite:dev:storage:explain`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Inventory, explanation, plan or history. Reasons, blocked state or unsuccessful operation can exit 2. History is fixed at 20 per page.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

Wrapper inputs (names only) · `POCKETLAB_STORAGE_ARTIFACT_ID`, `POCKETLAB_STORAGE_MANIFEST`

[Guide](../../../development/storage/preserve.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:history](recovery.md#task-lite_c_dev_c_storage_c_history)


## `lite:dev:storage:history` {#task-lite_c_dev_c_storage_c_history}

Bounded read-only P3 operation history.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:history`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Inventory, explanation, plan or history. Reasons, blocked state or unsuccessful operation can exit 2. History is fixed at 20 per page.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |
| `--cursor` | str | optional | unset | — |
| `--outcome` | str | optional | unset | completed, blocked, failed, interrupted, recovery_required |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

VS Code · [Pocket Lab Lite · Storage: Operation History](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/preserve.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Inspection route for `P3_UNRESOLVED_OPERATION`

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:inventory` {#task-lite_c_dev_c_storage_c_inventory}

Read-only bounded P3 producer metadata inventory.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:inventory`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Inventory, explanation, plan or history. Reasons, blocked state or unsuccessful operation can exit 2. History is fixed at 20 per page. Supply at most 32 repo-relative manifests. Measurement uses bounded metadata.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |
| `--namespace` | str | optional, repeatable | `[]` | browser, browser-report-trees, browser-summaries, cache-generations, controller-summaries, coordinated, coordinated-runs, developer-packages, docs, docs-report-trees, docs-summaries, qualification, releases, runtime-summaries, tool-receipts, validation-receipts, validation-summaries |
| `--manifest` | str | optional, repeatable | `[]` | — |
| `--measure` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/preserve.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Inspection route for `ACTIVE_LEASE`, `ACTIVE_PROCESS`, `ACTIVE_PROCESS_GROUP`, `AUDIT_HOLD`, `CHECKPOINT_PRESENT`, `CLEANUP_UNRESOLVED`, `CONFLICTING_EVIDENCE`, `CONSUMER_REFERENCE_PRESENT`, `DESTINATION_UNQUALIFIED`, `FILESYSTEM_UNCERTAIN`, `HISTORICAL_EXPOSURE_HOLD`, `INVESTIGATION_HOLD`, `MANIFEST_MISSING`, `METADATA_INCOMPLETE`, `MOUNT_UNCERTAIN`, `OPERATOR_PIN`, `OWNERSHIP_REFERENCE`, `PROCESS_IDENTITY_UNCERTAIN`, `PROCESS_SHUTDOWN_UNRESOLVED`, `PROMOTED_EVIDENCE`, `RECEIPT_MISSING`, `RECOVERY_DEPENDENCY`, `REFERENCES_INCOMPLETE`, `RELEASE_REFERENCE`, `SPECIAL_FILE_UNCERTAIN`, `SYMLINK_UNCERTAIN`

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p5:r03:abandonment:proposal` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal}

Read-only exact proposal assessment for one historical source-package reservation.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:p5:r03:abandonment:proposal`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Structured status and reason codes. Non-eligible or blocked cases can exit 2. Proposal alone settles nothing.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--reservation` | str | optional | unset | — |


[Guide](../../../development/storage/recover.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p5_abandonment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_abandonment.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_regression)


## `lite:dev:storage:p5:r03:abandonment:status` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_status}

Read-only assessment of one historical source-package reservation.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:p5:r03:abandonment:status`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Review exact status and reason codes. Blocked, unresolved or ineligible cases can exit 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |
| `--reservation` | str | optional | unset | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/recover.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p5_abandonment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_abandonment.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:reconcile` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_reconcile}

Explicit owner-verified reconciliation of one exact P5 reservation.

**Recovery mutation** · Only the owning operator with exact source and terminal evidence may reconcile. Stop on conflict. Retain the journal and request Owner review.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r03:reconcile -- --reservation <RESERVATION>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Structured status and reason codes. Non-eligible or blocked cases can exit 2. Proposal alone settles nothing.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--reservation` | str | required | unset | — |
| `--finalize-incomplete` | flag | optional | `false` | — |


[Guide](../../../development/storage/recover.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p5_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_recovery.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:retained-incomplete:execute` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_execute}

Execute one exact retained-incomplete disposition with separate Owner approval.

**Approval-bound effect** · Requires the exact separate Owner decision and matching custody. No generic undo. Preserve approval, pending state and receipt. Escalate uncertain effects.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r03:retained-incomplete:execute -- --proposal <PROPOSAL> --approval <APPROVAL>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Structured status and reason codes. Non-eligible or blocked cases can exit 2. Proposal alone settles nothing.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--proposal` | Path | required | unset | — |
| `--approval` | Path | required | unset | — |


[Guide](../../../development/storage/recover.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p5_retained_incomplete.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_retained_incomplete.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:retained-incomplete:proposal` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_proposal}

Read-only exact Owner proposal for retained-incomplete allowance accounting.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:p5:r03:retained-incomplete:proposal`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Structured status and reason codes. Non-eligible or blocked cases can exit 2. Proposal alone settles nothing.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--reservation` | str | optional | unset | — |


[Guide](../../../development/storage/recover.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p5_retained_incomplete.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_retained_incomplete.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:retained-incomplete:status` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_status}

Read-only assessment of one historical protected-incomplete source-package reservation.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:p5:r03:retained-incomplete:status`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Review exact status and reason codes. Blocked, unresolved or ineligible cases can exit 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |
| `--reservation` | str | optional | unset | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/recover.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p5_retained_incomplete.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_retained_incomplete.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:status` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_status}

Read-only exact P5 reservation recovery status (no producer execution).

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:p5:r03:status`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Review exact status and reason codes. Blocked, unresolved or ineligible cases can exit 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/recover.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p5_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p5_recovery.py)

    Inspection route for `P5_R03_ABANDONMENT_APPROVAL_EXPIRED`, `P5_R03_ABANDONMENT_APPROVAL_INVALID`, `P5_R03_ABANDONMENT_CLOSURE_CHANGED`, `P5_R03_ABANDONMENT_CLOSURE_MISSING`, `P5_R03_ABANDONMENT_COORDINATION_UNCERTAIN`, `P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN`, `P5_R03_ABANDONMENT_EVIDENCE_UNCERTAIN`, `P5_R03_ABANDONMENT_HISTORICAL_LINEAGE_INVALID`, `P5_R03_ABANDONMENT_OWNER_AUTHORITY_MISSING`, `P5_R03_ABANDONMENT_OWNER_CHANGED`, `P5_R03_ABANDONMENT_P3_ACTIVE`, `P5_R03_ABANDONMENT_PENDING_CONFLICT`, `P5_R03_ABANDONMENT_POLICY_CHANGED`, `P5_R03_ABANDONMENT_PRODUCER_UNSUPPORTED`, `P5_R03_ABANDONMENT_PROPOSAL_CHANGED`, `P5_R03_ABANDONMENT_PROPOSAL_EXPIRY_INVALID`, `P5_R03_ABANDONMENT_PROPOSAL_READY`, `P5_R03_ABANDONMENT_PUBLICATION_UNCERTAIN`, `P5_R03_ABANDONMENT_R04_ENROLLED`, `P5_R03_ABANDONMENT_SETTLED`, `P5_R03_ABANDONMENT_SETTLEMENT_CONFLICT`, `P5_R03_ABANDONMENT_WRITER_ACTIVE`, `P5_R03_ADMISSION_ROOT_CHANGED`, `P5_R03_ALREADY_ABANDONED`, `P5_R03_ALREADY_RETAINED_INCOMPLETE`, `P5_R03_ALREADY_SETTLED`, `P5_R03_ARTIFACT_EFFECTS_UNPROVEN`, `P5_R03_ARTIFACT_OWNER_FINALIZATION_REQUIRED`, `P5_R03_ARTIFACT_TERMINAL_UNPROVEN`, `P5_R03_BOOT_CHANGED`, `P5_R03_CHILD_BINDING_INVALID`, `P5_R03_COMPONENT_PUBLICATION_UNPROVEN`, `P5_R03_CONTROLLER_ALREADY_FINALIZED`, `P5_R03_CONTROLLER_CONTRACT_CHANGED`, `P5_R03_CONTROLLER_INVOCATION_REQUIRED`, `P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED`, `P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED`, `P5_R03_CONTROLLER_ROOT_CHANGED`, `P5_R03_CONTROLLER_SCOPE_INVALID`, `P5_R03_CONTROLLER_TERMINAL_UNPROVEN`, `P5_R03_DESCRIPTOR_INVALID`, `P5_R03_DOCS_CLEANUP_UNPROVEN`, `P5_R03_DOCS_DRAIN_CONFLICT`, `P5_R03_DOCS_MANIFEST_BUSY`, `P5_R03_DOCS_OWNER_SCOPE_INVALID`, `P5_R03_DOCS_SCRATCH_CHANGED`, `P5_R03_DOCS_TERMINAL_CONFLICT`, `P5_R03_EVIDENCE_ACCESS_BLOCKED`, `P5_R03_EVIDENCE_CONFLICT`, `P5_R03_EVIDENCE_MALFORMED`, `P5_R03_EVIDENCE_MISSING`, `P5_R03_EVIDENCE_PATH_CHANGED`, `P5_R03_EVIDENCE_PATH_CUSTODY_INVALID`, `P5_R03_EVIDENCE_PATH_INVALID`, `P5_R03_EVIDENCE_PATH_UNAVAILABLE`, `P5_R03_EVIDENCE_PATH_UNOWNED`, `P5_R03_EVIDENCE_PATH_UNSUPPORTED`, `P5_R03_EVIDENCE_ROOT_CHANGED`, `P5_R03_FINALIZATION_CONFLICT`, `P5_R03_INCOMPLETE_FINALIZATION_UNSUPPORTED`, `P5_R03_IO_UNCERTAIN`, `P5_R03_LEGACY_OR_UNSUPPORTED`, `P5_R03_NO_RESERVATION`, `P5_R03_OWNER_BINDING_INVALID`, `P5_R03_OWNER_BINDING_MISSING`, `P5_R03_OWNER_CHANGED`, `P5_R03_OWNER_ROOT_CHANGED`, `P5_R03_P4_OWNER_REQUIRED`, `P5_R03_PENDING_PUBLICATION_UNCERTAIN`, `P5_R03_PID_REUSED`, `P5_R03_RELEASE_ASSET_UNPROVEN`, `P5_R03_RELEASE_CHECKSUM_INVALID`, `P5_R03_RELEASE_CUSTODY_UNPROVEN`, `P5_R03_RELEASE_OWNER_FINALIZATION_REQUIRED`, `P5_R03_RELEASE_SCOPE_INVALID`, `P5_R03_RESERVATION_CHANGED`, `P5_R03_RESERVATION_ID_INVALID`, `P5_R03_ROUTE_UNSUPPORTED`, `P5_R03_RUNTIME_NATIVE_OWNER_REQUIRED`, `P5_R03_RUNTIME_ROOT_CHANGED`, `P5_R03_RUNTIME_SCOPE_INVALID`, `P5_R03_RUNTIME_TERMINAL_UNPROVEN`, `P5_R03_SETTLED`, `P5_R03_SOURCE_OR_POLICY_CHANGED`, `P5_R03_TERMINAL_BINDING_INVALID`, `P5_R03_TERMINAL_CONFLICT`, `P5_R03_TERMINAL_DRAIN_CONFLICT`, `P5_R03_WORKSPACE_CHANGED`, `P5_R03_WRAPPER_ACTIVE`, `P5_R03_WRAPPER_STATE_CHANGED`, `P5_R03_WRAPPER_UNPROVEN`, `P5_RESERVATION_UNRESOLVED`

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r04:enroll` {#task-lite_c_dev_c_storage_c_p5_c_r04_c_enroll}

Explicitly enroll the current checkout in the trusted local R04 domain.

**Workspace enrollment** · Confirm the private coordination domain with the Owner before changing links. Do not unlink a claim. Inspect R04 status and preserve both sides.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r04:enroll`

Fixed wrapper. No forwarded options. Structured status and reason codes. Non-eligible or blocked cases can exit 2. Proposal alone settles nothing.

[Guide](../../../development/storage/recover.md) · [Component](system.md#component-coordination) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r04-coordination.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_r04_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r04_coordination.py)

    Related inspection or validation · [lite:dev:storage:p5:r04:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_regression)


## `lite:dev:storage:p5:r04:reconcile` {#task-lite_c_dev_c_storage_c_p5_c_r04_c_reconcile}

Reconcile one exact R04 shared transaction through local/R03 evidence.

**Recovery mutation** · Only the owning operator with exact source and terminal evidence may reconcile. Stop on conflict. Retain the journal and request Owner review.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r04:reconcile -- --transaction <TRANSACTION>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Structured status and reason codes. Non-eligible or blocked cases can exit 2. Proposal alone settles nothing.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--transaction` | str | required | unset | — |


[Guide](../../../development/storage/recover.md) · [Component](system.md#component-coordination) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r04-coordination.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_r04_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r04_coordination.py)

    Related inspection or validation · [lite:dev:storage:p5:r04:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_regression)


## `lite:dev:storage:p5:r04:status` {#task-lite_c_dev_c_storage_c_p5_c_r04_c_status}

Read-only P5 R04 shared coordinator status (no create, settle or clear).

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:p5:r04:status`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Review exact status and reason codes. Blocked, unresolved or ineligible cases can exit 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/recover.md) · [Component](system.md#component-coordination) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r04-coordination.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_r04_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r04_coordination.py)

    Inspection route for `P5_R04_SHARED_SLOT_BUSY`, `P5_R04_WORKSPACE_NOT_ENROLLED`

    Related inspection or validation · [lite:dev:storage:p5:r04:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_regression)


## `lite:dev:storage:plan` {#task-lite_c_dev_c_storage_c_plan}

Read-only P3 plan (POCKETLAB_STORAGE_MANIFEST, POCKETLAB_STORAGE_ARTIFACT_ID, POCKETLAB_STORAGE_ACTION).

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `<reviewed prerequisites> task lite:dev:storage:plan`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Inventory, explanation, plan or history. Reasons, blocked state or unsuccessful operation can exit 2. History is fixed at 20 per page. POCKETLAB_STORAGE_ACTION choices · archive, quarantine, reconcile, recover, restore, retain, retire, review. A plan grants no approval.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

Wrapper inputs (names only) · `POCKETLAB_STORAGE_ACTION`, `POCKETLAB_STORAGE_ARTIFACT_ID`, `POCKETLAB_STORAGE_MANIFEST`

[Guide](../../../development/storage/preserve.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:policy:evaluate` {#task-lite_c_dev_c_storage_c_policy_c_evaluate}

Evaluate explicit sanitized facts with POCKETLAB_STORAGE_FACTS and POCKETLAB_STORAGE_AT.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `<reviewed prerequisites> task lite:dev:storage:policy:evaluate`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Validation, decisions or one explanation. Read veto reasons even on exit 0.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

Wrapper inputs (names only) · `POCKETLAB_STORAGE_AT`, `POCKETLAB_STORAGE_FACTS`

[Guide](../../../development/storage/preserve.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_policy.py)

    Related inspection or validation · [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)


## `lite:dev:storage:policy:explain` {#task-lite_c_dev_c_storage_c_policy_c_explain}

Explain one decision using POCKETLAB_STORAGE_ARTIFACT_ID and explicit facts/time.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `<reviewed prerequisites> task lite:dev:storage:policy:explain`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Validation, decisions or one explanation. Read veto reasons even on exit 0.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

Wrapper inputs (names only) · `POCKETLAB_STORAGE_ARTIFACT_ID`, `POCKETLAB_STORAGE_AT`, `POCKETLAB_STORAGE_FACTS`

[Guide](../../../development/storage/preserve.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_policy.py)

    Related inspection or validation · [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)


## `lite:dev:storage:policy:validate` {#task-lite_c_dev_c_storage_c_policy_c_validate}

Validate P2 declarative policy and registry (no artifact mutation).

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:policy:validate`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Validation, decisions or one explanation. Read veto reasons even on exit 0.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/preserve.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_policy.py)

    Related inspection or validation · [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)
