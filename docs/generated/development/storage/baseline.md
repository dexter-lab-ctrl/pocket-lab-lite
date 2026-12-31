---
title: "Hygiene and policy qualification"
description: "Source-derived reference for the local development checkout."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: d4add1fba294c801af5eba352173403c19cb81ac5cd56a69c984069b278fe909
validation_status: generated
---

# Hygiene and policy qualification

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Source-derived reference for the local development checkout.

138 storage definitions and 39 adjacent definitions across the reference. [Everyday storage commands](everyday.md) · [Maintenance and producer commands](operations.md) · [Policy, lifecycle and recovery](recovery.md) · [Hygiene and policy qualification](baseline.md) · [Producer assurance](assurance.md) · [Maintenance qualification](qualification.md) · [Protected host and adjacent tasks](adjacent.md)

Run from the Linux checkout with Task and the locked development environment. A Task error may wrap the handler exit. Exit 0 alone never grants permission. Templates marked with angle brackets describe prerequisites, not commands to paste. Read [platforms](../../../development/storage/platforms.md) and [qualification limits](evidence.md) first.

| Task | Boundary |
| --- | --- |
| [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression) | Isolated validation |
| [lite:dev:storage:p3:admission](baseline.md#task-lite_c_dev_c_storage_c_p3_c_admission) | Isolated validation |
| [lite:dev:storage:p3:archive](baseline.md#task-lite_c_dev_c_storage_c_p3_c_archive) | Isolated validation |
| [lite:dev:storage:p3:capacity](baseline.md#task-lite_c_dev_c_storage_c_p3_c_capacity) | Isolated validation |
| [lite:dev:storage:p3:directory-restore](baseline.md#task-lite_c_dev_c_storage_c_p3_c_directory-restore) | Isolated validation |
| [lite:dev:storage:p3:general-archive](baseline.md#task-lite_c_dev_c_storage_c_p3_c_general-archive) | Isolated validation |
| [lite:dev:storage:p3:history](baseline.md#task-lite_c_dev_c_storage_c_p3_c_history) | Isolated validation |
| [lite:dev:storage:p3:inventory](baseline.md#task-lite_c_dev_c_storage_c_p3_c_inventory) | Isolated validation |
| [lite:dev:storage:p3:provider](baseline.md#task-lite_c_dev_c_storage_c_p3_c_provider) | Isolated validation |
| [lite:dev:storage:p3:recovery](baseline.md#task-lite_c_dev_c_storage_c_p3_c_recovery) | Isolated validation |
| [lite:dev:storage:p3:regression](baseline.md#task-lite_c_dev_c_storage_c_p3_c_regression) | Isolated validation |
| [lite:dev:storage:p3:validate](baseline.md#task-lite_c_dev_c_storage_c_p3_c_validate) | Isolated validation |
| [lite:dev:storage:policy:regression](baseline.md#task-lite_c_dev_c_storage_c_policy_c_regression) | Isolated validation |
| [lite:dev:storage:productivity:regression](baseline.md#task-lite_c_dev_c_storage_c_productivity_c_regression) | Isolated validation |
| [lite:dev:storage:regression](baseline.md#task-lite_c_dev_c_storage_c_regression) | Isolated validation |
| [lite:dev:storage:release:syft](baseline.md#task-lite_c_dev_c_storage_c_release_c_syft) | Isolated validation |
| [lite:dev:storage:release:syft:actual](baseline.md#task-lite_c_dev_c_storage_c_release_c_syft_c_actual) | Protected qualification |
| [lite:dev:storage:release:zip](baseline.md#task-lite_c_dev_c_storage_c_release_c_zip) | Isolated validation |
| [lite:dev:storage:terminal:regression](baseline.md#task-lite_c_dev_c_storage_c_terminal_c_regression) | Isolated validation |
| [lite:dev:storage:watch:regression](baseline.md#task-lite_c_dev_c_storage_c_watch_c_regression) | Isolated validation |
| [lite:dev:storage:watch:validate](baseline.md#task-lite_c_dev_c_storage_c_watch_c_validate) | Isolated validation |


## `lite:dev:storage:p2:regression` {#task-lite_c_dev_c_storage_c_p2_c_regression}

Focused P2 qualification only (no live NAS or runtime).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p2:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:storage:policy:regression](baseline.md#task-lite_c_dev_c_storage_c_policy_c_regression), [lite:dev:storage:policy:validate](recovery.md#task-lite_c_dev_c_storage_c_policy_c_validate), [lite:dev:storage:release:syft](baseline.md#task-lite_c_dev_c_storage_c_release_c_syft), [lite:dev:storage:release:zip](baseline.md#task-lite_c_dev_c_storage_c_release_c_zip)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml)

    Related inspection or validation · [lite:dev:storage:policy:evaluate](recovery.md#task-lite_c_dev_c_storage_c_policy_c_evaluate)


## `lite:dev:storage:p3:admission` {#task-lite_c_dev_c_storage_c_p3_c_admission}

P3 synthetic approval, admission, locking, quarantine and retirement regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:admission`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_execution.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:archive` {#task-lite_c_dev_c_storage_c_p3_c_archive}

P3 synthetic archive, restore and interruption regressions; no live NAS.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:archive`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_archive.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_archive.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:capacity` {#task-lite_c_dev_c_storage_c_p3_c_capacity}

P3-C operation capacity and platform applicability regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:capacity`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_capacity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_capacity.py) · [test_dev_storage_p3_provider_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_provider_evidence.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:directory-restore` {#task-lite_c_dev_c_storage_c_p3_c_directory-restore}

P3-C directory restoration and compressed byte preservation.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:directory-restore`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_general.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_general.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:general-archive` {#task-lite_c_dev_c_storage_c_p3_c_general-archive}

P3-C general tree and archive format regressions (synthetic only).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:general-archive`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_general.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_general.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:history` {#task-lite_c_dev_c_storage_c_p3_c_history}

P3-C sharded history and evidence integrity regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:history`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_provider_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_provider_evidence.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:inventory` {#task-lite_c_dev_c_storage_c_p3_c_inventory}

P3 bounded inventory, measurement and plan regression fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:inventory`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_inventory.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_inventory.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:provider` {#task-lite_c_dev_c_storage_c_p3_c_provider}

P3-C local and mocked NAS provider admission; no live NAS.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:provider`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_provider_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_provider_evidence.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:recovery` {#task-lite_c_dev_c_storage_c_p3_c_recovery}

P3-C separately approved recovery and linked evidence.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:recovery`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_recovery.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:regression` {#task-lite_c_dev_c_storage_c_p3_c_regression}

All bounded P3 synthetic lifecycle regressions (no historical operations).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p3_archive.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_archive.py) · [test_dev_storage_p3_capacity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_capacity.py) · [test_dev_storage_p3_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_execution.py) · [test_dev_storage_p3_general.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_general.py) · [test_dev_storage_p3_inventory.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_inventory.py) · [test_dev_storage_p3_provider_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_provider_evidence.py) · [test_dev_storage_p3_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_recovery.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:p3:validate` {#task-lite_c_dev_c_storage_c_p3_c_validate}

P3 static compilation and schema contract regressions (qualification only).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p3:validate`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-lifecycle) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-plan.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_archive.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_archive.py) · [dev_storage_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_authority.py) · [dev_storage_capacity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_capacity.py) · [dev_storage_execution.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_execution.py) · [dev_storage_fs.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_fs.py) · [dev_storage_inventory.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_inventory.py) · [dev_storage_manager.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_manager.py) · [dev_storage_planning.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_planning.py) · [dev_storage_provider.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_provider.py) · [dev_storage_receipts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_receipts.py) · [dev_storage_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_recovery.py) · [dev_storage_tree.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_tree.py) · [test_dev_storage_p3_inventory.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p3_inventory.py)

    Related inspection or validation · [lite:dev:storage:explain](recovery.md#task-lite_c_dev_c_storage_c_explain)


## `lite:dev:storage:policy:regression` {#task-lite_c_dev_c_storage_c_policy_c_regression}

Bounded synthetic P2 policy regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:policy:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_adapters.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_adapters.py) · [test_dev_storage_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_policy.py)

    Related inspection or validation · [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)


## `lite:dev:storage:productivity:regression` {#task-lite_c_dev_c_storage_c_productivity_c_regression}

Isolated Doctor, preflight, observations, task discovery and editor contracts.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:productivity:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-terminal) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_productivity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_productivity.py)

    Related inspection or validation · [lite:dev:storage:completion](everyday.md#task-lite_c_dev_c_storage_c_completion)


## `lite:dev:storage:regression` {#task-lite_c_dev_c_storage_c_regression}

Run bounded synthetic release-packaging and documentation-scratch lifecycle regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_docs_scratch_lifecycle.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_docs_scratch_lifecycle.py) · [test_release_source_package.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_release_source_package.py)

    Related inspection or validation · [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)


## `lite:dev:storage:release:syft` {#task-lite_c_dev_c_storage_c_release_c_syft}

Bounded synthetic SBOM corrective regression (stub tool, not production Syft).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:release:syft`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_p2_release_contracts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_p2_release_contracts.py)

    Related inspection or validation · [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)


## `lite:dev:storage:release:syft:actual` {#task-lite_c_dev_c_storage_c_release_c_syft_c_actual}

Explicit opt-in small fixture with independently verified Syft 1.50.0.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:release:syft:actual`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Wrapper inputs (names only) · `POCKETLAB_P2_REAL_SYFT`

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_p2_release_contracts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_p2_release_contracts.py)

    Related inspection or validation · [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)


## `lite:dev:storage:release:zip` {#task-lite_c_dev_c_storage_c_release_c_zip}

Bounded synthetic coordinated ZIP corrective regression.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:release:zip`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-policy) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/policy.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_lite_coordinated_release_package.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_coordinated_release_package.py) · [test_p2_release_contracts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_p2_release_contracts.py)

    Related inspection or validation · [lite:dev:storage:p2:regression](baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)


## `lite:dev:storage:terminal:regression` {#task-lite_c_dev_c_storage_c_terminal_c_regression}

Isolated storage presentation, console and machine compatibility tests.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:terminal:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-terminal) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-productivity.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_terminal.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_terminal.py)

    Related inspection or validation · [lite:dev:storage:completion](everyday.md#task-lite_c_dev_c_storage_c_completion)


## `lite:dev:storage:watch:regression` {#task-lite_c_dev_c_storage_c_watch_c_regression}

Isolated Storage Watch contracts, SQLite, terminal and simulated adapter regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:watch:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-watch) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_watch.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_watch.py)

    Related inspection or validation · [lite:dev:storage:alerts](everyday.md#task-lite_c_dev_c_storage_c_alerts)


## `lite:dev:storage:watch:validate` {#task-lite_c_dev_c_storage_c_watch_c_validate}

Verify synthetic Storage Watch schemas and namespace ownership.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:watch:validate`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-watch) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_watch.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_watch.py)

    Related inspection or validation · [lite:dev:storage:alerts](everyday.md#task-lite_c_dev_c_storage_c_alerts)
