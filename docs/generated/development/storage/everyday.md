---
title: "Everyday storage commands"
description: "Source-derived reference for the local development checkout."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: 2e7bdc070531eba98987c448f58edd13c2436556442d373ac297304a0da28d8d
validation_status: generated
---

# Everyday storage commands

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Source-derived reference for the local development checkout.

138 storage definitions and 39 adjacent definitions across the reference. [Everyday storage commands](everyday.md) · [Maintenance and producer commands](operations.md) · [Policy, lifecycle and recovery](recovery.md) · [Hygiene and policy qualification](baseline.md) · [Producer assurance](assurance.md) · [Maintenance qualification](qualification.md) · [Protected host and adjacent tasks](adjacent.md)

Run from the Linux checkout with Task and the locked development environment. A Task error may wrap the handler exit. Exit 0 alone never grants permission. Templates marked with angle brackets describe prerequisites, not commands to paste. Read [platforms](../../../development/storage/platforms.md) and [qualification limits](evidence.md) first.

| Task | Boundary |
| --- | --- |
| [lite:dev:storage](everyday.md#task-lite_c_dev_c_storage) | Inspection with explicit refresh |
| [lite:dev:storage:alerts](everyday.md#task-lite_c_dev_c_storage_c_alerts) | Read-only inspection |
| [lite:dev:storage:completion](everyday.md#task-lite_c_dev_c_storage_c_completion) | Read-only inspection |
| [lite:dev:storage:doctor](everyday.md#task-lite_c_dev_c_storage_c_doctor) | Read-only inspection |
| [lite:dev:storage:help](everyday.md#task-lite_c_dev_c_storage_c_help) | Read-only inspection |
| [lite:dev:storage:insights](everyday.md#task-lite_c_dev_c_storage_c_insights) | Read-only inspection |
| [lite:dev:storage:notifications:status](everyday.md#task-lite_c_dev_c_storage_c_notifications_c_status) | Read-only inspection |
| [lite:dev:storage:preflight](everyday.md#task-lite_c_dev_c_storage_c_preflight) | Read-only inspection |
| [lite:dev:storage:terminal:summary](everyday.md#task-lite_c_dev_c_storage_c_terminal_c_summary) | Read-only inspection |


## `lite:dev:storage` {#task-lite_c_dev_c_storage}

Browse development storage and explicitly request bounded Observe.

**Inspection with explicit refresh** · Use a TTY to browse. Observe needs a separate selection. Quit with q. A confirmed Observe can append evidence and trigger Watch.

Invocation · `task lite:dev:storage`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. Console menu or commands JSON. Returns last selection, 130 on interrupt.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/first.md) · [Component](system.md#component-terminal) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py)

    Related inspection or validation · [lite:dev:storage:completion](everyday.md#task-lite_c_dev_c_storage_c_completion)


## `lite:dev:storage:alerts` {#task-lite_c_dev_c_storage_c_alerts}

Review recorded alerts or bounded history.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Illustration from [synthetic fixtures](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/fixtures/docs/development-storage.json). No live observation.

```json
{
  "command": "alerts",
  "entries": [],
  "execution_authorization": false,
  "history": false,
  "more": false,
  "page": 1,
  "schema_version": "storage-watch/v1",
  "status": "no_store"
}
```

Invocation · `task lite:dev:storage:alerts`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-watch/v1 status and command. Failed, unavailable, uncertain or deferred exits 2. Only alerts permits interactive review.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--history` | flag | optional | `false` | — |
| `--severity` | str | optional | unset | critical, warning |
| `--rule` | str | optional | unset | physical, managed, growth, coverage, recovery, admission, lifecycle |
| `--state` | str | optional | unset | open, resolved |
| `--days` | int | optional | unset | 1..30 |
| `--page` | int | optional | `1` | 1..64 |
| `--producer` | str | optional | unset | browser-tests, coordinated-runtime, developer-tool-cache, pocketlab-lite.docs-playwright, qualification-controller, release-dry-run, source-packaging |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

VS Code · [Pocket Lab Lite · Storage: Alerts](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/watch.md) · [Component](system.md#component-watch) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_watch_cli.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_cli.py)

    Inspection route for `P3_FENCE_CLEAR`, `P5_R03_FINALIZATION_MISSING`, `P5_R03_TERMINAL_VERIFIED`, `WATCH_COVERAGE_COMPLETE`, `WATCH_COVERAGE_LOST`, `WATCH_GROWTH_STOPPED`, `WATCH_HOST_CRITICAL`, `WATCH_HOST_HIGH`, `WATCH_HOST_NORMAL`, `WATCH_HOST_WARNING`, `WATCH_MANAGED_HIGH`, `WATCH_MANAGED_LOW`, `WATCH_SLOT_SETTLED`, `WATCH_SUSTAINED_GROWTH`

    Related inspection or validation · [lite:dev:storage:notifications:status](everyday.md#task-lite_c_dev_c_storage_c_notifications_c_status)


## `lite:dev:storage:completion` {#task-lite_c_dev_c_storage_c_completion}

Print static storage task completion for Bash or Zsh without installation.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:completion -- --shell bash`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-productivity/v1 status, as_of and command. Blocked, unknown or recovery_required exits 2. Completion defaults to shell text.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--shell` | str | required | unset | bash, zsh |


[Guide](../../../development/storage/tools.md) · [Component](system.md#component-terminal) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_productivity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_productivity.py)

    Related inspection or validation · [lite:dev:storage:doctor](everyday.md#task-lite_c_dev_c_storage_c_doctor)


## `lite:dev:storage:doctor` {#task-lite_c_dev_c_storage_c_doctor}

Diagnose storage evidence and capacity without running Observe.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:doctor -- --json`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-productivity/v1 status, as_of and command. Blocked, unknown or recovery_required exits 2. Completion defaults to shell text.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |


VS Code · [Pocket Lab Lite · Storage: Doctor](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/terminal.md) · [Component](system.md#component-terminal) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_productivity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_productivity.py)

    Inspection route for `CACHE_TEMP_UNPROVEN`, `P3_LOCK_BUSY`, `P3_PRIVATE_OWNERSHIP_REQUIRED`, `P3_REFERENCE_AUTHORITY_INCOMPLETE`, `P4_ACCOUNTING_ENFORCEMENT_STANDARD_BYTES_INSUFFICIENT`, `P4_ACCOUNTING_ENFORCEMENT_STANDARD_INODES_INSUFFICIENT`, `P5_PAUSED`, `P5_PHYSICAL_CAPACITY_INSUFFICIENT`, `P5_PHYSICAL_CAPACITY_UNPROVEN`, `P5_PHYSICAL_PREFERRED_TARGET`, `P5_PRODUCER_CAPACITY_UNPROVEN`, `P5_PRODUCER_PATH_SYMLINK`, `P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE`, `P5_SOURCE_PACKAGE_TMPDIR_BACKING_CHANGED`, `P5_SOURCE_PACKAGE_TMPDIR_UNAVAILABLE`, `P5_STANDING_AUTHORIZATION_UNSUPPORTED`

    Related inspection or validation · [lite:dev:storage:completion](everyday.md#task-lite_c_dev_c_storage_c_completion)


## `lite:dev:storage:help` {#task-lite_c_dev_c_storage_c_help}

Search local storage tasks by category, producer or reason code.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:help -- --search recovery`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-productivity/v1 status, as_of and command. Blocked, unknown or recovery_required exits 2. Completion defaults to shell text. Search accepts at most 80 printable characters.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--search` | str | optional | `""` | — |


[Guide](../../../development/storage/terminal.md) · [Component](system.md#component-terminal) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_productivity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_productivity.py)

    Related inspection or validation · [lite:dev:storage:completion](everyday.md#task-lite_c_dev_c_storage_c_completion)


## `lite:dev:storage:insights` {#task-lite_c_dev_c_storage_c_insights}

Review up to seven UTC days of recorded observations and bounded receipts.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:insights -- --days 7`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-productivity/v1 status, as_of and command. Blocked, unknown or recovery_required exits 2. Completion defaults to shell text.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--days` | int | optional | `7` | 1..7 |


VS Code · [Pocket Lab Lite · Storage: Insights](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/insights.md) · [Component](system.md#component-insights) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_productivity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_productivity.py)


## `lite:dev:storage:notifications:status` {#task-lite_c_dev_c_storage_c_notifications_c_status}

Inspect optional local desktop capability.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:notifications:status`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-watch/v1 status and command. Failed, unavailable, uncertain or deferred exits 2. Only alerts permits interactive review. Windows and macOS require independent POCKETLAB_WATCH_HELPER and POCKETLAB_WATCH_SHA256. WSL2 also requires WSL_INTEROP.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |


[Guide](../../../development/storage/notifications.md) · [Component](system.md#component-watch) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_watch_cli.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_cli.py)

    Inspection route for `WATCH_BUSY`, `WATCH_CAPACITY`, `WATCH_CONFIG_INVALID`, `WATCH_CORRUPT`, `WATCH_INTERRUPTED`, `WATCH_MISSING`, `WATCH_SELECTION_INVALID`, `WATCH_UNSAFE`

    Related inspection or validation · [lite:dev:storage:alerts](everyday.md#task-lite_c_dev_c_storage_c_alerts)


## `lite:dev:storage:preflight` {#task-lite_c_dev_c_storage_c_preflight}

Assess one managed producer peak without reserving storage.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Advisory full-peak estimate. The producer rechecks capacity and creates any reservation. Possible dispositions · `blocked`, `proceed`, `proceed_with_warning`, `unknown`. A missing measurement cannot reduce initial demand.

Illustration from [synthetic fixtures](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/fixtures/docs/development-storage.json). No live observation.

```json
{
  "as_of": "2026-01-01T00:00:00Z",
  "command": "preflight",
  "execution_authorization": false,
  "reason_code": "P5_ACCOUNTING_COVERAGE_INCOMPLETE",
  "reservation_created": false,
  "schema_version": "storage-productivity/v1",
  "status": "unknown"
}
```

Invocation · `task lite:dev:storage:preflight -- --producer source-packaging`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. storage-productivity/v1 status, as_of and command. Blocked, unknown or recovery_required exits 2. Completion defaults to shell text.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--producer` | str | required | unset | browser-tests, developer-tool-cache, qualification-controller, source-packaging |


VS Code · [Pocket Lab Lite · Storage: Preflight](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/.vscode/tasks.json)

[Guide](../../../development/storage/terminal.md) · [Component](system.md#component-terminal) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_productivity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_productivity.py)

    Related inspection or validation · [lite:dev:storage:completion](everyday.md#task-lite_c_dev_c_storage_c_completion)


## `lite:dev:storage:terminal:summary` {#task-lite_c_dev_c_storage_c_terminal_c_summary}

Show selected fields from one existing storage JSON report on stdin.

**Read-only inspection** · Use current checkout evidence. No reservation or cleanup. Stop on unknown evidence. Keep the original records.

Invocation · `task lite:dev:storage:terminal:summary`

Options after `--` are parsed as one quoted Task argument. Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default. One JSON object on stdin, up to 512 KiB. Output is an unverified projection. Invalid input exits 2.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--format` | str | optional | unset | json, text, rich |
| `--json` | flag | optional | unset | — |
| `--interactive` | flag | optional | `false` | — |


Interactive display requires a suitable TTY and a review-enabled path. JSON and protected contexts suppress rich review. The flag adds no action.

[Guide](../../../development/storage/terminal.md) · [Component](system.md#component-terminal) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [storage_report.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_report.py)

    Related inspection or validation · [lite:dev:storage:completion](everyday.md#task-lite_c_dev_c_storage_c_completion)
