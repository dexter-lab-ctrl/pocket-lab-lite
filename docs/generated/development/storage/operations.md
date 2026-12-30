---
title: "Maintenance and producer commands"
description: "Source-derived reference for the local development checkout."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: 9f0f5f154840efe6280f458e26307dbd20422bacc3ac4f58ff71d861479e89b9
validation_status: generated
---

# Maintenance and producer commands

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Source-derived reference for the local development checkout.

138 storage definitions and 39 adjacent definitions across the reference. [Everyday storage commands](everyday.md) · [Maintenance and producer commands](operations.md) · [Policy, lifecycle and recovery](recovery.md) · [Hygiene and policy qualification](baseline.md) · [Producer assurance](assurance.md) · [Maintenance qualification](qualification.md) · [Protected host and adjacent tasks](adjacent.md)

Run from the Linux checkout with Task and the locked development environment. A Task error may wrap the handler exit. Exit 0 alone never grants permission. Templates marked with angle brackets describe prerequisites, not commands to paste. Read [platforms](../../../development/storage/platforms.md) and [qualification limits](evidence.md) first.

| Task | Boundary |
| --- | --- |
| [lite:dev:storage:alerts:acknowledge](operations.md#task-lite_c_dev_c_storage_c_alerts_c_acknowledge) | Local acknowledgement |
| [lite:dev:storage:maintenance:assisted](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_assisted) | Evidence refresh |
| [lite:dev:storage:maintenance:automatic](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_automatic) | Evidence refresh |
| [lite:dev:storage:maintenance:observe](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_observe) | Evidence refresh |
| [lite:dev:storage:maintenance:pause](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_pause) | Local configuration |
| [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview) | Read-only inspection |
| [lite:dev:storage:maintenance:resume](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_resume) | Local configuration |
| [lite:dev:storage:maintenance:schedule:disable](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_disable) | Local configuration |
| [lite:dev:storage:maintenance:schedule:enable](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_enable) | Local configuration |
| [lite:dev:storage:maintenance:schedule:status](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_status) | Read-only inspection |
| [lite:dev:storage:maintenance:status](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_status) | Read-only inspection |
| [lite:dev:storage:notifications:disable](operations.md#task-lite_c_dev_c_storage_c_notifications_c_disable) | Local configuration |
| [lite:dev:storage:notifications:enable](operations.md#task-lite_c_dev_c_storage_c_notifications_c_enable) | Local configuration |
| [lite:dev:storage:notifications:test](operations.md#task-lite_c_dev_c_storage_c_notifications_c_test) | Desktop delivery |
| [lite:dev:storage:p4:browser:managed](operations.md#task-lite_c_dev_c_storage_c_p4_c_browser_c_managed) | Producer work |
| [lite:dev:storage:p4:cache:regenerate](operations.md#task-lite_c_dev_c_storage_c_p4_c_cache_c_regenerate) | Producer work |
| [lite:dev:storage:p4:source:managed](operations.md#task-lite_c_dev_c_storage_c_p4_c_source_c_managed) | Producer work |
| [lite:dev:storage:p5:r02:status](operations.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_status) | Read-only inspection |


## `lite:dev:storage:alerts:acknowledge` {#task-lite_c_dev_c_storage_c_alerts_c_acknowledge}

Acknowledge one exact alert locally without recovery.

**Local acknowledgement** · Requires one exact open occurrence. Writes advisory metadata. No resolution or undo implied. Inspect history for recurrence.

Invocation · `<reviewed prerequisites> task lite:dev:storage:alerts:acknowledge -- --alert-id <ALERT-ID>`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-watch/v1 status and command. Failed, unavailable, uncertain or deferred exits 2. Only alerts permits interactive review.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--alert-id` | str | required | unset | — |


[Guide](../../../development/storage/watch.md) · [Component](system.md#component-watch) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_watch_cli.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_cli.py)

    Related inspection or validation · [lite:dev:storage:alerts](everyday.md#task-lite_c_dev_c_storage_c_alerts)


## `lite:dev:storage:maintenance:assisted` {#task-lite_c_dev_c_storage_c_maintenance_c_assisted}

Prepare exact reviewed archive proposals with P3 approval.

**Evidence refresh** · Expect bounded ledger and derived writes. Observe can submit opted-in alerts. Inspect history before retry. Keep the last committed observation.

Invocation · `<reviewed prerequisites> task lite:dev:storage:maintenance:assisted`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:maintenance:automatic` {#task-lite_c_dev_c_storage_c_maintenance_c_automatic}

Evaluate automatic eligibility and fail closed without standing authority.

**Evidence refresh** · Expect bounded ledger and derived writes. Observe can submit opted-in alerts. Inspect history before retry. Keep the last committed observation.

Invocation · `<reviewed prerequisites> task lite:dev:storage:maintenance:automatic`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:maintenance:observe` {#task-lite_c_dev_c_storage_c_maintenance_c_observe}

Observe bounded developer storage without lifecycle mutation.

**Evidence refresh** · Expect bounded ledger and derived writes. Observe can submit opted-in alerts. Inspect history before retry. Keep the last committed observation.

Invocation · `<reviewed prerequisites> task lite:dev:storage:maintenance:observe`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

VS Code · [Pocket Lab Lite · Storage: Observe (refresh evidence)](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:maintenance:pause` {#task-lite_c_dev_c_storage_c_maintenance_c_pause}

Pause new maintenance runs.

**Local configuration** · Only the current user should change preferences or scheduling. Review status and restore the previous setting. Disabling a timer leaves running work alone.

Invocation · `<reviewed prerequisites> task lite:dev:storage:maintenance:pause`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:maintenance:preview` {#task-lite_c_dev_c_storage_c_maintenance_c_preview}

Read-only maintenance preview.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:maintenance:preview`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

VS Code · [Pocket Lab Lite · Storage: Preview](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Inspection route for `P5_ACCOUNTING_COVERAGE_INCOMPLETE`, `P5_ACCOUNTING_DEADLINE`, `P5_ACCOUNTING_INVALIDATED`, `P5_ACCOUNTING_LOCK_BUSY`, `P5_ACCOUNTING_STALE`

    Related inspection or validation · [lite:dev:storage:maintenance:status](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_status)


## `lite:dev:storage:maintenance:resume` {#task-lite_c_dev_c_storage_c_maintenance_c_resume}

Resume new maintenance observations.

**Local configuration** · Only the current user should change preferences or scheduling. Review status and restore the previous setting. Disabling a timer leaves running work alone.

Invocation · `<reviewed prerequisites> task lite:dev:storage:maintenance:resume`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:maintenance:schedule:disable` {#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_disable}

Disable future Observe timer invocations.

**Local configuration** · Only the current user should change preferences or scheduling. Review status and restore the previous setting. Disabling a timer leaves running work alone.

Invocation · `<reviewed prerequisites> task lite:dev:storage:maintenance:schedule:disable`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-schedule) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:maintenance:schedule:status](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_status)


## `lite:dev:storage:maintenance:schedule:enable` {#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_enable}

Explicitly enable optional user Observe timer.

**Local configuration** · Only the current user should change preferences or scheduling. Review status and restore the previous setting. Disabling a timer leaves running work alone.

Invocation · `<reviewed prerequisites> task lite:dev:storage:maintenance:schedule:enable`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-schedule) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:maintenance:schedule:status](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_status)


## `lite:dev:storage:maintenance:schedule:status` {#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_status}

Read-only user timer status.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:maintenance:schedule:status`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-schedule) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Inspection route for `P5_SYSTEMD_UNAVAILABLE_USE_MANUAL_TASK`


## `lite:dev:storage:maintenance:status` {#task-lite_c_dev_c_storage_c_maintenance_c_status}

Read-only cached maintenance status.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:maintenance:status`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

VS Code · [Pocket Lab Lite · Storage: Overview](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/capacity.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:notifications:disable` {#task-lite_c_dev_c_storage_c_notifications_c_disable}

Stop desktop delivery and cancel waiting attempts.

**Local configuration** · Only the current user should change preferences or scheduling. Review status and restore the previous setting. Disabling a timer leaves running work alone.

Invocation · `<reviewed prerequisites> task lite:dev:storage:notifications:disable`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-watch/v1 status and command. Failed, unavailable, uncertain or deferred exits 2. Only alerts permits interactive review.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |


[Guide](../../../development/storage/notifications.md) · [Component](system.md#component-watch) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_watch_cli.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_cli.py)

    Related inspection or validation · [lite:dev:storage:alerts](everyday.md#task-lite_c_dev_c_storage_c_alerts)


## `lite:dev:storage:notifications:enable` {#task-lite_c_dev_c_storage_c_notifications_c_enable}

Select one optional adapter and local delivery policy.

**Local configuration** · Only the current user should change preferences or scheduling. Review status and restore the previous setting. Disabling a timer leaves running work alone.

Invocation · `<reviewed prerequisites> task lite:dev:storage:notifications:enable -- --adapter <ADAPTER>`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-watch/v1 status and command. Failed, unavailable, uncertain or deferred exits 2. Only alerts permits interactive review. Windows and macOS require independent POCKETLAB_WATCH_HELPER and POCKETLAB_WATCH_SHA256. WSL2 also requires WSL_INTEROP. Cooldown 60–86400 seconds. Attempts 1–3. Enable replaces the previous waiting queue.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--adapter` | str | required | unset | linux, windows, macos |
| `--minimum` | str | optional | `"warning"` | critical, warning |
| `--cooldown` | int | optional | `900` | — |
| `--attempts` | int | optional | `2` | — |
| `--recovery` | flag | optional | `false` | — |
| `--helper` | str | optional | `""` | — |
| `--sha256` | str | optional | `""` | — |


[Guide](../../../development/storage/notifications.md) · [Component](system.md#component-watch) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_watch_cli.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_cli.py)

    Related inspection or validation · [lite:dev:storage:alerts](everyday.md#task-lite_c_dev_c_storage_c_alerts)


## `lite:dev:storage:notifications:test` {#task-lite_c_dev_c_storage_c_notifications_c_test}

Explicitly submit one benign local test to the enabled adapter.

**Desktop delivery** · Requires explicit consent for one synthetic message and a ready adapter. A submission cannot be recalled. Inspect status before considering another.

Invocation · `<reviewed prerequisites> task lite:dev:storage:notifications:test`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-watch/v1 status and command. Failed, unavailable, uncertain or deferred exits 2. Only alerts permits interactive review. Windows and macOS require independent POCKETLAB_WATCH_HELPER and POCKETLAB_WATCH_SHA256. WSL2 also requires WSL_INTEROP.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |


[Guide](../../../development/storage/notifications.md) · [Component](system.md#component-watch) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_watch_cli.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_cli.py)

    Related inspection or validation · [lite:dev:storage:alerts](everyday.md#task-lite_c_dev_c_storage_c_alerts)


## `lite:dev:storage:p4:browser:managed` {#task-lite_c_dev_c_storage_c_p4_c_browser_c_managed}

Explicit opt-in managed mocked browser run (retains protected reports; no live runtime).

**Producer work** · Requires explicit intent, tools, fresh admission and peak space. Leave protected outputs intact. Check R03 before restarting an interrupted run.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:browser:managed`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Mock browser run and terminal receipt. Inspect child exit_code. Setup errors can exit 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

Producer · [browser-tests](producers.md#producer-browser-tests)

[Guide](../../../development/storage/produce.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_browser.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_browser.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:cache:regenerate` {#task-lite_c_dev_c_storage_c_p4_c_cache_c_regenerate}

Explicit fresh bounded GitHub/PyPI tool-cache generation (no retirement).

**Producer work** · Requires explicit intent, tools, fresh admission and peak space. Leave protected outputs intact. Check R03 before restarting an interrupted run.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:cache:regenerate`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. New cache generation and protected owner. Success 0, refusal 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

Wrapper inputs (names only) · `POCKETLAB_P4_CACHE_INTENT`, `POCKETLAB_P4_TOOL_ID`

Producer · [developer-tool-cache](producers.md#producer-developer-tool-cache)

[Guide](../../../development/storage/produce.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_cache_generation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_cache_generation.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:source:managed` {#task-lite_c_dev_c_storage_c_p4_c_source_c_managed}

Explicit managed developer source package; protected local artifact, never a release.

**Producer work** · Requires explicit intent, tools, fresh admission and peak space. Leave protected outputs intact. Check R03 before restarting an interrupted run.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:source:managed`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Developer package outcome. Completed exits 0, other outcomes 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

Producer · [source-packaging](producers.md#producer-source-packaging)

[Guide](../../../development/storage/produce.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_package_producer.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_package_producer.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p5:r02:status` {#task-lite_c_dev_c_storage_c_p5_c_r02_c_status}

Read-only P5 R02 measurement status (no producer execution).

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:p5:r02:status`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Measurement status and stage demand. Error exits 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

VS Code · [Pocket Lab Lite · Storage: Producer Measurements](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/produce.md) · [Component](system.md#component-peaks) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r02-measurement.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_r02_measurement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r02_measurement.py)

    Related inspection or validation · [lite:dev:storage:p5:r02:admission](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_admission)
