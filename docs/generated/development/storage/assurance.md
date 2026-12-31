---
title: "Producer assurance"
description: "Source-derived reference for the local development checkout."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: 559c185e554b5b4fcbc93efbb194ea2ede587bfd568d46da897f5331396691b0
validation_status: generated
---

# Producer assurance

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Source-derived reference for the local development checkout.

138 storage definitions and 39 adjacent definitions across the reference. [Everyday storage commands](everyday.md) · [Maintenance and producer commands](operations.md) · [Policy, lifecycle and recovery](recovery.md) · [Hygiene and policy qualification](baseline.md) · [Producer assurance](assurance.md) · [Maintenance qualification](qualification.md) · [Protected host and adjacent tasks](adjacent.md)

Run from the Linux checkout with Task and the locked development environment. A Task error may wrap the handler exit. Exit 0 alone never grants permission. Templates marked with angle brackets describe prerequisites, not commands to paste. Read [platforms](../../../development/storage/platforms.md) and [qualification limits](evidence.md) first.

| Task | Boundary |
| --- | --- |
| [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression) | Isolated validation |
| [lite:dev:storage:p4:c2:authority:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_authority_c_regression) | Isolated validation |
| [lite:dev:storage:p4:c2:c3:handoff](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_c3_c_handoff) | Protected qualification |
| [lite:dev:storage:p4:c2:enforcement:discover](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_enforcement_c_discover) | Protected qualification |
| [lite:dev:storage:p4:c2:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_regression) | Isolated validation |
| [lite:dev:storage:p4:c2:source](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_source) | Isolated validation |
| [lite:dev:storage:p4:c2:standard](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_standard) | Isolated validation |
| [lite:dev:storage:p4:c3:authority](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_authority) | Protected qualification |
| [lite:dev:storage:p4:c3:current-source](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_current-source) | Protected qualification |
| [lite:dev:storage:p4:c3:custodian](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_custodian) | Isolated validation |
| [lite:dev:storage:p4:c3:historical](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_historical) | Isolated validation |
| [lite:dev:storage:p4:c3:qualify](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_qualify) | Protected qualification |
| [lite:dev:storage:p4:c3:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_regression) | Isolated validation |
| [lite:dev:storage:p4:c3:reviewer](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_reviewer) | Protected qualification |
| [lite:dev:storage:p4:c4-c6:qualify](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_qualify) | Protected qualification |
| [lite:dev:storage:p4:c4-c6:standard:qualify](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_standard_c_qualify) | Protected qualification |
| [lite:dev:storage:p4:c4-c6:standard:replay](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_standard_c_replay) | Protected qualification |
| [lite:dev:storage:p4:c4:qualify](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4_c_qualify) | Protected qualification |
| [lite:dev:storage:p4:c4:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4_c_regression) | Isolated validation |
| [lite:dev:storage:p4:c5:qualify](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c5_c_qualify) | Protected qualification |
| [lite:dev:storage:p4:c5:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c5_c_regression) | Isolated validation |
| [lite:dev:storage:p4:c6:qualify](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c6_c_qualify) | Protected qualification |
| [lite:dev:storage:p4:c6:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c6_c_regression) | Isolated validation |
| [lite:dev:storage:p4:q8-003:standard:qualify](assurance.md#task-lite_c_dev_c_storage_c_p4_c_q8-003_c_standard_c_qualify) | Protected qualification |
| [lite:dev:storage:p4:q8-003:standard:replay](assurance.md#task-lite_c_dev_c_storage_c_p4_c_q8-003_c_standard_c_replay) | Protected qualification |
| [lite:dev:storage:p4:qualification:assemble](assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_assemble) | Protected qualification |
| [lite:dev:storage:p4:qualification:case](assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_case) | Protected qualification |
| [lite:dev:storage:p4:qualification:preflight](assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_preflight) | Protected qualification |
| [lite:dev:storage:p4:qualification:real-case](assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_real-case) | Protected qualification |
| [lite:dev:storage:p4:qualification:sign-case](assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_sign-case) | Protected qualification |
| [lite:dev:storage:p4:qualification:static](assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_static) | Isolated validation |
| [lite:dev:storage:p4:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_regression) | Isolated validation |
| [lite:dev:storage:p4:standard:preflight](assurance.md#task-lite_c_dev_c_storage_c_p4_c_standard_c_preflight) | Protected qualification |


## `lite:dev:storage:p4:c1:regression` {#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression}

Cooperative reference and lease regression source (isolated fixtures only).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c1:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_authority.py) · [test_dev_storage_p4_c1b.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c1b.py) · [test_dev_storage_p4_cache_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_cache_coordination.py) · [test_dev_storage_p4_dependencies.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_dependencies.py) · [test_dev_storage_p4_protected.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_protected.py)

    Related inspection or validation · [lite:dev:storage:p4:c2:authority:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_authority_c_regression)


## `lite:dev:storage:p4:c2:authority:regression` {#task-lite_c_dev_c_storage_c_p4_c_c2_c_authority_c_regression}

Dedicated C2 accounting, transport, journal, enforcement and trust regression (disposable fixtures only).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c2:authority:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_c2_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_authority.py) · [test_dev_storage_p4_c2_enforcement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_enforcement.py) · [test_dev_storage_p4_c2_transport.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_transport.py) · [test_dev_storage_p4_c2_trust.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_trust.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c2:c3:handoff` {#task-lite_c_dev_c_storage_c_p4_c_c2_c_c3_c_handoff}

Verify and package a new current-source 22-case Standard C2 handoff.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c2:c3:handoff`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_C2_C3_EVIDENCE_ROOT`, `POCKETLAB_P4_C2_C3_HANDOFF_ROOT`, `POCKETLAB_P4_C2_C3_INDEX`, `POCKETLAB_P4_C2_C3_JOURNAL_SNAPSHOT`, `POCKETLAB_P4_C2_C3_QUIESCENCE_RECORD`, `POCKETLAB_P4_C2_C3_REVIEW_ROOT`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_c2_c3_handoff.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c2_c3_handoff.py) · [test_dev_storage_p4_c2_c3_handoff.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_c3_handoff.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c2:enforcement:discover` {#task-lite_c_dev_c_storage_c_p4_c_c2_c_enforcement_c_discover}

Read-only Dev-PC enforcement capability discovery for an explicitly private workspace.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c2:enforcement:discover`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_ENFORCEMENT_WORKSPACE`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_accounting_enforcement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_enforcement.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c2:regression` {#task-lite_c_dev_c_storage_c_p4_c_c2_c_regression}

Independent C2 lifecycle, resource and accounting regression source (isolated fixtures only).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c2:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_allocation_fs.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_allocation_fs.py) · [test_dev_storage_p4_c2a.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2a.py) · [test_dev_storage_p4_c2b.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2b.py) · [test_dev_storage_p4_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_case_runner.py) · [test_dev_storage_p4_lifecycle_effects.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_lifecycle_effects.py) · [test_dev_storage_p4_qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_qualification.py) · [test_dev_storage_p4_real_case.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_real_case.py) · [test_dev_storage_p4_synthetic_case.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_synthetic_case.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c2:source` {#task-lite_c_dev_c_storage_c_p4_c_c2_c_source}

Bounded C2 source compile and accounting/lifecycle regression suite.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c2:source`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_accounting_client.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_client.py) · [dev_storage_accounting_enforcement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_enforcement.py) · [dev_storage_accounting_journal.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_journal.py) · [dev_storage_accounting_protocol.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_protocol.py) · [dev_storage_accounting_service.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_service.py) · [dev_storage_accounting_transport.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_transport.py) · [dev_storage_accounting_trust.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_trust.py) · [dev_storage_activation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_activation.py) · [dev_storage_case_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_evidence.py) · [dev_storage_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_runner.py) · [dev_storage_lifecycle_effects.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_lifecycle_effects.py) · [dev_storage_real_lifecycle_case.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_real_lifecycle_case.py) · [test_dev_storage_p4_c2_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_authority.py) · [test_dev_storage_p4_c2_enforcement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_enforcement.py) · [test_dev_storage_p4_c2_transport.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_transport.py) · [test_dev_storage_p4_c2_trust.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_trust.py) · [test_dev_storage_p4_c2a.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2a.py) · [test_dev_storage_p4_c2b.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2b.py) · [test_dev_storage_p4_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_case_runner.py) · [test_dev_storage_p4_lifecycle_effects.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_lifecycle_effects.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c2:standard` {#task-lite_c_dev_c_storage_c_p4_c_c2_c_standard}

Focused Standard WSL2 admission, reservation, supervision and profile regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c2:standard`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_accounting_enforcement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_enforcement.py) · [dev_storage_accounting_journal.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_journal.py) · [dev_storage_activation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_activation.py) · [dev_storage_actual_accounting.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_actual_accounting.py) · [dev_storage_assurance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_assurance.py) · [dev_storage_case_evidence.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_evidence.py) · [dev_storage_case_resources.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_resources.py) · [dev_storage_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_runner.py) · [test_dev_storage_p4_c2_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_authority.py) · [test_dev_storage_p4_c2_enforcement.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_enforcement.py) · [test_dev_storage_p4_c2_standard.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_standard.py) · [test_dev_storage_p4_c2_transport.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_transport.py) · [test_dev_storage_p4_c2_trust.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2_trust.py) · [test_dev_storage_p4_c2a.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2a.py) · [test_dev_storage_p4_c2b.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2b.py) · [test_dev_storage_p4_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_case_runner.py) · [test_dev_storage_p4_lifecycle_effects.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_lifecycle_effects.py) · [test_dev_storage_p4_qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_qualification.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c3:authority` {#task-lite_c_dev_c_storage_c_p4_c_c3_c_authority}

Single read-only C3 authority over current-source handoff and fresh external evidence.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c3:authority`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_C3_ADMINISTRATOR_PUBLIC_KEY`, `POCKETLAB_P4_C3_AUTHORITY_REPORT`, `POCKETLAB_P4_C3_CURRENT_HANDOFF_ARCHIVE`, `POCKETLAB_P4_C3_CURRENT_HANDOFF_ARCHIVE_SHA256`, `POCKETLAB_P4_C3_CURRENT_HANDOFF_ROOT`, `POCKETLAB_P4_C3_EVIDENCE_ROOT`, `POCKETLAB_P4_C3_EXECUTABLE_SOURCE_HEAD`, `POCKETLAB_P4_C3_EXECUTABLE_SOURCE_TREE`, `POCKETLAB_P4_C3_EXECUTION_RUN_ID`, `POCKETLAB_P4_C3_EXECUTION_WORKSPACE_IDENTITY`, `POCKETLAB_P4_C3_EXECUTOR_ID`, `POCKETLAB_P4_C3_HANDOFF_EXECUTOR_ID`, `POCKETLAB_P4_C3_HANDOFF_QUALIFICATION_RUN_ID`, `POCKETLAB_P4_C3_HANDOFF_SOURCE_HEAD`, `POCKETLAB_P4_C3_HANDOFF_SOURCE_TREE`, `POCKETLAB_P4_C3_HANDOFF_WORKSPACE_IDENTITY`, `POCKETLAB_P4_C3_MANIFEST_DIGEST`, `POCKETLAB_P4_C3_MANIFEST_FILE_SHA256`, `POCKETLAB_P4_C3_REVIEWER_PUBLIC_KEY`, `POCKETLAB_P4_C3_SERVICE_PUBLIC_KEY`

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_c2_c3_handoff.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c2_c3_handoff.py) · [dev_storage_c3_admin.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_admin.py) · [dev_storage_c3_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_authority.py) · [dev_storage_c3_reviewer.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_reviewer.py) · [test_dev_storage_p4_c3_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c3_authority.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c3:current-source` {#task-lite_c_dev_c_storage_c_p4_c_c3_c_current-source}

Admit the owner-approved current-source C2 handoff into the C3 entry path.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c3:current-source`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_C3_CURRENT_HANDOFF_ARCHIVE`, `POCKETLAB_P4_C3_CURRENT_HANDOFF_ARCHIVE_SHA256`, `POCKETLAB_P4_C3_CURRENT_HANDOFF_ROOT`, `POCKETLAB_P4_C3_EXECUTOR_ID`, `POCKETLAB_P4_C3_MANIFEST_DIGEST`, `POCKETLAB_P4_C3_MANIFEST_FILE_SHA256`, `POCKETLAB_P4_C3_QUALIFICATION_RUN_ID`, `POCKETLAB_P4_C3_SOURCE_HEAD`, `POCKETLAB_P4_C3_SOURCE_TREE`, `POCKETLAB_P4_C3_WORKSPACE_IDENTITY`

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_c2_c3_handoff.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c2_c3_handoff.py) · [test_dev_storage_p4_c3_current_source.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c3_current_source.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c3:custodian` {#task-lite_c_dev_c_storage_c_p4_c_c3_c_custodian}

Bounded external custody intake and quiesced-journal regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c3:custodian`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_c3_custodian.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_custodian.py) · [test_dev_storage_p4_c3_custodian.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c3_custodian.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c3:historical` {#task-lite_c_dev_c_storage_c_p4_c_c3_c_historical}

Genuine historical Git objects and bounded evidence path checks (requires full reviewed Git history).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c3:historical`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_c3_historical.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c3_historical.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c3:qualify` {#task-lite_c_dev_c_storage_c_p4_c_c3_c_qualify}

Unattended bounded C3 Standard development qualification on native WSL2.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c3:qualify`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_c3_admin.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_admin.py) · [dev_storage_c3_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_authority.py) · [dev_storage_c3_qualify.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_qualify.py) · [dev_storage_c3_reviewer.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_reviewer.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c3:regression` {#task-lite_c_dev_c_storage_c_p4_c_c3_c_regression}

C3 migration, external trust transition and current-source admission regressions (isolated fixtures only).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c3:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_authority.py) · [test_dev_storage_p4_c3_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c3_authority.py) · [test_dev_storage_p4_c3_current_source.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c3_current_source.py) · [test_dev_storage_p4_c3_qualify.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c3_qualify.py) · [test_dev_storage_p4_migration_continuity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_migration_continuity.py) · [test_dev_storage_p4_trust_anchor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_trust_anchor.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c3:reviewer` {#task-lite_c_dev_c_storage_c_p4_c_c3_c_reviewer}

Separately administered programmable C3 reviewer; signs only the exact pre-review reconciliation.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c3:reviewer`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_C3_ADMINISTRATOR_PUBLIC_KEY`, `POCKETLAB_P4_C3_AUTHORITY_UID`, `POCKETLAB_P4_C3_CURRENT_HANDOFF_ARCHIVE`, `POCKETLAB_P4_C3_CURRENT_HANDOFF_ARCHIVE_SHA256`, `POCKETLAB_P4_C3_CURRENT_HANDOFF_ROOT`, `POCKETLAB_P4_C3_EVIDENCE_ROOT`, `POCKETLAB_P4_C3_EXECUTABLE_SOURCE_HEAD`, `POCKETLAB_P4_C3_EXECUTABLE_SOURCE_TREE`, `POCKETLAB_P4_C3_EXECUTION_RUN_ID`, `POCKETLAB_P4_C3_EXECUTION_WORKSPACE_IDENTITY`, `POCKETLAB_P4_C3_EXECUTOR_ID`, `POCKETLAB_P4_C3_HANDOFF_EXECUTOR_ID`, `POCKETLAB_P4_C3_HANDOFF_QUALIFICATION_RUN_ID`, `POCKETLAB_P4_C3_HANDOFF_SOURCE_HEAD`, `POCKETLAB_P4_C3_HANDOFF_SOURCE_TREE`, `POCKETLAB_P4_C3_HANDOFF_WORKSPACE_IDENTITY`, `POCKETLAB_P4_C3_MANIFEST_DIGEST`, `POCKETLAB_P4_C3_MANIFEST_FILE_SHA256`, `POCKETLAB_P4_C3_REVIEWER_KEY_FILE`, `POCKETLAB_P4_C3_REVIEWER_UID`, `POCKETLAB_P4_C3_SERVICE_PUBLIC_KEY`

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_c2_c3_handoff.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c2_c3_handoff.py) · [dev_storage_c3_reviewer.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_c3_reviewer.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c4-c6:qualify` {#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_qualify}

Prepare the complete applicable C4-C6 Standard case selection; no formal aggregate is executed.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c4-c6:qualify`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_qualification.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c4-c6:standard:qualify` {#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_standard_c_qualify}

Execute the exact current-source 39-case P4 Standard aggregate; Enhanced cases are excluded.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c4-c6:standard:qualify`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_STAGE2C_EVIDENCE_ROOT`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_standard_qualify.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_standard_qualify.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c4-c6:standard:replay` {#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_standard_c_replay}

Read-only replay of a completed current-source P4 Standard aggregate.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c4-c6:standard:replay`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_STAGE2C_EVIDENCE_ROOT`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_standard_qualify.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_standard_qualify.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c4:qualify` {#task-lite_c_dev_c_storage_c_p4_c_c4_c_qualify}

Prepare the exact C4 Standard-compatible Stage 2C selection; Enhanced cases remain excluded.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c4:qualify`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_qualification.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c4:regression` {#task-lite_c_dev_c_storage_c_p4_c_c4_c_regression}

P4 C4 component provenance regressions (not actual qualification).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c4:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_components.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_components.py) · [test_dev_storage_p4_protected.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_protected.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c5:qualify` {#task-lite_c_dev_c_storage_c_p4_c_c5_c_qualify}

Prepare the exact C5 Standard Stage 2C selection; no formal qualification is executed.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c5:qualify`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_qualification.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c5:regression` {#task-lite_c_dev_c_storage_c_p4_c_c5_c_regression}

P4 C5 managed derivative regressions (not actual qualification).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c5:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_browser.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_browser.py) · [test_dev_storage_p4_retained_reports.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_retained_reports.py) · [test_docs_scratch_lifecycle.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_docs_scratch_lifecycle.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c6:qualify` {#task-lite_c_dev_c_storage_c_p4_c_c6_c_qualify}

Prepare the exact C6A Standard Stage 2C selection; C6B Enhanced cases remain excluded.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c6:qualify`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_qualification.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:c6:regression` {#task-lite_c_dev_c_storage_c_p4_c_c6_c_regression}

P4 C6 package/cache producer regressions (not actual qualification).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:c6:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_cache_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_cache_coordination.py) · [test_dev_storage_p4_package_integrity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_package_integrity.py) · [test_dev_storage_p4_pypi_generation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_pypi_generation.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:q8-003:standard:qualify` {#task-lite_c_dev_c_storage_c_p4_c_q8-003_c_standard_c_qualify}

Execute one fresh canonical Q8-003 Standard allocation case.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:q8-003:standard:qualify`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_Q8_003_EVIDENCE_ROOT`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_standard_qualify.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_standard_qualify.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:q8-003:standard:replay` {#task-lite_c_dev_c_storage_c_p4_c_q8-003_c_standard_c_replay}

Read-only replay of a completed standalone Q8-003 Standard case.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:q8-003:standard:replay`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_Q8_003_EVIDENCE_ROOT`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_standard_qualify.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_standard_qualify.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:qualification:assemble` {#task-lite_c_dev_c_storage_c_p4_c_qualification_c_assemble}

Explicit independent signed case bundle assembly; never activates a capability.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:qualification:assemble`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_CASE_INTENT`, `POCKETLAB_P4_CASE_OUTPUT`, `POCKETLAB_P4_INDEPENDENT_KEY`, `POCKETLAB_P4_REVIEW`, `POCKETLAB_P4_SIGNED_DIR`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_runner.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:qualification:case` {#task-lite_c_dev_c_storage_c_p4_c_qualification_c_case}

Explicit isolated Dev-PC source-owned case collection (unsigned receipt draft only).

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:qualification:case`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_CASE_ID`, `POCKETLAB_P4_CASE_INTENT`, `POCKETLAB_P4_CASE_OUTPUT`, `POCKETLAB_P4_PREVIOUS_RECEIPT`, `POCKETLAB_P4_REVIEW`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_runner.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:qualification:preflight` {#task-lite_c_dev_c_storage_c_p4_c_qualification_c_preflight}

Read-only P4 independently reviewed HEAD, tree, branch, workspace and contract fingerprint preflight.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:qualification:preflight`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_EXPECTED_BRANCH`, `POCKETLAB_P4_EXPECTED_CONTRACTS`, `POCKETLAB_P4_EXPECTED_HEAD`, `POCKETLAB_P4_EXPECTED_TREE`, `POCKETLAB_P4_EXPECTED_WORKSPACE`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_qualification_preflight.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_qualification_preflight.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:qualification:real-case` {#task-lite_c_dev_c_storage_c_p4_c_qualification_c_real-case}

Independently reviewed isolated actual producer observation; no operation or activation.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:qualification:real-case`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_CASE_ID`, `POCKETLAB_P4_CASE_INTENT`, `POCKETLAB_P4_CASE_OUTPUT`, `POCKETLAB_P4_PREVIOUS_RECEIPT`, `POCKETLAB_P4_REVIEW`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_runner.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:qualification:sign-case` {#task-lite_c_dev_c_storage_c_p4_c_qualification_c_sign-case}

Explicit independent case signing; never activates a capability.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:qualification:sign-case`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

Wrapper inputs (names only) · `POCKETLAB_P4_CASE_DRAFT`, `POCKETLAB_P4_CASE_INTENT`, `POCKETLAB_P4_CASE_OUTPUT`, `POCKETLAB_P4_INDEPENDENT_KEY`, `POCKETLAB_P4_REVIEW`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_case_runner.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:qualification:static` {#task-lite_c_dev_c_storage_c_p4_c_qualification_c_static}

Independent P4 static and schema-definition qualification; no real producer operations.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:qualification:static`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

Producer · [pocketlab-lite.docs-playwright](producers.md#producer-pocketlab-lite.docs-playwright)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [documentation_security_tools.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/documentation_security_tools.py) · [qualification_controller.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_controller.py) · [run-coordinated-runtime-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-coordinated-runtime-qualification.py) · [run-docs-tests.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-docs-tests.py) · [test_dev_storage_p4_qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_qualification.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:regression` {#task-lite_c_dev_c_storage_c_p4_c_regression}

Bounded P4 producer, signed authority, protection and profile regressions (isolated fixtures only).

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:regression`

Fixed wrapper. No forwarded options. Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_p4_allocation_fs.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_allocation_fs.py) · [test_dev_storage_p4_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_authority.py) · [test_dev_storage_p4_browser.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_browser.py) · [test_dev_storage_p4_c2a.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2a.py) · [test_dev_storage_p4_c2b.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_c2b.py) · [test_dev_storage_p4_cache_coordination.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_cache_coordination.py) · [test_dev_storage_p4_case_runner.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_case_runner.py) · [test_dev_storage_p4_components.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_components.py) · [test_dev_storage_p4_dependencies.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_dependencies.py) · [test_dev_storage_p4_lifecycle_effects.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_lifecycle_effects.py) · [test_dev_storage_p4_migration_continuity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_migration_continuity.py) · [test_dev_storage_p4_package_integrity.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_package_integrity.py) · [test_dev_storage_p4_producers.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_producers.py) · [test_dev_storage_p4_profiles.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_profiles.py) · [test_dev_storage_p4_protected.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_protected.py) · [test_dev_storage_p4_pypi_generation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_pypi_generation.py) · [test_dev_storage_p4_qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_qualification.py) · [test_dev_storage_p4_real_case.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_real_case.py) · [test_dev_storage_p4_retained_reports.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_retained_reports.py) · [test_dev_storage_p4_synthetic_case.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_synthetic_case.py) · [test_dev_storage_p4_trust_anchor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p4_trust_anchor.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:dev:storage:p4:standard:preflight` {#task-lite_c_dev_c_storage_c_p4_c_standard_c_preflight}

Read-only all-case Standard readiness and Q8-003 infrastructure preflight.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:storage:p4:standard:preflight`

Fixed wrapper. No forwarded options. Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev_storage_p4_standard_qualify.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_p4_standard_qualify.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)
