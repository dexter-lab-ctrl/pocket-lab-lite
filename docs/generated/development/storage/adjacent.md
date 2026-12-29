---
title: "Protected host and adjacent tasks"
description: "Source-derived reference for the local development checkout."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: 4b39679aaf0f6d88f9cff6e89283764703bb37aec05bb148a1785045395455bf
validation_status: generated
---

# Protected host and adjacent tasks

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

Source-derived reference for the local development checkout.

138 storage definitions and 39 adjacent definitions across the reference. [Everyday storage commands](everyday.md) · [Maintenance and producer commands](operations.md) · [Policy, lifecycle and recovery](recovery.md) · [Hygiene and policy qualification](baseline.md) · [Producer assurance](assurance.md) · [Maintenance qualification](qualification.md) · [Protected host and adjacent tasks](adjacent.md)

Run from the Linux checkout with Task and the locked development environment. A Task error may wrap the handler exit. Exit 0 alone never grants permission. Templates marked with angle brackets describe prerequisites, not commands to paste. Read [platforms](../../../development/storage/platforms.md) and [qualification limits](evidence.md) first.

| Task | Boundary |
| --- | --- |
| [lite:dev:qualification:credentials:revoke](adjacent.md#task-lite_c_dev_c_qualification_c_credentials_c_revoke) | Privileged setup or custody |
| [lite:dev:qualification:credentials:rotate](adjacent.md#task-lite_c_dev_c_qualification_c_credentials_c_rotate) | Privileged setup or custody |
| [lite:dev:qualification:fresh-bootstrap](adjacent.md#task-lite_c_dev_c_qualification_c_fresh-bootstrap) | Privileged setup or custody |
| [lite:dev:qualification:fresh-establish](adjacent.md#task-lite_c_dev_c_qualification_c_fresh-establish) | Privileged setup or custody |
| [lite:dev:qualification:fresh-qualify](adjacent.md#task-lite_c_dev_c_qualification_c_fresh-qualify) | Protected qualification |
| [lite:dev:qualification:p5:authorize](adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_authorize) | Privileged setup or custody |
| [lite:dev:qualification:p5:fresh-prepare](adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_fresh-prepare) | Protected qualification |
| [lite:dev:qualification:p5:prepare](adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_prepare) | Protected qualification |
| [lite:dev:qualification:p5:qualify](adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_qualify) | Protected qualification |
| [lite:dev:qualification:p5:resume](adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_resume) | Protected qualification |
| [lite:dev:qualification:p5:status](adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_status) | Protected qualification |
| [lite:dev:qualification:qtc:admin-request](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_admin-request) | Privileged setup or custody |
| [lite:dev:qualification:qtc:enrollment:prepare](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_prepare) | Protected qualification |
| [lite:dev:qualification:qtc:enrollment:review-package](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_review-package) | Protected qualification |
| [lite:dev:qualification:qtc:enrollment:status](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_status) | Protected qualification |
| [lite:dev:qualification:qtc:enrollment:upgrade-review-package](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_upgrade-review-package) | Privileged setup or custody |
| [lite:dev:qualification:qtc:history:archive](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_history_c_archive) | Privileged setup or custody |
| [lite:dev:qualification:qtc:history:mount-check](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_history_c_mount-check) | Protected qualification |
| [lite:dev:qualification:qtc:history:preflight](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_history_c_preflight) | Privileged setup or custody |
| [lite:dev:qualification:qtc:status](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_status) | Protected qualification |
| [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority) | Isolated validation |
| [lite:dev:qualification:regression:c3](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_c3) | Isolated validation |
| [lite:dev:qualification:regression:cli](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_cli) | Isolated validation |
| [lite:dev:qualification:regression:orchestration](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_orchestration) | Isolated validation |
| [lite:dev:qualification:regression:producers](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_producers) | Isolated validation |
| [lite:dev:qualification:regression:qtc](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_qtc) | Isolated validation |
| [lite:dev:qualification:regression:recovery](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_recovery) | Isolated validation |
| [lite:dev:qualification:regression:runtime](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_runtime) | Isolated validation |
| [lite:dev:qualification:regression:signer](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_signer) | Isolated validation |
| [lite:dev:qualification:regression:storage](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_storage) | Isolated validation |
| [lite:dev:qualification:runtime:machine-activate](adjacent.md#task-lite_c_dev_c_qualification_c_runtime_c_machine-activate) | Protected qualification |
| [lite:dev:qualification:runtime:machine-prepare](adjacent.md#task-lite_c_dev_c_qualification_c_runtime_c_machine-prepare) | Protected qualification |
| [lite:dev:qualification:runtime:machine-revoke](adjacent.md#task-lite_c_dev_c_qualification_c_runtime_c_machine-revoke) | Protected qualification |
| [lite:dev:qualification:setup](adjacent.md#task-lite_c_dev_c_qualification_c_setup) | Privileged setup or custody |
| [lite:dev:qualification:setup:os](adjacent.md#task-lite_c_dev_c_qualification_c_setup_c_os) | Privileged setup or custody |
| [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare) | Local configuration |
| [lite:playwright:preflight](adjacent.md#task-lite_c_playwright_c_preflight) | Evidence refresh |
| [lite:release:dry-run](adjacent.md#task-lite_c_release_c_dry-run) | Producer work |
| [lite:test:docs](adjacent.md#task-lite_c_test_c_docs) | Producer work |


## `lite:dev:qualification:credentials:revoke` {#task-lite_c_dev_c_qualification_c_credentials_c_revoke}

Revoke one approved role-specific independent credential through the custodian.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:credentials:revoke -- --role <ROLE> --current-public-key <CURRENT-PUBLIC-KEY> --review-digest <REVIEW-DIGEST> --review-attestation <REVIEW-ATTESTATION>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Credential change requires independent review. Expiry applies to renew only. Preserve trust history.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--role` | str | required | unset | anchor, promotion, publisher, recovery, reviewer, trusted-time |
| `--current-public-key` | str | required | unset | — |
| `--review-digest` | str | required | unset | — |
| `--review-attestation` | Path | required | unset | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_credentials.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_credentials.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:credentials:rotate` {#task-lite_c_dev_c_qualification_c_credentials_c_rotate}

Rotate one approved role-specific independent credential through the custodian.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:credentials:rotate -- --role <ROLE> --current-public-key <CURRENT-PUBLIC-KEY> --review-digest <REVIEW-DIGEST> --review-attestation <REVIEW-ATTESTATION> --replacement-public-key <REPLACEMENT-PUBLIC-KEY>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Credential change requires independent review. Expiry applies to renew only. Preserve trust history.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--role` | str | required | unset | anchor, promotion, publisher, recovery, reviewer, trusted-time |
| `--current-public-key` | str | required | unset | — |
| `--review-digest` | str | required | unset | — |
| `--review-attestation` | Path | required | unset | — |
| `--replacement-public-key` | str | required | unset | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_credentials.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_credentials.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:fresh-bootstrap` {#task-lite_c_dev_c_qualification_c_fresh-bootstrap}

Initialize supported P3 evidence and bootstrap the fresh P4 trust anchor.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:fresh-bootstrap`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-r01-live-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-r01-live-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:fresh-establish` {#task-lite_c_dev_c_qualification_c_fresh-establish}

Complete the supported fresh QTC/QL-I establishment sequence after Owner staging.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:fresh-establish`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-r01-live-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-r01-live-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:fresh-qualify` {#task-lite_c_dev_c_qualification_c_fresh-qualify}

Legacy QL-I infrastructure-only bridge; use the fixed P5 preparation and qualification tasks for execution.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:fresh-qualify`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-r01-live-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-r01-live-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:p5:authorize` {#task-lite_c_dev_c_qualification_c_p5_c_authorize}

Sign the fixed pending P5 run with the existing Owner key through protected source custody.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:p5:authorize`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

Wrapper inputs (names only) · `OWNER_PRIVATE_KEY`, `OWNER_PUBLIC_KEY`

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_p5_authorization.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_p5_authorization.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:p5:fresh-prepare` {#task-lite_c_dev_c_qualification_c_p5_c_fresh-prepare}

Establish fresh P3/P4/QL-I state, then prepare one bounded P5 approval.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:p5:fresh-prepare`

Fixed wrapper. No forwarded options. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-p5-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-p5-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:p5:prepare` {#task-lite_c_dev_c_qualification_c_p5_c_prepare}

Establish delegated candidate eligibility and run-bound containment for one P5 approval.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:p5:prepare`

Fixed wrapper. No forwarded options. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-p5-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-p5-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:p5:qualify` {#task-lite_c_dev_c_qualification_c_p5_c_qualify}

Execute the exact Owner-authorized P5 lanes through the pinned containment launcher.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:p5:qualify`

Fixed wrapper. No forwarded options. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-p5-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-p5-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:p5:resume` {#task-lite_c_dev_c_qualification_c_p5_c_resume}

Resume only the exact authorized P5 run and preserve completed lane receipts.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:p5:resume`

Fixed wrapper. No forwarded options. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-p5-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-p5-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:p5:status` {#task-lite_c_dev_c_qualification_c_p5_c_status}

Read-only exact P5 authorization, lane and qualification status.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:p5:status`

Fixed wrapper. No forwarded options. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-p5-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-p5-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:admin-request` {#task-lite_c_dev_c_qualification_c_qtc_c_admin-request}

Request only the fixed administrator QTC reconciliation operation.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:qtc:admin-request`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_host_admin.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_host_admin.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:enrollment:prepare` {#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_prepare}

Prepare a bounded reviewable Stage Zero Owner-enrollment plan after one-time OS setup.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:qtc:enrollment:prepare`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_host_enrollment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_host_enrollment.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:enrollment:review-package` {#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_review-package}

Generate the exact unprivileged Owner-review package without protected staging or enrollment.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:qtc:enrollment:review-package -- --output <OUTPUT>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |
| `--output` | str | required | unset | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_host_enrollment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_host_enrollment.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:enrollment:status` {#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_status}

Read-only Stage Zero Owner-enrollment status.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:qtc:enrollment:status`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_host_enrollment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_host_enrollment.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:enrollment:upgrade-review-package` {#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_upgrade-review-package}

Generate the exact existing-host upgrade package from fixed protected readback.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:qtc:enrollment:upgrade-review-package -- --output <OUTPUT>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |
| `--output` | str | required | unset | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_host_enrollment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_host_enrollment.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:history:archive` {#task-lite_c_dev_c_qualification_c_qtc_c_history_c_archive}

Archive verified historical QTC transactions and history to the fixed NAS cold-storage location.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:qtc:history:archive`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

Prerequisites and nested calls · [lite:dev:qualification:qtc:history:mount-check](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_history_c_mount-check)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:history:mount-check` {#task-lite_c_dev_c_qualification_c_qtc_c_history_c_mount-check}

Require the fixed Pocket Lab Lite NAS CIFS mount before cold-storage operations.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Internal dependency only. Invoke the owning public workflow.

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:history:preflight` {#task-lite_c_dev_c_qualification_c_qtc_c_history_c_preflight}

Verify the NAS cold-storage archive and active local transaction without changing files.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:qtc:history:preflight`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

Prerequisites and nested calls · [lite:dev:qualification:qtc:history:mount-check](adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_history_c_mount-check)

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:qtc:status` {#task-lite_c_dev_c_qualification_c_qtc_c_status}

Read-only QTC standing-authority, trusted-bundle, service and candidate observation.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:qtc:status`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_trust_capsule.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_trust_capsule.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:authority` {#task-lite_c_dev_c_qualification_c_regression_c_authority}

Deferred backend authority, OPA, bootstrap and one-shot grant regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:authority`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_authority.py)

    Related inspection or validation · [lite:dev:qualification:regression:c3](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_c3)


## `lite:dev:qualification:regression:c3` {#task-lite_c_dev_c_qualification_c_regression_c_c3}

Deferred C3 identity, peer, custody, continuity and privileged-entrypoint regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:c3`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_external.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_external.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:cli` {#task-lite_c_dev_c_qualification_c_regression_c_cli}

Deferred CLI, JSON status, schema and storage-lifecycle regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:cli`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_orchestration.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:orchestration` {#task-lite_c_dev_c_qualification_c_regression_c_orchestration}

Deferred durable run-state, resume, terminal and resource reconciliation regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:orchestration`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_orchestration.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:producers` {#task-lite_c_dev_c_qualification_c_regression_c_producers}

Deferred producer scope, effective egress, Enhanced resource and receipt regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:producers`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_producers.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_producers.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:qtc` {#task-lite_c_dev_c_qualification_c_regression_c_qtc}

Deferred QTC/OTE trusted-installation, first-enrollment, reconciliation, custody, containment, authorization and sequencing regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:qtc`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qtc_containment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_containment.py) · [test_dev_storage_qtc_enrollment.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_enrollment.py) · [test_dev_storage_qtc_ote.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_ote.py) · [test_dev_storage_qtc_owner_package.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_owner_package.py) · [test_dev_storage_qtc_readiness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_readiness.py) · [test_dev_storage_qtc_source.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qtc_source.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:recovery` {#task-lite_c_dev_c_qualification_c_regression_c_recovery}

Deferred uncertain-effect, recovery authorization and cleanup regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:recovery`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_orchestration.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:runtime` {#task-lite_c_dev_c_qualification_c_regression_c_runtime}

Deferred coordinated-runtime cutover and lifecycle regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:runtime`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_orchestration.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:signer` {#task-lite_c_dev_c_qualification_c_regression_c_signer}

Deferred independent signer binding, replay and custody regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:signer`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_authority.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_authority.py) · [test_dev_storage_qli_runtime_readback.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_runtime_readback.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:regression:storage` {#task-lite_c_dev_c_qualification_c_regression_c_storage}

Deferred protected-storage, NAS identity and cleanup-disposition regressions.

**Isolated validation** · Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports. Keep failed evidence. Let the fixture owner finalize its disposable work.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:regression:storage`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [test_dev_storage_qli_orchestration.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_qli_orchestration.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:runtime:machine-activate` {#task-lite_c_dev_c_qualification_c_runtime_c_machine-activate}

Use separately signed promotion and recovery authority with the native coordinated owner.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:runtime:machine-activate -- --run-root <RUN-ROOT>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--run-root` | Path | required | unset | — |
| `--authorization` | Path | optional | unset | — |
| `--promotion-public-key` | Path | optional | unset | — |
| `--recovery-authorization` | Path | optional | unset | — |
| `--recovery-public-key` | Path | optional | unset | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_machine_controller.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_machine_controller.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:runtime:machine-prepare` {#task-lite_c_dev_c_qualification_c_runtime_c_machine-prepare}

Prepare the exact isolated machine-authorized checkpoint; independent signatures still required.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:runtime:machine-prepare -- --run-root <RUN-ROOT>`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--run-root` | Path | required | unset | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_machine_controller.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_machine_controller.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:runtime:machine-revoke` {#task-lite_c_dev_c_qualification_c_runtime_c_machine-revoke}

Revoke the exact terminal runtime machine principal after recovery disposition.

**Protected qualification** · Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools. Preserve signed records and workspaces. Resume only through the owning protocol.

Internal dependency only. Invoke the owning public workflow.

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--run-root` | Path | required | unset | — |
| `--confirm-recovery-disposed` | flag | required | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_machine_controller.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_machine_controller.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:setup` {#task-lite_c_dev_c_qualification_c_setup}

Discovery-first idempotent QL-I/QTC host readiness; no qualification side effect.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:setup`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |
| `--install-os-prerequisites` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [run-r01-live-qualification.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-r01-live-qualification.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:qualification:setup:os` {#task-lite_c_dev_c_qualification_c_setup_c_os}

One-time bounded noninteractive nftables prerequisite installation before Owner setup.

**Privileged setup or custody** · Separate Owner or administrator authorization required. May change protected state. Use the reviewed host recovery procedure. Never replay or edit trust records.

Invocation · `<reviewed prerequisites> task lite:dev:qualification:setup:os`

Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

| Option | Type | Use | Parser default | Choices |
| --- | --- | --- | --- | --- |
| `--json` | flag | optional | `false` | — |


[Guide](../../../development/storage/contribute.md) · [Component](system.md#component-trust) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/qli-run-state.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [qualification_os_prerequisites.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_os_prerequisites.py)

    Related inspection or validation · [lite:dev:qualification:regression:authority](adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)


## `lite:dev:scratch:prepare` {#task-lite_c_dev_c_scratch_c_prepare}

Prepare the repo-local development scratch root used by WSL2/CI tooling.

**Local configuration** · Only the current user should change preferences or scheduling. Review status and restore the previous setting. Disabling a timer leaves running work alone.

Internal dependency only. Invoke the owning public workflow.

Fixed wrapper. No forwarded options. Internal scratch preparation. Stop the parent on filesystem or custody failure.

[Guide](../../../development/storage/platforms.md) · [Component](system.md#component-history) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/facts.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) · [dev-scratch.sh](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev-scratch.sh)


## `lite:playwright:preflight` {#task-lite_c_playwright_c_preflight}

Validate the external WSL2 browser and record path/version evidence.

**Evidence refresh** · Expect bounded ledger and derived writes. Observe can submit opted-in alerts. Inspect history before retry. Keep the last committed observation.

Invocation · `<reviewed prerequisites> task lite:playwright:preflight`

Fixed wrapper. No forwarded options. Browser path and version evidence. No P5 reservation.

[Guide](../../../development/storage/produce.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) · [resolve-browser.mjs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/resolve-browser.mjs)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:release:dry-run` {#task-lite_c_release_c_dry-run}

Build dist.zip and validate the Lite release manifest/checksum without publishing.

**Producer work** · Requires explicit intent, tools, fresh admission and peak space. Leave protected outputs intact. Check R03 before restarting an interrupted run.

Invocation · `<reviewed prerequisites> task lite:release:dry-run`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

Producer · release-dry-run (reservation label)

[Guide](../../../development/storage/produce.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.release.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.release.yml) · [release_artifact_check.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/release_artifact_check.py) · [release-dry-run.sh](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/release-dry-run.sh)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)


## `lite:test:docs` {#task-lite_c_test_c_docs}

Validate the MkDocs portal with producer-owned per-run scratch on desktop and mobile.

**Producer work** · Requires explicit intent, tools, fresh admission and peak space. Leave protected outputs intact. Check R03 before restarting an interrupted run.

Invocation · `<reviewed prerequisites> task lite:test:docs`

Fixed wrapper. No forwarded options. Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract.

Prerequisites and nested calls · [lite:dev:scratch:prepare](adjacent.md#task-lite_c_dev_c_scratch_c_prepare), [lite:playwright:preflight](adjacent.md#task-lite_c_playwright_c_preflight)

Producer · [pocketlab-lite.docs-playwright](producers.md#producer-pocketlab-lite.docs-playwright)

[Guide](../../../development/storage/produce.md) · [Component](system.md#component-producers) · [Related contract](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/producer-registry.schema.json) · [Reasons](reasons.md)

??? info "Trace the wrapper"

    Source and fixture entry points · [Taskfile.docs.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) · [run-docs-tests.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/run-docs-tests.py)

    Related inspection or validation · [lite:dev:storage:p4:c1:regression](assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)
