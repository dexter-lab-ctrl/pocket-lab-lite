---
title: "Maintenance qualification"
description: "Source-derived reference for the local development checkout."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: f847901c1925150426bb47b46f3a632a7ece7ff8cd6ef472682060ca29f4d14a
validation_status: generated
---

# Maintenance qualification

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Source-derived reference for the local development checkout.

138 storage definitions and 39 adjacent definitions across the reference. [Everyday storage commands](everyday.md) · [Maintenance and producer commands](operations.md) · [Policy, lifecycle and recovery](recovery.md) · [Hygiene and policy qualification](baseline.md) · [Producer assurance](assurance.md) · [Maintenance qualification](qualification.md) · [Protected host and adjacent tasks](adjacent.md)

Run from the Linux checkout with Task and the locked development environment. A Task error may wrap the handler exit. Exit 0 alone never grants permission. Templates marked with angle brackets describe prerequisites, not commands to paste. Read [platforms](../../../development/storage/platforms.md) and [qualification limits](evidence.md) first.

| Task | Boundary |
| --- | --- |
| [lite:dev:storage:p5:accounting](qualification.md#task-lite_c_dev_c_storage_c_p5_c_accounting) | Isolated validation |
| [lite:dev:storage:p5:admission](qualification.md#task-lite_c_dev_c_storage_c_p5_c_admission) | Isolated validation |
| [lite:dev:storage:p5:policy](qualification.md#task-lite_c_dev_c_storage_c_p5_c_policy) | Isolated validation |
| [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority) | Isolated validation |
| [lite:dev:storage:p5:r01:authority-matrix](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority-matrix) | Protected qualification |
| [lite:dev:storage:p5:r01:deterministic](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_deterministic) | Isolated validation |
| [lite:dev:storage:p5:r01:durability](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_durability) | Isolated validation |
| [lite:dev:storage:p5:r01:live:qualify](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_qualify) | Protected qualification |
| [lite:dev:storage:p5:r01:live:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_regression) | Isolated validation |
| [lite:dev:storage:p5:r01:live:resume](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_resume) | Protected qualification |
| [lite:dev:storage:p5:r01:live:run-status](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_run-status) | Protected qualification |
| [lite:dev:storage:p5:r01:live:source-status](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_source-status) | Protected qualification |
| [lite:dev:storage:p5:r01:live:status](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_status) | Protected qualification |
| [lite:dev:storage:p5:r01:native](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_native) | Isolated validation |
| [lite:dev:storage:p5:r01:package-c](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-c) | Isolated validation |
| [lite:dev:storage:p5:r01:package-c:source](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-c_c_source) | Protected qualification |
| [lite:dev:storage:p5:r01:package-d](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-d) | Isolated validation |
| [lite:dev:storage:p5:r01:package-d:source](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-d_c_source) | Protected qualification |
| [lite:dev:storage:p5:r01:package-e](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-e) | Isolated validation |
| [lite:dev:storage:p5:r01:package-e:source](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-e_c_source) | Protected qualification |
| [lite:dev:storage:p5:r01:package-f](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-f) | Isolated validation |
| [lite:dev:storage:p5:r01:package-f:source](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-f_c_source) | Protected qualification |
| [lite:dev:storage:p5:r01:package-q:handover](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-q_c_handover) | Protected qualification |
| [lite:dev:storage:p5:r01:performance](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_performance) | Isolated validation |
| [lite:dev:storage:p5:r01:source-census](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_source-census) | Protected qualification |
| [lite:dev:storage:p5:r01:stress](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_stress) | Isolated validation |
| [lite:dev:storage:p5:r01:validate-result](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_validate-result) | Isolated validation |
| [lite:dev:storage:p5:r02:admission](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_admission) | Isolated validation |
| [lite:dev:storage:p5:r02:measurement](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_measurement) | Isolated validation |
| [lite:dev:storage:p5:r03:abandonment:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_regression) | Isolated validation |
| [lite:dev:storage:p5:r03:phase-b](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_phase-b) | Isolated validation |
| [lite:dev:storage:p5:r03:producer-qualification](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_producer-qualification) | Isolated validation |
| [lite:dev:storage:p5:r03:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_regression) | Isolated validation |
| [lite:dev:storage:p5:r03:residual](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_residual) | Isolated validation |
| [lite:dev:storage:p5:r03:retained-incomplete:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_regression) | Isolated validation |
| [lite:dev:storage:p5:r04:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_regression) | Isolated validation |
| [lite:dev:storage:p5:r05](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r05) | Isolated validation |
| [lite:dev:storage:p5:regression](qualification.md#task-lite_c_dev_c_storage_c_p5_c_regression) | Isolated validation |
| [lite:dev:storage:p5:scheduler](qualification.md#task-lite_c_dev_c_storage_c_p5_c_scheduler) | Isolated validation |
| [lite:dev:storage:p5:validate](qualification.md#task-lite_c_dev_c_storage_c_p5_c_validate) | Isolated validation |


## `lite:dev:storage:p5:accounting` {#task-lite_c_dev_c_storage_c_p5_c_accounting}

Run focused P5 R01 allocation accounting qualification fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:accounting`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_accounting.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_accounting.py) · [test_dev_storage_p5_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_sqlite.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:p5:admission` {#task-lite_c_dev_c_storage_c_p5_c_admission}

Run focused P5 admission qualification fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:admission`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_admission.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:p5:policy` {#task-lite_c_dev_c_storage_c_p5_c_policy}

Run focused P5 policy qualification fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:policy`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_policy.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:p5:r01:authority` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority}

Run isolated real-authority derivative and R01 source boundary fixtures (not production activation).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:authority`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_authority.py) · [test_dev_storage_p4_dependencies.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_dependencies.py) · [test_dev_storage_p4_migration_continuity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_migration_continuity.py) · [test_dev_storage_p5_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_policy.py) · [test_dev_storage_p5_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_sqlite.py) · [test_dev_storage_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_policy.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:deterministic](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_deterministic)


## `lite:dev:storage:p5:r01:authority-matrix` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority-matrix}

Read-only R01-001-B authority interaction matrix consistency (not qualification).

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:authority-matrix`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [r01_authority_matrix.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/r01_authority_matrix.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:deterministic` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_deterministic}

Run focused R01 accounting regression and publication fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:deterministic`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_accounting.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_accounting.py) · [test_dev_storage_p5_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_sqlite.py) · [test_dev_storage_r01_benchmark_contract.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r01_benchmark_contract.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:durability` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_durability}

Run disposable SQLite rollback, quarantine, contention and publication fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:durability`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_orchestration.py) · [test_dev_storage_p5_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_sqlite.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:live:qualify` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_qualify}

Run the unified source-owned QL-I workflow; live qualification remains separately authorized.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:live:qualify`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |
| `--stage` | str | optional | unset | QL-V01, QL-V02, QL-V03, QL-V04, QL-V05, QL-V06 |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-r01-live-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-r01-live-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:storage:p5:r01:live:regression` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_regression}

Deferred QL-I/QTC behavioral regressions (no live effects).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:live:regression`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_authority.py) · [test_dev_storage_qli_c3_transition.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_c3_transition.py) · [test_dev_storage_qli_external.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_external.py) · [test_dev_storage_qli_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_orchestration.py) · [test_dev_storage_qli_p4_receipts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_p4_receipts.py) · [test_dev_storage_qli_producers.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_producers.py) · [test_dev_storage_qli_runtime_readback.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_runtime_readback.py) · [test_dev_storage_qtc_containment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_containment.py) · [test_dev_storage_qtc_os_prerequisites.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_os_prerequisites.py) · [test_dev_storage_qtc_owner_package.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_owner_package.py) · [test_dev_storage_qtc_readiness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_readiness.py) · [test_dev_storage_qtc_source.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_source.py) · [test_dev_storage_r01_live_driver.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r01_live_driver.py) · [test_dev_storage_r01_live_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r01_live_policy.py) · [test_dev_storage_r01_live_source.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r01_live_source.py) · [test_dev_storage_r01_managed_http.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r01_managed_http.py) · [test_r01_machine_controller.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_r01_machine_controller.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:storage:p5:r01:live:resume` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_resume}

Reconcile started stages and continue only safe never-started stages.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:live:resume`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |
| `--stage` | str | optional | unset | QL-V01, QL-V02, QL-V03, QL-V04, QL-V05, QL-V06 |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-r01-live-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-r01-live-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:storage:p5:r01:live:run-status` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_run-status}

Read-only independently pinned live run status; no network or service start.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:live:run-status`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-r01-live-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-r01-live-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:storage:p5:r01:live:source-status` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_source-status}

Read-only historical source-status schema (not live readiness).

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:live:source-status`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_r01_live_status.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_r01_live_status.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:storage:p5:r01:live:status` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_status}

Read-only current QL-I prerequisites, durable observations and historical qualification.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:live:status`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-r01-live-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-r01-live-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:storage:p5:r01:native` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_native}

Run disposable ext4 native continuation and synthetic coordinator convergence fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:native`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_accounting.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_accounting.py) · [test_dev_storage_p5_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_orchestration.py) · [test_dev_storage_p5_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_sqlite.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-c` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-c}

Execute the deferred R01-001-C producer/coordinator regression source.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-c`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:storage:p5:r01:package-c:source](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-c_c_source)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_r01_package_c.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r01_package_c.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-c:source` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-c_c_source}

Inspect the source-bound R01-001-C producer/coordinator manifest (future qualification input).

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-c:source`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [r01_package_c_integration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/r01_package_c_integration.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-d` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-d}

Execute the deferred R01-001-D trust/current-proof and preservation regression source.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-d`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:storage:p5:r01:package-d:source](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-d_c_source)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_r01_package_d.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r01_package_d.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-d:source` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-d_c_source}

Inspect the source-bound R01-001-D trust and preservation manifest (future qualification input).

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-d:source`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [r01_package_d_trust.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/r01_package_d_trust.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-e` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-e}

Execute the deferred R01-001-E native filesystem and convergence regression source.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-e`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:storage:p5:r01:package-e:source](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-e_c_source)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_r01_package_e.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r01_package_e.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-e:source` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-e_c_source}

Inspect the source-bound R01-001-E filesystem/accounting manifest (future qualification input).

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-e:source`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [r01_package_e_filesystem.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/r01_package_e_filesystem.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-f` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-f}

Execute the deferred R01-001-F source traceability regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-f`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:storage:p5:r01:package-f:source](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-f_c_source)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_r01_source_reconciliation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_r01_source_reconciliation.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-f:source` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-f_c_source}

Inspect the source-bound R01-001-F requirement reconciliation (future qualification input).

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-f:source`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [r01_source_reconciliation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/r01_source_reconciliation.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:package-q:handover` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-q_c_handover}

Display the prepared Package Q qualification handover without executing qualification.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:package-q:handover`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:performance` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_performance}

Measure synthetic R01 coordinator at the small scale; output JSON to stdout.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:performance`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_r01_benchmark.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/dev_storage_r01_benchmark.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:source-census` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_source-census}

Read-only tracked source census consistency and closure gate (not runtime qualification).

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:source-census`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [r01_source_census.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/r01_source_census.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:stress` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_stress}

Measure synthetic R01 coordinator at the record ceiling; output JSON to stdout.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:stress`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_r01_benchmark.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/dev_storage_r01_benchmark.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r01:validate-result` {#task-lite_c_dev_c_storage_c_p5_c_r01_c_validate-result}

Validate a previously captured synthetic benchmark JSON result (pass path after --).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r01:validate-result -- <BENCHMARK_JSON>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Pass one saved benchmark JSON path after --. Validation only.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-allocation) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_r01_benchmark.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/dev_storage_r01_benchmark.py)

    Related inspection or validation · [lite:dev:storage:p5:r01:authority](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)


## `lite:dev:storage:p5:r02:admission` {#task-lite_c_dev_c_storage_c_p5_c_r02_c_admission}

Run P5 R02 stage-aware admission and compatibility fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r02:admission`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-peaks) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r02-measurement.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_admission.py) · [test_dev_storage_p5_r02.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r02.py)

    Related inspection or validation · [lite:dev:storage:p5:r02:measurement](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_measurement)


## `lite:dev:storage:p5:r02:measurement` {#task-lite_c_dev_c_storage_c_p5_c_r02_c_measurement}

Run bounded P5 R02 sampled-measurement fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r02:measurement`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-peaks) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r02-measurement.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_r02.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r02.py)

    Related inspection or validation · [lite:dev:storage:p5:r02:admission](qualification.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_admission)


## `lite:dev:storage:p5:r03:abandonment:regression` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_regression}

Isolated R03 abandoned-reservation disposition regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r03:abandonment:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_r03_abandonment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r03_abandonment.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:phase-b` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_phase-b}

Deferred fixture-only Phase B producer owner regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r03:phase-b`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_r03.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r03.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:producer-qualification` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_producer-qualification}

Deferred isolated R03 producer publication and positive replay fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r03:producer-qualification`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_r03.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r03.py) · [test_dev_storage_r03_producers.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_r03_producers.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:regression` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_regression}

Deferred R03 shared recovery and admission regressions (disposable fixtures).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r03:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_browser.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_browser.py) · [test_dev_storage_p5_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_admission.py) · [test_dev_storage_p5_r03.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r03.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:residual` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_residual}

Deferred R03 residual source fixtures (no native producer launch).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r03:residual`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_r03.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r03.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r03:retained-incomplete:regression` {#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_regression}

Run isolated retained-incomplete accounting and admission regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r03:retained-incomplete:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-recovery) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-recovery-status.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_admission.py) · [test_dev_storage_p5_r03_retained_incomplete.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r03_retained_incomplete.py)

    Related inspection or validation · [lite:dev:storage:p5:r03:abandonment:proposal](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)


## `lite:dev:storage:p5:r04:regression` {#task-lite_c_dev_c_storage_c_p5_c_r04_c_regression}

Run bounded R04 enrollment, contention, crash-boundary and R03-link fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r04:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-coordination) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r04-coordination.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_r04.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r04.py)

    Related inspection or validation · [lite:dev:storage:p5:r04:status](recovery.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_status)


## `lite:dev:storage:p5:r05` {#task-lite_c_dev_c_storage_c_p5_c_r05}

Run bounded R05 integrated maintenance, accounting and R04 seam fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:r05`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_r05.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r05.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:p5:regression` {#task-lite_c_dev_c_storage_c_p5_c_regression}

Run focused P5 regression qualification fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_accounting.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_accounting.py) · [test_dev_storage_p5_admission.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_admission.py) · [test_dev_storage_p5_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_orchestration.py) · [test_dev_storage_p5_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_policy.py) · [test_dev_storage_p5_r02.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r02.py) · [test_dev_storage_p5_r03.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r03.py) · [test_dev_storage_p5_r04.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r04.py) · [test_dev_storage_p5_r05.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r05.py) · [test_dev_storage_p5_scheduler.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_scheduler.py) · [test_dev_storage_p5_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_sqlite.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:p5:scheduler` {#task-lite_c_dev_c_storage_c_p5_c_scheduler}

Run focused P5 scheduler qualification fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:scheduler`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_scheduler.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_scheduler.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)


## `lite:dev:storage:p5:validate` {#task-lite_c_dev_c_storage_c_p5_c_validate}

Run focused P5 validate qualification fixtures.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p5:validate`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-maintenance) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-maintenance-result.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p5_policy.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_policy.py)

    Related inspection or validation · [lite:dev:storage:maintenance:preview](operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)
