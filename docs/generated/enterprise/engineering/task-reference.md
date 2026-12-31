---
title: "Task Reference"
description: "Executable engineering handbook generated from Taskfiles."
generated: true
audience: development
page_type: handbook
confidence: generated
---

# Task Reference — executable engineering handbook

## Workflow map

Tasks are documented without execution. See the [Development Storage Framework](../../../development/storage/index.md) for reviewed boundaries.

| Workflow | Task count |
| --- | --- |
| Development loop | 337 |
| Documentation loop | 67 |
| API-validation loop | 13 |
| Runtime-evidence loop | 51 |
| Security-analysis loop | 41 |
| Release loop | 30 |
| Recovery-diagnostics loop | 38 |

## `default`

**Purpose:** List Pocket Lab Lite development tasks

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task --list`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** --list

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task default`

## `lite`

**Purpose:** Compatibility alias for lite:check

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:check`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:check

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite`

## `lite:dev:qualification:credentials:revoke`

Revoke one approved role-specific independent credential through the custodian

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_credentials_c_revoke)

## `lite:dev:qualification:credentials:rotate`

Rotate one approved role-specific independent credential through the custodian

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_credentials_c_rotate)

## `lite:dev:qualification:fresh-bootstrap`

Initialize supported P3 evidence and bootstrap the fresh P4 trust anchor

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_fresh-bootstrap)

## `lite:dev:qualification:fresh-establish`

Complete the supported fresh QTC/QL-I establishment sequence after Owner staging

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_fresh-establish)

## `lite:dev:qualification:fresh-qualify`

Legacy QL-I infrastructure-only bridge; use the fixed P5 preparation and qualification tasks for execution

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_fresh-qualify)

## `lite:dev:qualification:p5:authorize`

Sign the fixed pending P5 run with the existing Owner key through protected source custody

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_authorize)

## `lite:dev:qualification:p5:fresh-prepare`

Establish fresh P3/P4/QL-I state, then prepare one bounded P5 approval

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_fresh-prepare)

## `lite:dev:qualification:p5:prepare`

Establish delegated candidate eligibility and run-bound containment for one P5 approval

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_prepare)

## `lite:dev:qualification:p5:qualify`

Execute the exact Owner-authorized P5 lanes through the pinned containment launcher

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_qualify)

## `lite:dev:qualification:p5:resume`

Resume only the exact authorized P5 run and preserve completed lane receipts

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_resume)

## `lite:dev:qualification:p5:status`

Read-only exact P5 authorization, lane and qualification status

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_p5_c_status)

## `lite:dev:qualification:qtc:admin-request`

Request only the fixed administrator QTC reconciliation operation

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_admin-request)

## `lite:dev:qualification:qtc:enrollment:prepare`

Prepare a bounded reviewable Stage Zero Owner-enrollment plan after one-time OS setup

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_prepare)

## `lite:dev:qualification:qtc:enrollment:review-package`

Generate the exact unprivileged Owner-review package without protected staging or enrollment

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_review-package)

## `lite:dev:qualification:qtc:enrollment:status`

Read-only Stage Zero Owner-enrollment status

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_status)

## `lite:dev:qualification:qtc:enrollment:upgrade-review-package`

Generate the exact existing-host upgrade package from fixed protected readback

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_enrollment_c_upgrade-review-package)

## `lite:dev:qualification:qtc:history:archive`

Archive verified historical QTC transactions and history to the fixed NAS cold-storage location

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_history_c_archive)

## `lite:dev:qualification:qtc:history:mount-check`

Require the fixed Pocket Lab Lite NAS CIFS mount before cold-storage operations

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_history_c_mount-check)

## `lite:dev:qualification:qtc:history:preflight`

Verify the NAS cold-storage archive and active local transaction without changing files

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_history_c_preflight)

## `lite:dev:qualification:qtc:status`

Read-only QTC standing-authority, trusted-bundle, service and candidate observation

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_qtc_c_status)

## `lite:dev:qualification:regression:authority`

Deferred backend authority, OPA, bootstrap and one-shot grant regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_authority)

## `lite:dev:qualification:regression:c3`

Deferred C3 identity, peer, custody, continuity and privileged-entrypoint regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_c3)

## `lite:dev:qualification:regression:cli`

Deferred CLI, JSON status, schema and storage-lifecycle regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_cli)

## `lite:dev:qualification:regression:orchestration`

Deferred durable run-state, resume, terminal and resource reconciliation regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_orchestration)

## `lite:dev:qualification:regression:producers`

Deferred producer scope, effective egress, Enhanced resource and receipt regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_producers)

## `lite:dev:qualification:regression:qtc`

Deferred QTC/OTE trusted-installation, first-enrollment, reconciliation, custody, containment, authorization and sequencing regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_qtc)

## `lite:dev:qualification:regression:recovery`

Deferred uncertain-effect, recovery authorization and cleanup regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_recovery)

## `lite:dev:qualification:regression:runtime`

Deferred coordinated-runtime cutover and lifecycle regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_runtime)

## `lite:dev:qualification:regression:signer`

Deferred independent signer binding, replay and custody regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_signer)

## `lite:dev:qualification:regression:storage`

Deferred protected-storage, NAS identity and cleanup-disposition regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_regression_c_storage)

## `lite:dev:qualification:runtime:machine-activate`

Use separately signed promotion and recovery authority with the native coordinated owner

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_runtime_c_machine-activate)

## `lite:dev:qualification:runtime:machine-prepare`

Prepare the exact isolated machine-authorized checkpoint; independent signatures still required

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_runtime_c_machine-prepare)

## `lite:dev:qualification:runtime:machine-revoke`

Revoke the exact terminal runtime machine principal after recovery disposition

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_runtime_c_machine-revoke)

## `lite:dev:qualification:setup`

Discovery-first idempotent QL-I/QTC host readiness; no qualification side effect

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_setup)

## `lite:dev:qualification:setup:os`

One-time bounded noninteractive nftables prerequisite installation before Owner setup

**Privileged setup or custody** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_qualification_c_setup_c_os)

## `lite:dev:scratch:check`

**Purpose:** Validate the repo-local Pocket Lab development scratch policy and filesystem

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/dev-scratch.sh check manual`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/dev-scratch.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:dev:scratch:check`

## `lite:dev:scratch:prepare`

Prepare the repo-local development scratch root used by WSL2/CI tooling

**Local configuration** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_dev_c_scratch_c_prepare)

## `lite:dev:storage`

Browse development storage and explicitly request bounded Observe

**Inspection with explicit refresh** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage)

## `lite:dev:storage:alerts`

Review recorded alerts or bounded history

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage_c_alerts)

## `lite:dev:storage:alerts:acknowledge`

Acknowledge one exact alert locally without recovery

**Local acknowledgement** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_alerts_c_acknowledge)

## `lite:dev:storage:completion`

Print static storage task completion for Bash or Zsh without installation

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage_c_completion)

## `lite:dev:storage:doctor`

Diagnose storage evidence and capacity without running Observe

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage_c_doctor)

## `lite:dev:storage:explain`

Explain exact P3 artifact (POCKETLAB_STORAGE_MANIFEST and POCKETLAB_STORAGE_ARTIFACT_ID)

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_explain)

## `lite:dev:storage:help`

Search local storage tasks by category, producer or reason code

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage_c_help)

## `lite:dev:storage:history`

Bounded read-only P3 operation history

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_history)

## `lite:dev:storage:insights`

Review up to seven UTC days of recorded observations and bounded receipts

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage_c_insights)

## `lite:dev:storage:inventory`

Read-only bounded P3 producer metadata inventory

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_inventory)

## `lite:dev:storage:maintenance:assisted`

Prepare exact reviewed archive proposals with P3 approval

**Evidence refresh** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_assisted)

## `lite:dev:storage:maintenance:automatic`

Evaluate automatic eligibility and fail closed without standing authority

**Evidence refresh** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_automatic)

## `lite:dev:storage:maintenance:observe`

Observe bounded developer storage without lifecycle mutation

**Evidence refresh** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_observe)

## `lite:dev:storage:maintenance:pause`

Pause new maintenance runs

**Local configuration** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_pause)

## `lite:dev:storage:maintenance:preview`

Read-only maintenance preview

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_preview)

## `lite:dev:storage:maintenance:resume`

Resume new maintenance observations

**Local configuration** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_resume)

## `lite:dev:storage:maintenance:schedule:disable`

Disable future Observe timer invocations

**Local configuration** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_disable)

## `lite:dev:storage:maintenance:schedule:enable`

Explicitly enable optional user Observe timer

**Local configuration** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_enable)

## `lite:dev:storage:maintenance:schedule:status`

Read-only user timer status

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_schedule_c_status)

## `lite:dev:storage:maintenance:status`

Read-only cached maintenance status

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_maintenance_c_status)

## `lite:dev:storage:notifications:disable`

Stop desktop delivery and cancel waiting attempts

**Local configuration** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_notifications_c_disable)

## `lite:dev:storage:notifications:enable`

Select one optional adapter and local delivery policy

**Local configuration** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_notifications_c_enable)

## `lite:dev:storage:notifications:status`

Inspect optional local desktop capability

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage_c_notifications_c_status)

## `lite:dev:storage:notifications:test`

Explicitly submit one benign local test to the enabled adapter

**Desktop delivery** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_notifications_c_test)

## `lite:dev:storage:p2:regression`

Focused P2 qualification only (no live NAS or runtime)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p2_c_regression)

## `lite:dev:storage:p3:admission`

P3 synthetic approval, admission, locking, quarantine and retirement regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_admission)

## `lite:dev:storage:p3:archive`

P3 synthetic archive, restore and interruption regressions; no live NAS

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_archive)

## `lite:dev:storage:p3:capacity`

P3-C operation capacity and platform applicability regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_capacity)

## `lite:dev:storage:p3:directory-restore`

P3-C directory restoration and compressed byte preservation

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_directory-restore)

## `lite:dev:storage:p3:general-archive`

P3-C general tree and archive format regressions (synthetic only)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_general-archive)

## `lite:dev:storage:p3:history`

P3-C sharded history and evidence integrity regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_history)

## `lite:dev:storage:p3:inventory`

P3 bounded inventory, measurement and plan regression fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_inventory)

## `lite:dev:storage:p3:provider`

P3-C local and mocked NAS provider admission; no live NAS

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_provider)

## `lite:dev:storage:p3:recovery`

P3-C separately approved recovery and linked evidence

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_recovery)

## `lite:dev:storage:p3:regression`

All bounded P3 synthetic lifecycle regressions (no historical operations)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_regression)

## `lite:dev:storage:p3:validate`

P3 static compilation and schema contract regressions (qualification only)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_p3_c_validate)

## `lite:dev:storage:p4:browser:managed`

Explicit opt-in managed mocked browser run (retains protected reports; no live runtime)

**Producer work** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_p4_c_browser_c_managed)

## `lite:dev:storage:p4:c1:regression`

Cooperative reference and lease regression source (isolated fixtures only)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c1_c_regression)

## `lite:dev:storage:p4:c2:authority:regression`

Dedicated C2 accounting, transport, journal, enforcement and trust regression (disposable fixtures only)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_authority_c_regression)

## `lite:dev:storage:p4:c2:c3:handoff`

Verify and package a new current-source 22-case Standard C2 handoff

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_c3_c_handoff)

## `lite:dev:storage:p4:c2:enforcement:discover`

Read-only Dev-PC enforcement capability discovery for an explicitly private workspace

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_enforcement_c_discover)

## `lite:dev:storage:p4:c2:regression`

Independent C2 lifecycle, resource and accounting regression source (isolated fixtures only)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_regression)

## `lite:dev:storage:p4:c2:source`

Bounded C2 source compile and accounting/lifecycle regression suite

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_source)

## `lite:dev:storage:p4:c2:standard`

Focused Standard WSL2 admission, reservation, supervision and profile regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c2_c_standard)

## `lite:dev:storage:p4:c3:authority`

Single read-only C3 authority over current-source handoff and fresh external evidence

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_authority)

## `lite:dev:storage:p4:c3:current-source`

Admit the owner-approved current-source C2 handoff into the C3 entry path

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_current-source)

## `lite:dev:storage:p4:c3:custodian`

Bounded external custody intake and quiesced-journal regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_custodian)

## `lite:dev:storage:p4:c3:historical`

Genuine historical Git objects and bounded evidence path checks (requires full reviewed Git history)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_historical)

## `lite:dev:storage:p4:c3:qualify`

Unattended bounded C3 Standard development qualification on native WSL2

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_qualify)

## `lite:dev:storage:p4:c3:regression`

C3 migration, external trust transition and current-source admission regressions (isolated fixtures only)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_regression)

## `lite:dev:storage:p4:c3:reviewer`

Separately administered programmable C3 reviewer; signs only the exact pre-review reconciliation

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c3_c_reviewer)

## `lite:dev:storage:p4:c4-c6:qualify`

Prepare the complete applicable C4-C6 Standard case selection; no formal aggregate is executed

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_qualify)

## `lite:dev:storage:p4:c4-c6:standard:qualify`

Execute the exact current-source 39-case P4 Standard aggregate; Enhanced cases are excluded

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_standard_c_qualify)

## `lite:dev:storage:p4:c4-c6:standard:replay`

Read-only replay of a completed current-source P4 Standard aggregate

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4-c6_c_standard_c_replay)

## `lite:dev:storage:p4:c4:qualify`

Prepare the exact C4 Standard-compatible Stage 2C selection; Enhanced cases remain excluded

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4_c_qualify)

## `lite:dev:storage:p4:c4:regression`

P4 C4 component provenance regressions (not actual qualification)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c4_c_regression)

## `lite:dev:storage:p4:c5:qualify`

Prepare the exact C5 Standard Stage 2C selection; no formal qualification is executed

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c5_c_qualify)

## `lite:dev:storage:p4:c5:regression`

P4 C5 managed derivative regressions (not actual qualification)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c5_c_regression)

## `lite:dev:storage:p4:c6:qualify`

Prepare the exact C6A Standard Stage 2C selection; C6B Enhanced cases remain excluded

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c6_c_qualify)

## `lite:dev:storage:p4:c6:regression`

P4 C6 package/cache producer regressions (not actual qualification)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_c6_c_regression)

## `lite:dev:storage:p4:cache:regenerate`

Explicit fresh bounded GitHub/PyPI tool-cache generation (no retirement)

**Producer work** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_p4_c_cache_c_regenerate)

## `lite:dev:storage:p4:q8-003:standard:qualify`

Execute one fresh canonical Q8-003 Standard allocation case

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_q8-003_c_standard_c_qualify)

## `lite:dev:storage:p4:q8-003:standard:replay`

Read-only replay of a completed standalone Q8-003 Standard case

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_q8-003_c_standard_c_replay)

## `lite:dev:storage:p4:qualification:assemble`

Explicit independent signed case bundle assembly; never activates a capability

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_assemble)

## `lite:dev:storage:p4:qualification:case`

Explicit isolated Dev-PC source-owned case collection (unsigned receipt draft only)

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_case)

## `lite:dev:storage:p4:qualification:preflight`

Read-only P4 independently reviewed HEAD, tree, branch, workspace and contract fingerprint preflight

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_preflight)

## `lite:dev:storage:p4:qualification:real-case`

Independently reviewed isolated actual producer observation; no operation or activation

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_real-case)

## `lite:dev:storage:p4:qualification:sign-case`

Explicit independent case signing; never activates a capability

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_sign-case)

## `lite:dev:storage:p4:qualification:static`

Independent P4 static and schema-definition qualification; no real producer operations

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_qualification_c_static)

## `lite:dev:storage:p4:regression`

Bounded P4 producer, signed authority, protection and profile regressions (isolated fixtures only)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_regression)

## `lite:dev:storage:p4:source:managed`

Explicit managed developer source package; protected local artifact, never a release

**Producer work** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_p4_c_source_c_managed)

## `lite:dev:storage:p4:standard:preflight`

Read-only all-case Standard readiness and Q8-003 infrastructure preflight

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/assurance.md#task-lite_c_dev_c_storage_c_p4_c_standard_c_preflight)

## `lite:dev:storage:p5:accounting`

Run focused P5 R01 allocation accounting qualification fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_accounting)

## `lite:dev:storage:p5:admission`

Run focused P5 admission qualification fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_admission)

## `lite:dev:storage:p5:policy`

Run focused P5 policy qualification fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_policy)

## `lite:dev:storage:p5:r01:authority`

Run isolated real-authority derivative and R01 source boundary fixtures (not production activation)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority)

## `lite:dev:storage:p5:r01:authority-matrix`

Read-only R01-001-B authority interaction matrix consistency (not qualification)

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_authority-matrix)

## `lite:dev:storage:p5:r01:deterministic`

Run focused R01 accounting regression and publication fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_deterministic)

## `lite:dev:storage:p5:r01:durability`

Run disposable SQLite rollback, quarantine, contention and publication fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_durability)

## `lite:dev:storage:p5:r01:live:qualify`

Run the unified source-owned QL-I workflow; live qualification remains separately authorized

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_qualify)

## `lite:dev:storage:p5:r01:live:regression`

Deferred QL-I/QTC behavioral regressions (no live effects)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_regression)

## `lite:dev:storage:p5:r01:live:resume`

Reconcile started stages and continue only safe never-started stages

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_resume)

## `lite:dev:storage:p5:r01:live:run-status`

Read-only independently pinned live run status; no network or service start

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_run-status)

## `lite:dev:storage:p5:r01:live:source-status`

Read-only historical source-status schema (not live readiness)

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_source-status)

## `lite:dev:storage:p5:r01:live:status`

Read-only current QL-I prerequisites, durable observations and historical qualification

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_live_c_status)

## `lite:dev:storage:p5:r01:native`

Run disposable ext4 native continuation and synthetic coordinator convergence fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_native)

## `lite:dev:storage:p5:r01:package-c`

Execute the deferred R01-001-C producer/coordinator regression source

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-c)

## `lite:dev:storage:p5:r01:package-c:source`

Inspect the source-bound R01-001-C producer/coordinator manifest (future qualification input)

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-c_c_source)

## `lite:dev:storage:p5:r01:package-d`

Execute the deferred R01-001-D trust/current-proof and preservation regression source

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-d)

## `lite:dev:storage:p5:r01:package-d:source`

Inspect the source-bound R01-001-D trust and preservation manifest (future qualification input)

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-d_c_source)

## `lite:dev:storage:p5:r01:package-e`

Execute the deferred R01-001-E native filesystem and convergence regression source

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-e)

## `lite:dev:storage:p5:r01:package-e:source`

Inspect the source-bound R01-001-E filesystem/accounting manifest (future qualification input)

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-e_c_source)

## `lite:dev:storage:p5:r01:package-f`

Execute the deferred R01-001-F source traceability regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-f)

## `lite:dev:storage:p5:r01:package-f:source`

Inspect the source-bound R01-001-F requirement reconciliation (future qualification input)

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-f_c_source)

## `lite:dev:storage:p5:r01:package-q:handover`

Display the prepared Package Q qualification handover without executing qualification

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_package-q_c_handover)

## `lite:dev:storage:p5:r01:performance`

Measure synthetic R01 coordinator at the small scale; output JSON to stdout

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_performance)

## `lite:dev:storage:p5:r01:source-census`

Read-only tracked source census consistency and closure gate (not runtime qualification)

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_source-census)

## `lite:dev:storage:p5:r01:stress`

Measure synthetic R01 coordinator at the record ceiling; output JSON to stdout

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_stress)

## `lite:dev:storage:p5:r01:validate-result`

Validate a previously captured synthetic benchmark JSON result (pass path after --)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r01_c_validate-result)

## `lite:dev:storage:p5:r02:admission`

Run P5 R02 stage-aware admission and compatibility fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_admission)

## `lite:dev:storage:p5:r02:measurement`

Run bounded P5 R02 sampled-measurement fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_measurement)

## `lite:dev:storage:p5:r02:status`

Read-only P5 R02 measurement status (no producer execution)

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/operations.md#task-lite_c_dev_c_storage_c_p5_c_r02_c_status)

## `lite:dev:storage:p5:r03:abandonment:proposal`

Read-only exact proposal assessment for one historical source-package reservation

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_proposal)

## `lite:dev:storage:p5:r03:abandonment:regression`

Isolated R03 abandoned-reservation disposition regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_regression)

## `lite:dev:storage:p5:r03:abandonment:status`

Read-only assessment of one historical source-package reservation

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_abandonment_c_status)

## `lite:dev:storage:p5:r03:phase-b`

Deferred fixture-only Phase B producer owner regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_phase-b)

## `lite:dev:storage:p5:r03:producer-qualification`

Deferred isolated R03 producer publication and positive replay fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_producer-qualification)

## `lite:dev:storage:p5:r03:reconcile`

Explicit owner-verified reconciliation of one exact P5 reservation

**Recovery mutation** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_reconcile)

## `lite:dev:storage:p5:r03:regression`

Deferred R03 shared recovery and admission regressions (disposable fixtures)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_regression)

## `lite:dev:storage:p5:r03:residual`

Deferred R03 residual source fixtures (no native producer launch)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_residual)

## `lite:dev:storage:p5:r03:retained-incomplete:execute`

Execute one exact retained-incomplete disposition with separate Owner approval

**Approval-bound effect** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_execute)

## `lite:dev:storage:p5:r03:retained-incomplete:proposal`

Read-only exact Owner proposal for retained-incomplete allowance accounting

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_proposal)

## `lite:dev:storage:p5:r03:retained-incomplete:regression`

Run isolated retained-incomplete accounting and admission regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_regression)

## `lite:dev:storage:p5:r03:retained-incomplete:status`

Read-only assessment of one historical protected-incomplete source-package reservation

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_retained-incomplete_c_status)

## `lite:dev:storage:p5:r03:status`

Read-only exact P5 reservation recovery status (no producer execution)

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r03_c_status)

## `lite:dev:storage:p5:r04:enroll`

Explicitly enroll the current checkout in the trusted local R04 domain

**Workspace enrollment** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_enroll)

## `lite:dev:storage:p5:r04:reconcile`

Reconcile one exact R04 shared transaction through local/R03 evidence

**Recovery mutation** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_reconcile)

## `lite:dev:storage:p5:r04:regression`

Run bounded R04 enrollment, contention, crash-boundary and R03-link fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_regression)

## `lite:dev:storage:p5:r04:status`

Read-only P5 R04 shared coordinator status (no create, settle or clear)

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_p5_c_r04_c_status)

## `lite:dev:storage:p5:r05`

Run bounded R05 integrated maintenance, accounting and R04 seam fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_r05)

## `lite:dev:storage:p5:regression`

Run focused P5 regression qualification fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_regression)

## `lite:dev:storage:p5:scheduler`

Run focused P5 scheduler qualification fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_scheduler)

## `lite:dev:storage:p5:validate`

Run focused P5 validate qualification fixtures

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/qualification.md#task-lite_c_dev_c_storage_c_p5_c_validate)

## `lite:dev:storage:plan`

Read-only P3 plan (POCKETLAB_STORAGE_MANIFEST, POCKETLAB_STORAGE_ARTIFACT_ID, POCKETLAB_STORAGE_ACTION)

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_plan)

## `lite:dev:storage:policy:evaluate`

Evaluate explicit sanitized facts with POCKETLAB_STORAGE_FACTS and POCKETLAB_STORAGE_AT

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_policy_c_evaluate)

## `lite:dev:storage:policy:explain`

Explain one decision using POCKETLAB_STORAGE_ARTIFACT_ID and explicit facts/time

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_policy_c_explain)

## `lite:dev:storage:policy:regression`

Bounded synthetic P2 policy regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_policy_c_regression)

## `lite:dev:storage:policy:validate`

Validate P2 declarative policy and registry (no artifact mutation)

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/recovery.md#task-lite_c_dev_c_storage_c_policy_c_validate)

## `lite:dev:storage:preflight`

Assess one managed producer peak without reserving storage

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage_c_preflight)

## `lite:dev:storage:productivity:regression`

Isolated Doctor, preflight, observations, task discovery and editor contracts

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_productivity_c_regression)

## `lite:dev:storage:regression`

Run bounded synthetic release-packaging and documentation-scratch lifecycle regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_regression)

## `lite:dev:storage:release:syft`

Bounded synthetic SBOM corrective regression (stub tool, not production Syft)

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_release_c_syft)

## `lite:dev:storage:release:syft:actual`

Explicit opt-in small fixture with independently verified Syft 1.50.0

**Protected qualification** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_release_c_syft_c_actual)

## `lite:dev:storage:release:zip`

Bounded synthetic coordinated ZIP corrective regression

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_release_c_zip)

## `lite:dev:storage:terminal:regression`

Isolated storage presentation, console and machine compatibility tests

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_terminal_c_regression)

## `lite:dev:storage:terminal:summary`

Show selected fields from one existing storage JSON report on stdin

**Read-only inspection** · [Options, prerequisites and evidence](../../development/storage/everyday.md#task-lite_c_dev_c_storage_c_terminal_c_summary)

## `lite:dev:storage:watch:regression`

Isolated Storage Watch contracts, SQLite, terminal and simulated adapter regressions

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_watch_c_regression)

## `lite:dev:storage:watch:validate`

Verify synthetic Storage Watch schemas and namespace ownership

**Isolated validation** · [Options, prerequisites and evidence](../../development/storage/baseline.md#task-lite_c_dev_c_storage_c_watch_c_validate)

## `lite:contracts:check`

**Purpose:** Check OpenAPI and fixture drift without modifying source

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_contracts.py check`
- `npx redocly lint contracts/generated/lite-openapi.json`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_contracts.py

**Outputs:** contracts/generated/lite-openapi.json

**Generated artifacts:** contracts/generated/lite-openapi.json

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:contracts:check`

## `lite:contracts:generate`

**Purpose:** Export the FastAPI Lite OpenAPI contract and generate sanitized canonical fixtures

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_contracts.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_contracts.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:contracts:generate`

## `lite:docs:architecture:check`

**Purpose:** Check Production architecture model and generated artifact drift

**Audience:** developer

**Dependencies:** lite:docs:architecture:validate

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/graphviz/generate_lite_architecture.py check`

**Environment:** None source-discovered

**Inputs:** scripts/docs/graphviz/generate_lite_architecture.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:docs:architecture:validate

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:architecture:check`

## `lite:docs:architecture:generate`

**Purpose:** Generate Production architecture pages, catalogs, and light/dark Graphviz diagrams

**Audience:** developer

**Dependencies:** lite:docs:architecture:icons:check

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/graphviz/generate_lite_architecture.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/graphviz/generate_lite_architecture.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:docs:architecture:icons:check

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:architecture:generate`

## `lite:docs:architecture:icons:check`

**Purpose:** Verify pinned repository-owned architecture icons without network access

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-architecture-icons.sh --check`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-architecture-icons.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:architecture:icons:check`

## `lite:docs:architecture:validate`

**Purpose:** Validate canonical architecture metadata, sources, icons, links, and accessibility

**Audience:** developer

**Dependencies:** lite:docs:architecture:icons:check

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/graphviz/generate_lite_architecture.py validate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/graphviz/generate_lite_architecture.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:docs:architecture:icons:check

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:architecture:validate`

## `lite:docs:assurance:check`

**Purpose:** Reject qualification reference, diagram, Task and source drift

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `git ls-files -z | {{.PYTHON}} -B scripts/docs/assurance_reference.py check`

**Environment:** None source-discovered

**Inputs:** scripts/docs/assurance_reference.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:assurance:check`

## `lite:docs:assurance:generate`

**Purpose:** Generate tracked qualification routes, source contracts and diagrams

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `git ls-files -z | {{.PYTHON}} -B scripts/docs/assurance_reference.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/assurance_reference.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:assurance:generate`

## `lite:docs:backend-tests`

**Purpose:** Run backend Documentation Platform ownership, wiring, and architecture contract tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/backend/test_lite_development_documentation_platform.py tests/backend/test_lite_complete_documentation_platform.py tests/backend/test_lite_production_architecture_platform.py`

**Environment:** None source-discovered

**Inputs:** tests/backend/test_lite_complete_documentation_platform.py, tests/backend/test_lite_development_documentation_platform.py, tests/backend/test_lite_production_architecture_platform.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:backend-tests`

## `lite:docs:bootstrap`

**Purpose:** Generate bootstrap-stage documentation without executing any stage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section bootstrap`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:bootstrap`

## `lite:docs:capabilities`

**Purpose:** Generate canonical device capability and role catalogs

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section capabilities`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:capabilities`

## `lite:docs:check`

**Purpose:** Strict combined documentation, schema, runtime, diagram, contract, safety, and MkDocs gate

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `{{if eq (default "0" .POCKETLAB_LANE_RECEIPTS) "1"}}{{.PYTHON}} scripts/dev/lite/assurance_run.py docs{{else}}task lite:docs:check:steps{{end}}`

**Environment:** POCKETLAB_LANE_RECEIPTS

**Inputs:** scripts/dev/lite/assurance_run.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:check`

## `lite:docs:check:steps`

**Purpose:** Execute the ordered strict checks owned by lite:docs:check

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:docs:tools:check`
- `task lite:docs:security-assurance:check`
- `task lite:contracts:check`
- `task lite:docs:platform:check`
- `task lite:docs:runtime:check`
- `task lite:docs:parity:check`
- `task lite:docs:health:check`
- `task lite:docs:storage:check`
- `task lite:docs:assurance:check`
- `task lite:docs:knowledge:check`
- `task lite:docs:codebase-map:check`
- `task lite:docs:intelligence:check`
- `task lite:docs:enterprise:check`
- `task lite:docs:architecture:check`
- `task lite:docs:development:check`
- `task lite:docs:production:check`
- `{{.PYTHON}} scripts/docs/sqlite/generate_schemaspy.py check`
- `task lite:docs:diagrams:check`
- `task lite:docs:backend-tests`
- `{{.PYTHON}} -m mkdocs build --strict`
- `task lite:docs:runtime-network:check`

**Environment:** None source-discovered

**Inputs:** scripts/docs/sqlite/generate_schemaspy.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:contracts:check, lite:docs:architecture:check, lite:docs:assurance:check, lite:docs:backend-tests, lite:docs:codebase-map:check, lite:docs:development:check, lite:docs:diagrams:check, lite:docs:enterprise:check, lite:docs:health:check, lite:docs:intelligence:check, lite:docs:knowledge:check, lite:docs:parity:check, lite:docs:platform:check, lite:docs:production:check, lite:docs:runtime-network:check, lite:docs:runtime:check, lite:docs:security-assurance:check, lite:docs:storage:check, lite:docs:tools:check

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:check:steps`

## `lite:docs:codebase-map:check`

**Purpose:** Check Codebase Map schema, Git inventory parity, relationships, redaction, browser projection, and clean structural delta

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_codebase_map.py check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/docs/test_codebase_map.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_codebase_map.py, tests/docs/test_codebase_map.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:codebase-map:check`

## `lite:docs:codebase-map:generate`

**Purpose:** Generate the deterministic Git-tracked Codebase Map model, browser projection, documentation health, and clean structural delta

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_codebase_map.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_codebase_map.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:codebase-map:generate`

## `lite:docs:configuration`

**Purpose:** Generate sanitized environment-variable documentation

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section configuration`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:configuration`

## `lite:docs:development:check`

**Purpose:** Check Development documentation drift and safety

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_docs.py check --audience development`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_docs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:development:check`

## `lite:docs:development:generate`

**Purpose:** Generate source-grounded Development documentation

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_docs.py generate --audience development`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_docs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:development:generate`

## `lite:docs:diagrams:check`

**Purpose:** Check Graphviz source and SVG drift

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/graphviz/generate_lite_diagrams.py check`

**Environment:** None source-discovered

**Inputs:** scripts/docs/graphviz/generate_lite_diagrams.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:diagrams:check`

## `lite:docs:diagrams:generate`

**Purpose:** Generate linked light and dark Graphviz architecture diagrams

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/graphviz/generate_lite_diagrams.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/graphviz/generate_lite_diagrams.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:diagrams:generate`

## `lite:docs:enterprise-tools:check`

**Purpose:** Verify the complete pinned enterprise documentation toolchain without downloads, upgrades, runtime access or scanner execution

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-enterprise-tools.sh --check {{if .INCLUDE_OPTIONAL}}--include-optional{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-documentation-enterprise-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:enterprise-tools:check`

## `lite:docs:enterprise-tools:plan`

**Purpose:** Show the complete idempotent WSL2/CI Documentation Platform tool plan, including optional Threat Dragon/Dependency-Track when requested

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-enterprise-tools.sh --plan {{if .INCLUDE_OPTIONAL}}--include-optional{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-documentation-enterprise-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:enterprise-tools:plan`

## `lite:docs:enterprise-tools:setup`

**Purpose:** Install only missing pinned Documentation Platform, security/supply-chain and architecture-icon tooling on WSL2/Ubuntu/CI

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-enterprise-tools.sh --install-missing {{if .INCLUDE_OPTIONAL}}--include-optional{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-documentation-enterprise-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:enterprise-tools:setup`

## `lite:docs:enterprise-tools:update`

**Purpose:** Explicitly update reviewed security-tool pins and repair architecture icons; never runs automatically

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-enterprise-tools.sh --update {{if .INCLUDE_OPTIONAL}}--include-optional{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-documentation-enterprise-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:enterprise-tools:update`

## `lite:docs:enterprise:check`

**Purpose:** Check enterprise Documentation Platform determinism, IA, page anatomy, search synonyms, sanitization, and canonical threat/release/supply-chain projections

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/generate_enterprise_documentation.py check`
- `task lite:docs:ia:check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/docs/test_enterprise_documentation.py tests/docs/test_enterprise_completion.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/generate_enterprise_documentation.py, tests/docs/test_enterprise_completion.py, tests/docs/test_enterprise_documentation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:docs:ia:check

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:enterprise:check`

## `lite:docs:enterprise:generate`

**Purpose:** Generate enterprise documentation intelligence, threat model, dependency visualizations, engineering handbooks, and fail-closed release/supply-chain projections

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/generate_enterprise_documentation.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/generate_enterprise_documentation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:enterprise:generate`

## `lite:docs:events`

**Purpose:** Generate the Lite NATS and AsyncAPI event catalog

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section events`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:events`

## `lite:docs:frontend-api`

**Purpose:** Generate frontend/API ownership and field-level compatibility reports

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section frontend-api`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:frontend-api`

## `lite:docs:generate`

**Purpose:** Generate contracts, catalogs, runtime evidence, architecture, Development/Production docs, SchemaSpy, and diagrams

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:docs:tools:check`
- `task lite:contracts:generate`
- `task lite:docs:platform:generate`
- `task lite:docs:runtime:generate`
- `task lite:docs:parity:generate`
- `task lite:docs:health:generate`
- `task lite:docs:architecture:generate`
- `task lite:docs:storage:generate`
- `task lite:docs:assurance:generate`
- `task lite:docs:knowledge:generate`
- `task lite:docs:intelligence:generate`
- `task lite:docs:development:generate`
- `task lite:docs:production:generate`
- `task lite:docs:enterprise:generate`
- `{{.PYTHON}} scripts/docs/sqlite/generate_schemaspy.py generate`
- `task lite:docs:diagrams:generate`
- `task lite:docs:codebase-map:generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/sqlite/generate_schemaspy.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:contracts:generate, lite:docs:architecture:generate, lite:docs:assurance:generate, lite:docs:codebase-map:generate, lite:docs:development:generate, lite:docs:diagrams:generate, lite:docs:enterprise:generate, lite:docs:health:generate, lite:docs:intelligence:generate, lite:docs:knowledge:generate, lite:docs:parity:generate, lite:docs:platform:generate, lite:docs:production:generate, lite:docs:runtime:generate, lite:docs:storage:generate, lite:docs:tools:check

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:generate`

## `lite:docs:health:check`

**Purpose:** Check release binding, schema, health/parity independence, capability roles, sanitization, and deterministic operational-health drift

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/generate_domain_operational_health.py check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/docs/test_operational_health_bridge.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/generate_domain_operational_health.py, tests/docs/test_operational_health_bridge.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:health:check`

## `lite:docs:health:generate`

**Purpose:** Generate release-bound Lite domain operational health and platform capability evidence from promoted sanitized runtime verification

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/generate_domain_operational_health.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/generate_domain_operational_health.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:health:generate`

## `lite:docs:ia:check`

**Purpose:** Check Documentation Platform IA determinism, canonical navigation ownership, bounded relationships, search destinations, and redaction fences

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/documentation_ia.py check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/docs/test_documentation_ia.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/documentation_ia.py, tests/docs/test_documentation_ia.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:ia:check`

## `lite:docs:ia:generate`

**Purpose:** Generate deterministic Documentation Platform IA hubs, feature journeys, page inventory, cross-links, and static search metadata

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/documentation_ia.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/documentation_ia.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:ia:generate`

## `lite:docs:intelligence:check`

**Purpose:** Check Documentation Intelligence, UX contract, performance budgets, sanitization, and generated drift

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/intelligence/generate_documentation_intelligence.py check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/docs/test_documentation_intelligence.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/intelligence/generate_documentation_intelligence.py, tests/docs/test_documentation_intelligence.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:intelligence:check`

## `lite:docs:intelligence:generate`

**Purpose:** Generate diagnostic Documentation Intelligence and Experience views from canonical source and promoted evidence

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/intelligence/generate_documentation_intelligence.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/intelligence/generate_documentation_intelligence.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:intelligence:generate`

## `lite:docs:knowledge:ai-export`

**Purpose:** Validate the sanitized deterministic AI-ready knowledge export

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_knowledge.py ai-export`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_knowledge.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:knowledge:ai-export`

## `lite:docs:knowledge:check`

**Purpose:** Check knowledge schemas, graph integrity, Enterprise Knowledgebase graph projection, links, sanitization, and generated drift

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_knowledge.py check`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_knowledge.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:knowledge:check`

## `lite:docs:knowledge:generate`

**Purpose:** Generate the living Pocket Lab Lite knowledge graph, AI export, Development/Production pages, and Enterprise Knowledgebase graph projection

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_knowledge.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_knowledge.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:knowledge:generate`

## `lite:docs:knowledge:graph`

**Purpose:** Validate the canonical knowledge graph and backlinks

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_knowledge.py graph`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_knowledge.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:knowledge:graph`

## `lite:docs:knowledge:health`

**Purpose:** Validate the generated operational-health encyclopedia

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_knowledge.py health`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_knowledge.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:knowledge:health`

## `lite:docs:knowledge:releases`

**Purpose:** Validate release knowledge and semantic change metadata

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_knowledge.py releases`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_knowledge.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:knowledge:releases`

## `lite:docs:knowledge:traceability`

**Purpose:** Validate requirement, implementation, and test traceability

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/knowledge/generate_knowledge.py traceability`

**Environment:** None source-discovered

**Inputs:** scripts/docs/knowledge/generate_knowledge.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:knowledge:traceability`

## `lite:docs:openapi`

**Purpose:** Export OpenAPI, generate the detailed Lite API reference, and run Redocly

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:contracts:generate`
- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section openapi`
- `npx redocly lint contracts/generated/lite-openapi.json`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** contracts/generated/lite-openapi.json

**Generated artifacts:** contracts/generated/lite-openapi.json

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:contracts:generate

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:openapi`

## `lite:docs:platform:check`

**Purpose:** Check all lightweight source-derived catalog drift and safety

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/run_platform_catalogs.py check --section all`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/run_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:platform:check`

## `lite:docs:platform:generate`

**Purpose:** Generate all lightweight source-derived catalogs in one bounded process

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/run_platform_catalogs.py generate --section all`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/run_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:platform:generate`

## `lite:docs:production:check`

**Purpose:** Check Production documentation drift and partial/planned boundaries

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_docs.py check --audience production`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_docs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:production:check`

## `lite:docs:production:generate`

**Purpose:** Generate verified deployable Production user documentation

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_docs.py generate --audience production`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_docs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:production:generate`

## `lite:docs:projections`

**Purpose:** Generate the prepared-projection ownership and freshness catalog

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section projections`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:projections`

## `lite:docs:provenance:generate`

**Purpose:** Generate SLSA-style release provenance metadata without claiming a formal SLSA level or signing implicitly

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/release_provenance.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/release_provenance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:provenance:generate`

## `lite:docs:provenance:sign`

**Purpose:** Explicitly sign a release artifact with Cosign keyless/default Sigstore flow; ARTIFACT and BUNDLE are required and no private key is stored by the task

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `test -n "{{.ARTIFACT}}" && test -n "{{.BUNDLE}}" || (echo "ARTIFACT and BUNDLE are required" >&2; exit 2)`
- `{{.PYTHON}} scripts/docs/enterprise/release_provenance.py sign --artifact {{.ARTIFACT}} --bundle {{.BUNDLE}}`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/release_provenance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:provenance:sign`

## `lite:docs:provenance:sign-release-set`

**Purpose:** Explicitly sign all applicable local release artifacts (dist.zip, release manifest, CycloneDX SBOMs, provenance) into transient Sigstore bundles

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/release_provenance.py sign-release-set {{if .SIGNATURE_DIR}}--directory {{.SIGNATURE_DIR}}{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/release_provenance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:provenance:sign-release-set`

## `lite:docs:provenance:verify`

**Purpose:** Explicitly verify a Cosign/Sigstore blob bundle against the expected certificate identity and OIDC issuer

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `test -n "{{.ARTIFACT}}" && test -n "{{.BUNDLE}}" && test -n "{{.IDENTITY}}" && test -n "{{.ISSUER}}" || (echo "ARTIFACT, BUNDLE, IDENTITY and ISSUER are required" >&2; exit 2)`
- `{{.PYTHON}} scripts/docs/enterprise/release_provenance.py verify --artifact {{.ARTIFACT}} --bundle {{.BUNDLE}} --identity {{.IDENTITY}} --issuer {{.ISSUER}}`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/release_provenance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:provenance:verify`

## `lite:docs:provenance:verify-release-set`

**Purpose:** Verify every release-set Sigstore bundle and optionally promote only sanitized verification evidence into the canonical release documentation contract

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `test -n "{{.IDENTITY}}" && test -n "{{.ISSUER}}" || (echo "IDENTITY and ISSUER are required" >&2; exit 2)`
- `{{.PYTHON}} scripts/docs/enterprise/release_provenance.py verify-release-set {{if .SIGNATURE_DIR}}--directory {{.SIGNATURE_DIR}}{{end}} --identity {{.IDENTITY}} --issuer {{.ISSUER}} {{if .PROMOTE}}--promote{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/release_provenance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:provenance:verify-release-set`

## `lite:docs:reason-codes`

**Purpose:** Generate and validate the canonical reason-code registry

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/run_platform_catalogs.py generate --section reason-codes`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/run_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:reason-codes`

## `lite:docs:recovery`

**Purpose:** Generate Recovery contract and state-machine references

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section recovery`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:recovery`

## `lite:docs:redaction`

**Purpose:** Generate consolidated redaction and secret-safety coverage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section redaction`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:redaction`

## `lite:docs:release-assurance:capture`

**Purpose:** Explicitly capture and verify sanitized GitHub Release identity/artifact evidence into transient .pocketlab-dev storage; never called by MkDocs

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `test -n "{{.TAG}}" && test -n "{{.REPO}}" || (echo "TAG and REPO are required" >&2; exit 2)`
- `{{.PYTHON}} scripts/docs/enterprise/release_evidence_promotion.py capture --tag {{.TAG}} --repo {{.REPO}}`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/release_evidence_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=True; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:release-assurance:capture`

## `lite:docs:release-assurance:check`

**Purpose:** Validate promoted release evidence offline without GitHub polling

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/release_evidence_promotion.py check`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/release_evidence_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:release-assurance:check`

## `lite:docs:release-assurance:promote`

**Purpose:** Explicitly promote a validated release capture into append-only canonical release evidence

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `test -n "{{.TAG}}" || (echo "TAG is required" >&2; exit 2)`
- `POCKETLAB_RELEASE_EVIDENCE_PROMOTE=1 {{.PYTHON}} scripts/docs/enterprise/release_evidence_promotion.py promote --tag {{.TAG}}`

**Environment:** POCKETLAB_RELEASE_EVIDENCE_PROMOTE

**Inputs:** scripts/docs/enterprise/release_evidence_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:release-assurance:promote`

## `lite:docs:release-evidence`

**Purpose:** Generate release documents only from verified release manifests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section release`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:release-evidence`

## `lite:docs:runtime-network:check`

**Purpose:** Verify generated docs have no external runtime repository API dependency

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/check_docs_runtime_network_fence.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/check_docs_runtime_network_fence.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:runtime-network:check`

## `lite:docs:runtime:check`

**Purpose:** Check promoted runtime baseline schemas, redaction, determinism, and generated drift

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/generate_termux_runtime_docs.py check`
- `{{.PYTHON}} scripts/docs/runtime/runtime_redaction.py --paths architecture/runtime-baselines contracts/generated/runtime docs/generated/development/runtime-verification.md docs/generated/production/android-termux-runtime.md docs/generated/production/services-pm2-runtime.md docs/generated/production/remote-access-runtime.md`

**Environment:** None source-discovered

**Inputs:** architecture/runtime-baselines, scripts/docs/runtime/generate_termux_runtime_docs.py, scripts/docs/runtime/runtime_redaction.py

**Outputs:** contracts/generated/runtime, docs/generated/development/runtime-verification.md, docs/generated/production/android-termux-runtime.md, docs/generated/production/remote-access-runtime.md, docs/generated/production/services-pm2-runtime.md

**Generated artifacts:** contracts/generated/runtime, docs/generated/development/runtime-verification.md, docs/generated/production/android-termux-runtime.md, docs/generated/production/remote-access-runtime.md, docs/generated/production/services-pm2-runtime.md

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:runtime:check`

## `lite:docs:runtime:generate`

**Purpose:** Generate tracked runtime contracts and pages from the promoted baseline only

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/generate_termux_runtime_docs.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/generate_termux_runtime_docs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:runtime:generate`

## `lite:docs:security`

**Purpose:** Generate canonical Security profile documentation

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section security`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:security`

## `lite:docs:security-assurance:check`

**Purpose:** Check the source-owned Security Assurance Playbook tree against current registries, routes, CLI commands, tasks, and safety markers

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/check_security_assurance_playbooks.py`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/docs/test_security_assurance_playbooks.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/check_security_assurance_playbooks.py, tests/docs/test_security_assurance_playbooks.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:security-assurance:check`

## `lite:docs:security-tools:check`

**Purpose:** Check existing Graphviz/SchemaSpy prerequisites plus pinned heavy Documentation Platform security/supply-chain tools on WSL2/CI without installing or upgrading them

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-tools.sh --check`
- `bash scripts/dev/lite/check-documentation-security-tools.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/check-documentation-security-tools.sh, scripts/dev/lite/setup-documentation-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:security-tools:check`

## `lite:docs:security-tools:plan`

**Purpose:** Show the pinned architecture-aware WSL2/CI security-tool installation plan without downloading anything

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-security-tools.sh --plan`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-documentation-security-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:security-tools:plan`

## `lite:docs:security-tools:setup`

**Purpose:** Install missing pinned Documentation Platform security/supply-chain tools plus the existing Graphviz/SchemaSpy documentation prerequisites on WSL2/CI without upgrading working tools

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-tools.sh --install-missing`
- `bash scripts/dev/lite/setup-documentation-security-tools.sh --install-missing`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-documentation-security-tools.sh, scripts/dev/lite/setup-documentation-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:security-tools:setup`

## `lite:docs:security-tools:update`

**Purpose:** Explicitly update/replace mismatched Documentation Platform security tools to the canonical reviewed pins; never runs automatically

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-security-tools.sh --update`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-documentation-security-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:security-tools:update`

## `lite:docs:serve`

**Purpose:** Serve combined Development and Production docs locally

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/serve-docs.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/serve-docs.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:serve`

## `lite:docs:services`

**Purpose:** Generate the approved PM2 service catalog

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section services`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:services`

## `lite:docs:sqlite`

**Purpose:** Generate data-free SQLite metadata and normalized SchemaSpy documentation

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section sqlite`
- `{{.PYTHON}} scripts/docs/sqlite/generate_schemaspy.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py, scripts/docs/sqlite/generate_schemaspy.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:sqlite`

## `lite:docs:sqlite:check`

**Purpose:** Check data-free SQLite metadata and SchemaSpy drift

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py check --section sqlite`
- `{{.PYTHON}} scripts/docs/sqlite/generate_schemaspy.py check`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py, scripts/docs/sqlite/generate_schemaspy.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:sqlite:check`

## `lite:docs:storage:check`

**Purpose:** Verify storage sources, effect review, navigation, owned assets and drift

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `git ls-files -z | {{.PYTHON}} -B scripts/docs/storage/generate.py check`
- `task lite:docs:storage:tests`

**Environment:** None source-discovered

**Inputs:** scripts/docs/storage/generate.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:docs:storage:tests

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:storage:check`

## `lite:docs:storage:generate`

**Purpose:** Generate the offline Development Storage handbook, diagrams and source manifest

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `git ls-files -z | {{.PYTHON}} -B scripts/docs/storage/generate.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/storage/generate.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:storage:generate`

## `lite:docs:storage:tests`

**Purpose:** Run isolated source and fixture tests for the Development Storage handbook

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -B -m pytest -p no:cacheprovider -q tests/docs/test_storage_handbook.py`

**Environment:** None source-discovered

**Inputs:** tests/docs/test_storage_handbook.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:storage:tests`

## `lite:docs:supply-chain:capture`

**Purpose:** Run a bounded local/CI diagnostic supply-chain capture into transient .pocketlab-dev evidence; never invoked by docs generation and never treated as release qualification by itself

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/dev-scratch.sh run security-tools -- {{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py capture {{if .RUN_DIR}}--run-dir {{.RUN_DIR}}{{end}} {{if .INCLUDE_GIT_HISTORY}}--include-git-history{{end}} {{if .SCANNER}}--only {{.SCANNER}}{{end}} {{if .ENABLE_SCANCODE}}--enable-scancode{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/dev-scratch.sh, scripts/docs/enterprise/supply_chain_automation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:supply-chain:capture`

## `lite:docs:supply-chain:check`

**Purpose:** Validate already-promoted canonical supply-chain evidence without running scanners or accessing runtime

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py check`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/supply_chain_automation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:supply-chain:check`

## `lite:docs:supply-chain:dependency-track:export`

**Purpose:** Stage canonical CycloneDX files for optional Dependency-Track import; MkDocs never depends on the external service

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py dependency-track-export`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/supply_chain_automation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:supply-chain:dependency-track:export`

## `lite:docs:supply-chain:promote`

**Purpose:** Explicitly normalize and promote a reviewed WSL2/CI supply-chain capture into sanitized canonical CycloneDX/security contracts

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `test -n "{{.RUN_DIR}}" || (echo "RUN_DIR is required, e.g. task lite:docs:supply-chain:promote RUN_DIR=.pocketlab-dev/documentation-security/runs/<run>" >&2; exit 2)`
- `{{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py promote --run-dir {{.RUN_DIR}}`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/supply_chain_automation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:supply-chain:promote`

## `lite:docs:supply-chain:qualify`

**Purpose:** Dispatch the canonical release qualification to GitHub Actions; does not run heavy scanners inside VS Code/WSL interactively

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `set -euo pipefail
command -v gh >/dev/null 2>&1 || { echo "ERROR gh CLI is required for canonical release qualification" >&2; exit 2; }
test "$(git branch --show-current)" = "main" || { echo "ERROR canonical release qualification must be dispatched from main" >&2; exit 2; }
test -z "$(git status --porcelain)" || { echo "ERROR working tree must be clean before release qualification" >&2; exit 2; }
git fetch origin main
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" || { echo "ERROR local main must exactly match origin/main" >&2; exit 2; }
history="false"
if [ -n "{{.INCLUDE_GIT_HISTORY}}" ]; then history="true"; fi
deep_license="false"
if [ -n "{{.DEEP_LICENSE_SCAN}}" ]; then deep_license="true"; fi
gh workflow run docs-security-supply-chain.yml --ref main \
  -f include_git_history="$history" \
  -f deep_license_scan="$deep_license"
printf 'PASS canonical release qualification dispatched to GitHub Actions for %s\n' "$(git rev-parse HEAD)"
printf 'Use: gh run list --workflow docs-security-supply-chain.yml --branch main --limit 5\n'
printf 'Inspect the selected run with the one-shot command: gh run view <run-id>.\n'
`

**Environment:** None source-discovered

**Inputs:** origin/main

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:supply-chain:qualify`

## `lite:docs:supply-chain:qualify:local`

**Purpose:** Explicit local diagnostic qualification for development only; canonical release qualification remains CI-owned

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `set -euo pipefail
run_dir=".pocketlab-dev/documentation-security/runs/local-$(date -u +%Y%m%dT%H%M%SZ)-$$"
history_arg=""
if [ -n "{{.INCLUDE_GIT_HISTORY}}" ]; then history_arg="--include-git-history"; fi
bash scripts/dev/lite/dev-scratch.sh run security-tools -- \
  {{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py capture --run-dir "$run_dir" $history_arg
{{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py promote --run-dir "$run_dir"
{{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py check
printf 'Local diagnostic supply-chain evidence promoted from %s; this is not canonical release qualification.\n' "$run_dir"
`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/dev-scratch.sh, scripts/docs/enterprise/supply_chain_automation.py

**Outputs:** .pocketlab-dev/documentation-security/runs/local-

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=True; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:supply-chain:qualify:local`

## `lite:docs:supply-chain:resume`

**Purpose:** Resume an interrupted bounded supply-chain capture from its validated checkpoint without rerunning successful scanner steps

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `test -n "{{.RUN_DIR}}" || (echo "RUN_DIR is required" >&2; exit 2)`
- `bash scripts/dev/lite/dev-scratch.sh run security-tools -- {{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py capture --run-dir {{.RUN_DIR}} --resume {{if .INCLUDE_GIT_HISTORY}}--include-git-history{{end}} {{if .SCANNER}}--only {{.SCANNER}}{{end}} {{if .ENABLE_SCANCODE}}--enable-scancode{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/dev-scratch.sh, scripts/docs/enterprise/supply_chain_automation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:supply-chain:resume`

## `lite:docs:supply-chain:status`

**Purpose:** Show checkpointed per-scanner progress and the last sanitized failure classification for a transient supply-chain run

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `test -n "{{.RUN_DIR}}" || (echo "RUN_DIR is required" >&2; exit 2)`
- `{{.PYTHON}} scripts/docs/enterprise/supply_chain_automation.py status --run-dir {{.RUN_DIR}}`

**Environment:** None source-discovered

**Inputs:** scripts/docs/enterprise/supply_chain_automation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:supply-chain:status`

## `lite:docs:sync`

**Purpose:** Regenerate the complete tracked Documentation Platform from canonical sources and the promoted runtime baseline, then run the strict drift/safety/MkDocs gate

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:docs:generate`
- `task lite:docs:check`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:docs:check, lite:docs:generate

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:sync`

## `lite:docs:tools:check`

**Purpose:** Verify pinned development-only documentation tools without changing the host

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-documentation-tools.sh --check`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-documentation-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:tools:check`

## `lite:docs:ui`

**Purpose:** Generate the canonical Storybook UI-state catalog

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section ui`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:ui`

## `lite:docs:ui:screenshots`

**Purpose:** Build Storybook once and capture bounded mobile and desktop documentation screenshots

**Audience:** developer

**Dependencies:** lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run build-storybook`
- `node scripts/docs/lite/capture-storybook.mjs`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/capture-storybook.mjs

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:ui:screenshots`

## `lite:docs:validation`

**Purpose:** Generate readiness documentation only from recorded validation evidence

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/lite/generate_platform_catalogs.py generate --section validation`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_platform_catalogs.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:validation`

## `lite:runtime:ssh:check`

**Purpose:** Verify the managed private, key-only, host-key-checked Termux SSH alias

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/docs/runtime/check_termux_ssh.sh`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/check_termux_ssh.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:runtime:ssh:check`

## `lite:runtime:ssh:setup`

**Purpose:** Configure the managed WSL-only Termux SSH alias after explicit host-key approval

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/docs/runtime/setup_termux_ssh.sh --configure`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/setup_termux_ssh.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:ssh:setup`

## `lite:runtime:termux:capture`

**Purpose:** Run one bounded read-only SSH probe and create a local sanitized projection

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/docs/runtime/capture_termux_runtime.sh`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/capture_termux_runtime.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=True; promotes evidence=False

**Runtime:** requires Termux=True; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:termux:capture`

## `lite:runtime:termux:clean`

**Purpose:** Remove transient raw layers and stale local captures idempotently

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/promote_termux_runtime.py clean`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/promote_termux_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:termux:clean`

## `lite:runtime:termux:diff`

**Purpose:** Show a semantic path-only diff against the promoted runtime baseline

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/promote_termux_runtime.py diff`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/promote_termux_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:termux:diff`

## `lite:runtime:termux:inspect`

**Purpose:** Inspect the latest safe local Termux projection without printing identities

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/promote_termux_runtime.py inspect`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/promote_termux_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:termux:inspect`

## `lite:runtime:termux:promote`

**Purpose:** Explicitly promote the latest safe projection; requires LITE_RUNTIME_PROMOTE=1

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/promote_termux_runtime.py promote`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/promote_termux_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:termux:promote`

## `lite:runtime:termux:validate`

**Purpose:** Validate the latest sanitized projection and candidate baseline

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/runtime/promote_termux_runtime.py validate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/runtime/promote_termux_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:runtime:termux:validate`

## `lite:test:docs`

Validate the MkDocs portal with producer-owned per-run scratch on desktop and mobile

**Producer work** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_test_c_docs)

## `lite:allure`

**Purpose:** Generate Allure-compatible results plus a bounded local HTML evidence index

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:validation:evidence`
- `{{.PYTHON}} scripts/dev/lite/validation_evidence.py html --validation-dir "{{.VALIDATION_DIR}}" --output allure-report`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/validation_evidence.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:validation:evidence

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:allure`

## `lite:api:check`

**Purpose:** Compatibility alias for the established Lite API check

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lite-api.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lite-api.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:api:check`

## `lite:backend:promotion:preflight`

**Purpose:** Run fail-closed read-only production admission for a verified backend-runtime artifact

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/backend_runtime_promotion.py preflight --database "{{.DATABASE}}" --current-sha "{{.CURRENT_SHA}}" --candidate-sha "{{.CANDIDATE_SHA}}" --artifact-sha256 "{{.ARTIFACT_SHA256}}" --target-device-id "{{.DEVICE_ID}}" --expected-device-id "{{.EXPECTED_DEVICE_ID}}" --staging-root "{{.STAGING_ROOT}}" --manifest "{{.MANIFEST}}" --output "{{.OUTPUT}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/backend_runtime_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:backend:promotion:preflight`

## `lite:backend:promotion:prepare`

**Purpose:** Prepare an immutable exact-SHA Android/Termux backend-runtime artifact; does not deploy or activate it

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/backend_runtime_promotion.py prepare --source-sha "{{.SOURCE_SHA}}" --output-dir "{{.OUTPUT_DIR}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/backend_runtime_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:backend:promotion:prepare`

## `lite:backend:promotion:qualify:android`

**Purpose:** Transfer an exact-SHA backend artifact to an inactive Android/Termux cache, qualify it in disposable state, and collect read-only admission evidence

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/run-backend-runtime-promotion-android-qualification.py --candidate-sha "{{.SOURCE_SHA}}" --device-id "{{.DEVICE_ID}}" --ssh-alias "{{.SSH_ALIAS}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/run-backend-runtime-promotion-android-qualification.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:backend:promotion:qualify:android`

## `lite:backend:promotion:qualify:isolate`

**Purpose:** Exercise backend promotion backup, restore, migration, auth and rollback in disposable state

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/backend_runtime_promotion.py qualify-isolated --artifact "{{.ARTIFACT}}" --manifest "{{.MANIFEST}}" --checksums "{{.CHECKSUMS}}" --workspace "{{.WORKSPACE}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/backend_runtime_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:backend:promotion:qualify:isolate`

## `lite:backend:promotion:reconcile`

**Purpose:** Reconcile incomplete backend promotion journals without repeating destructive operations

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/backend_runtime_promotion.py reconcile --state-root "{{.STATE_ROOT}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/backend_runtime_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:backend:promotion:reconcile`

## `lite:backend:promotion:verify`

**Purpose:** Verify backend-runtime artifact checksums, inventory, safe paths and migration contract

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/backend_runtime_promotion.py verify --artifact "{{.ARTIFACT}}" --manifest "{{.MANIFEST}}" --checksums "{{.CHECKSUMS}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/backend_runtime_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:backend:promotion:verify`

## `lite:bootstrap:check`

**Purpose:** Validate Lite bootstrap profile selection and dry-run behavior

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lite-bootstrap.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lite-bootstrap.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:bootstrap:check`

## `lite:browser:detect`

**Purpose:** Resolve and print the supported browser used by WSL2 development tasks

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `node scripts/dev/lite/resolve-browser.mjs --json`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/resolve-browser.mjs

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:browser:detect`

## `lite:check`

**Purpose:** Full local Lite gate including backend/frontend, Storybook, mocked browser, redaction, contracts, and strict docs

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `{{if eq (default "0" .POCKETLAB_LANE_RECEIPTS) "1"}}{{.PYTHON}} scripts/dev/lite/assurance_run.py full{{else}}bash scripts/dev/lite/run-gate.sh full{{end}}`

**Environment:** POCKETLAB_LANE_RECEIPTS

**Inputs:** scripts/dev/lite/assurance_run.py, scripts/dev/lite/run-gate.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:check`

## `lite:check:quick`

**Purpose:** Fast developer gate: compile, shell syntax, focused tests, contracts, PWA build, and cheap doc drift

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/run-gate.sh quick`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/run-gate.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:check:quick`

## `lite:check:release`

**Purpose:** Release qualification gate; requires an explicitly running live Lite stack

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/run-gate.sh release`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/run-gate.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:check:release`

## `lite:dev:assurance`

Discover assurance routes without executing them

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:advanced:regression`

Exercise disposable product security controls on the Dev-PC

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:completion`

Print Bash or Zsh task completion without installing it

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:contract:check`

Compare an exported proposal from stdin with current requirements

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:contract:describe`

Describe an explicit controller proposal or another lane boundary

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:diagnostics:regression`

Run bounded diagnostics fixtures without live service access

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:doctor`

Observe local prerequisites for one qualification lane

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:edge:matrix`

Distinguish defined routes from observed evidence

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:edge:preflight`

Explain local capacity and authority limits

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:edge:regression`

Exercise bounded edge evidence fixtures

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:experiments`

List reviewed disposable scenarios without dispatch

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:experiments:describe`

Describe a fixed scenario and optionally inspect its existing receipt

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:failures`

Show failures without retrying

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:help`

List registered lanes, requirements, effects and evidence

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:history`

Summarize a bounded window of existing controller manifests

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:invariants:regression`

Run bounded invariants fixtures without live service access

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:performance:compare`

Compare matched measurements without waiving gates

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:performance:reproduce`

Explain the existing owner route without dispatch

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:performance:summary`

Read a selected workload and original gates

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:plan`

Explain a local base-to-candidate change without executing tests

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:plan:check`

Check a canonical exported plan from stdin against the selected refs

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:readiness`

Read exact candidate obligations; optional --ci-run is one authenticated read-only GitHub observation

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:readiness:checklist`

Print the bounded next-safe-step readiness checklist

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:readiness:compare`

Compare two private digest-addressed readiness exports without waiving gates

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:readiness:explain`

Explain readiness evidence, ownership and fail-closed blockers

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:readiness:regression`

Run deterministic M10 readiness and continuous-qualification fixtures

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:receipts:regression`

Exercise exact lane ownership, checkout scopes and protected preflight with synthetic evidence

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:regression`

Run bounded offline console, planner, proposal and documentation fixtures

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:remote:doctor`

Show local prerequisites and unverified target roles

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:remote:plan`

Map registered scenarios to source and required evidence

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:remote:regression`

Exercise local remote qualification fixtures and ownership contracts

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:remote:report`

Interpret retained private receipts without dispatch

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:remote:status`

Read remote scope and cleanup gaps without connecting

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:reproduce`

Explain fixed investigation routes without dispatch

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:resilience:regression`

Run bounded resilience fixtures without live service access

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:results`

Inspect existing local evidence and retry health

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:results:compare`

Compare compatible pinned reports

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:security:coverage`

Inspect applicable controls and evidence gaps

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:security:findings`

Show native contributors and matched deltas

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:security:overview`

Review local tool history and measured cost

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:security:regression`

Exercise bounded security evidence fixtures

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:security:remediation`

Inspect private review proposals

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:security:sarif`

Project supported tracked static locations on stdout

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:status`

Read current source and retained controller evidence

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:trace`

Show one bounded receipt or browser attempt

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:assurance:trace:explain`

Explain absent or ambiguous receipt joins

[Scope, syntax and evidence](../../development/assurance/reference.md#commands)

## `lite:dev:backend`

**Purpose:** Start FastAPI directly for development

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/run-fastapi-dev.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/run-fastapi-dev.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:backend`

## `lite:dev:down`

**Purpose:** Stop the Lite development stack

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/down.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/down.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:down`

## `lite:dev:frontend`

**Purpose:** Start Vite on the configured development URL

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run dev -- --host 127.0.0.1`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:frontend`

## `lite:dev:frontend:mocked`

**Purpose:** Start Vite with deterministic Lite MSW scenarios

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run dev:mock`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:frontend:mocked`

## `lite:dev:logs`

**Purpose:** Tail Lite development stack logs

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/logs.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/logs.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:logs`

## `lite:dev:nats`

**Purpose:** Start the Lite NATS/JetStream development service

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/run-nats-dev.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/run-nats-dev.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:nats`

## `lite:dev:status`

**Purpose:** Show Lite development stack status

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/status.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/status.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:status`

## `lite:dev:up`

**Purpose:** Start the existing Lite NATS, FastAPI, worker, and Vite development stack

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/up.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/up.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:up`

## `lite:dev:worker`

**Purpose:** Start the Lite worker directly for development

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/run-worker-dev.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/run-worker-dev.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:dev:worker`

## `lite:har:inspect`

**Purpose:** Inspect a sanitized HAR for sync, duplicates, failures, and heavy first-paint requests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/har_tool.py inspect --input "{{.INPUT}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/har_tool.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:har:inspect`

## `lite:har:sanitize`

**Purpose:** Sanitize a Playwright HAR. Usage: task lite:har:sanitize INPUT=path.har OUTPUT=path.sanitized.har

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/har_tool.py sanitize --input "{{.INPUT}}" {{if .OUTPUT}}--output "{{.OUTPUT}}"{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/har_tool.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:har:sanitize`

## `lite:harness:bootstrap`

**Purpose:** Complete the one-use key-bound assurance bootstrap without printing the session token

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/harness.py bootstrap --principal-id "{{.PRINCIPAL_ID}}" --key-file "{{.KEY_FILE}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/harness.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:harness:bootstrap`

## `lite:harness:keygen`

**Purpose:** Create disposable 0600 Ed25519 qualification key material outside the repository

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/harness.py keygen --key-file "{{.KEY_FILE}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/harness.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:harness:keygen`

## `lite:harness:principal:create`

**Purpose:** Register public Ed25519 material with a server-owned profile

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/harness.py principal-create --principal-id "{{.PRINCIPAL_ID}}" --display-name "{{.DISPLAY_NAME}}" --key-file "{{.KEY_FILE}}" --profile "{{.PROFILE}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/harness.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:harness:principal:create`

## `lite:harness:profiles`

**Purpose:** Show the backend-owned synthetic harness capability profiles (DEV PC or supported Server Phone runtime)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `python3 scripts/dev/lite/task_runtime.py --dev-python "{{.PYTHON}}" python -- scripts/dev/lite/harness.py profiles`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/harness.py, scripts/dev/lite/task_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:harness:profiles`

## `lite:harness:recovery:authorize`

**Purpose:** Issue a one-use receipt for an offline main-database promotion; the token is written only to a private file

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/harness.py recovery-authorize --backup-id "{{.BACKUP_ID}}" --preview-id "{{.PREVIEW_ID}}" --target-schema "{{.TARGET_SCHEMA}}" --receipt-file "{{.RECEIPT_FILE}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/harness.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:harness:recovery:authorize`

## `lite:harness:session:start`

**Purpose:** Start a short-lived signed harness session

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/harness.py session-start --principal-id "{{.PRINCIPAL_ID}}" --profile "{{.PROFILE}}" --purpose "{{.PURPOSE}}" --key-file "{{.KEY_FILE}}" {{if .TARGET_DEVICE_ID}}--target-device-id "{{.TARGET_DEVICE_ID}}"{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/harness.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:harness:session:start`

## `lite:harness:status`

**Purpose:** Show bounded backend harness status over loopback (DEV PC or supported Server Phone runtime)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `python3 scripts/dev/lite/task_runtime.py --dev-python "{{.PYTHON}}" python -- scripts/dev/lite/harness.py status`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/harness.py, scripts/dev/lite/task_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:harness:status`

## `lite:harness:verify-off`

**Purpose:** Prove the normal runtime has no harness, destructive, Owner, or test-bypass authority (DEV PC or Server Phone)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `python3 scripts/dev/lite/task_runtime.py --dev-python "{{.PYTHON}}" python -- scripts/dev/lite/harness.py verify-off`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/harness.py, scripts/dev/lite/task_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:harness:verify-off`

## `lite:lifecycle:backend`

**Purpose:** Focused non-production trusted lifecycle contract and cryptographic fixtures

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/backend/test_lite_trusted_lifecycle.py`

**Environment:** None source-discovered

**Inputs:** tests/backend/test_lite_trusted_lifecycle.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:lifecycle:backend`

## `lite:lifecycle:mocked`

**Purpose:** Trusted Lifecycle mocked desktop/mobile and accessibility qualification (visual baselines require review)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `VITE_POCKETLAB_MOCKS=1 LITE_E2E_MODE=mocked npm exec playwright test tests/e2e/lite-trusted-lifecycle.spec.ts -- --project=mocked-desktop --project=mocked-mobile`

**Environment:** LITE_E2E_MODE

**Inputs:** tests/e2e/lite-trusted-lifecycle.spec.ts

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:lifecycle:mocked`

## `lite:lifecycle:qualification`

**Purpose:** Run authored lifecycle backend, component and mocked browser checks (qualification session only)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:lifecycle:backend`
- `task lite:lifecycle:t3-t5-package`
- `task lite:lifecycle:ui`
- `task lite:lifecycle:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:lifecycle:backend, lite:lifecycle:mocked, lite:lifecycle:t3-t5-package, lite:lifecycle:ui

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:lifecycle:qualification`

## `lite:lifecycle:regression`

**Purpose:** Run existing release, SQLite, restore and policy regressions in an isolated developer environment

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} {{if eq (default "0" .POCKETLAB_LANE_RECEIPTS) "1"}}scripts/dev/lite/assurance_run.py migration {{end}}-m pytest -q tests/backend/test_lite_native_release.py tests/backend/test_release_process_isolation.py tests/backend/test_lite_sqlite_migrations.py tests/backend/test_lite_database_restore_reconciliation.py tests/backend/test_lite_policy_opa_readiness.py`

**Environment:** POCKETLAB_LANE_RECEIPTS

**Inputs:** tests/backend/test_lite_database_restore_reconciliation.py, tests/backend/test_lite_native_release.py, tests/backend/test_lite_policy_opa_readiness.py, tests/backend/test_lite_sqlite_migrations.py, tests/backend/test_release_process_isolation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:lifecycle:regression`

## `lite:lifecycle:runtime:controller`

**Purpose:** Run the resumable exact-SHA coordinated-runtime qualification controller; mutable cutover remains owner-authorized

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/qualification_controller.py {{.QUALIFICATION_CONTROLLER_ARGS}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/qualification_controller.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:lifecycle:runtime:controller`

## `lite:lifecycle:runtime:preflight`

**Purpose:** Run the exact-SHA isolated live-owner identity and convergence preflight; cutover stays blocked without human Owner authority

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/run-coordinated-runtime-qualification.py {{if .CANDIDATE_SHA}}--candidate-sha "{{.CANDIDATE_SHA}}"{{end}} {{if .EVIDENCE_DIR}}--evidence-dir "{{.EVIDENCE_DIR}}"{{end}} {{if .NATS_SERVER_BIN}}--nats-server-bin "{{.NATS_SERVER_BIN}}"{{end}} {{if .CADDY_BIN}}--caddy-bin "{{.CADDY_BIN}}"{{end}} {{if .OPA_BIN}}--opa-bin "{{.OPA_BIN}}"{{end}} {{if .NPM_BIN}}--npm-bin "{{.NPM_BIN}}"{{end}}`

**Environment:** NATS_SERVER_BIN

**Inputs:** scripts/dev/lite/run-coordinated-runtime-qualification.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:lifecycle:runtime:preflight`

## `lite:lifecycle:t3-t5-package`

**Purpose:** Authenticated coordinated source and migration inventory fixtures (qualification only)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} {{if eq (default "0" .POCKETLAB_LANE_RECEIPTS) "1"}}scripts/dev/lite/assurance_run.py trust {{end}}-m pytest -q tests/backend/test_lite_coordinated_release_package.py tests/backend/test_lite_release_trusted_time.py tests/backend/test_lite_release_trusted_time_integration.py tests/backend/test_lite_lifecycle_candidate_review.py tests/backend/test_lite_lifecycle_policy_execution.py tests/backend/test_lite_lifecycle_release_execution.py tests/backend/test_lite_runtime_identity.py tests/backend/test_lite_runtime_reconciler.py tests/backend/test_lite_coordinated_runtime_promotion.py tests/backend/test_lite_backend_runtime_promotion.py`

**Environment:** POCKETLAB_LANE_RECEIPTS

**Inputs:** tests/backend/test_lite_backend_runtime_promotion.py, tests/backend/test_lite_coordinated_release_package.py, tests/backend/test_lite_coordinated_runtime_promotion.py, tests/backend/test_lite_lifecycle_candidate_review.py, tests/backend/test_lite_lifecycle_policy_execution.py, tests/backend/test_lite_lifecycle_release_execution.py, tests/backend/test_lite_release_trusted_time.py, tests/backend/test_lite_release_trusted_time_integration.py, tests/backend/test_lite_runtime_identity.py, tests/backend/test_lite_runtime_reconciler.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:lifecycle:t3-t5-package`

## `lite:lifecycle:ui`

**Purpose:** Focused Trusted Lifecycle frontend component qualification

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm exec vitest run src/lite/components/TrustedLifecyclePanel.test.jsx`

**Environment:** None source-discovered

**Inputs:** src/lite/components/TrustedLifecyclePanel.test.jsx

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:lifecycle:ui`

## `lite:photo-backup:agent`

**Purpose:** Run Photo Backup Android/Termux agent unit tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest tests/backend/test_lite_photo_backup_agent.py`

**Environment:** None source-discovered

**Inputs:** tests/backend/test_lite_photo_backup_agent.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:photo-backup:agent`

## `lite:photo-backup:backend`

**Purpose:** Run Photo Backup service and reliability backend tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest tests/backend/test_lite_photo_backup.py tests/backend/test_lite_photo_backup_reliability.py`

**Environment:** None source-discovered

**Inputs:** tests/backend/test_lite_photo_backup.py, tests/backend/test_lite_photo_backup_reliability.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:photo-backup:backend`

## `lite:photo-backup:candidate`

**Purpose:** Run exact-SHA Photo Backup P0/P1 qualification in a disposable DEV-PC worktree

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/run-photo-backup-candidate-qualification.py {{if .CANDIDATE_SHA}}--candidate-sha "{{.CANDIDATE_SHA}}"{{end}}`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/run-photo-backup-candidate-qualification.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:photo-backup:candidate`

## `lite:photo-backup:candidate:android-preflight`

**Purpose:** Capture a read-only, fail-closed Android qualification preflight; never starts candidate code

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/run-isolated-runtime-qualification.py --android-read-only --candidate-sha "{{.CANDIDATE_SHA}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/run-isolated-runtime-qualification.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:photo-backup:candidate:android-preflight`

## `lite:photo-backup:candidate:android:qualify`

**Purpose:** Run the explicitly authorized exact-SHA physical Android candidate qualification over run-owned SSH reverse forwards

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/run-isolated-runtime-qualification.py --android-qualify --candidate-sha "{{.CANDIDATE_SHA}}" {{if .NATS_SERVER_BIN}}--nats-server-bin "{{.NATS_SERVER_BIN}}"{{end}} {{if .OPA_BIN}}--opa-bin "{{.OPA_BIN}}"{{end}} {{if .EVIDENCE_DIR}}--evidence-dir "{{.EVIDENCE_DIR}}"{{end}}`

**Environment:** NATS_SERVER_BIN

**Inputs:** scripts/dev/lite/run-isolated-runtime-qualification.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:photo-backup:candidate:android:qualify`

## `lite:photo-backup:candidate:full`

**Purpose:** Run the full exact-SHA disposable API, worker, NATS/JetStream, node-agent, supervisor and HTTPS WebDAV qualification lane

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/run-photo-backup-candidate-qualification.py --full --candidate-sha "{{.CANDIDATE_SHA}}" {{if .NATS_SERVER_BIN}}--nats-server-bin "{{.NATS_SERVER_BIN}}"{{end}} {{if .OPA_BIN}}--opa-bin "{{.OPA_BIN}}"{{end}}`

**Environment:** NATS_SERVER_BIN

**Inputs:** scripts/dev/lite/run-photo-backup-candidate-qualification.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:photo-backup:candidate:full`

## `lite:photo-backup:mocked`

**Purpose:** Run mocked Photo Backup E2E workflows

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `VITE_POCKETLAB_MOCKS=1 LITE_E2E_MODE=mocked npx playwright test tests/e2e/lite-photo-backup.spec.ts`

**Environment:** LITE_E2E_MODE

**Inputs:** tests/e2e/lite-photo-backup.spec.ts

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:photo-backup:mocked`

## `lite:playwright:preflight`

Validate the external WSL2 browser and record path/version evidence

**Evidence refresh** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_playwright_c_preflight)

## `lite:qualification:start`

**Purpose:** Explicitly start the qualification profile; requires a provisioning token and remains separate from normal Lite startup

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/start-qualification.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/start-qualification.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:qualification:start`

## `lite:qualification:start:key-bound`

**Purpose:** Explicitly start qualification with operator-approved security-assurance public-key bootstrap; Server Phone DEV state is scrubbed first

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `python3 scripts/dev/lite/task_runtime.py shell -- scripts/dev/lite/start-qualification.sh --bootstrap-principal-id "{{.PRINCIPAL_ID}}" --bootstrap-public-key-file "{{.PUBLIC_KEY_FILE}}" --bootstrap-profile security-assurance-runner`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/start-qualification.sh, scripts/dev/lite/task_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:qualification:start:key-bound`

## `lite:qualification:start:key-bound:faults`

**Purpose:** Explicitly start key-bound qualification with fixed non-destructive service-fault controls; Server Phone DEV state is scrubbed first

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `python3 scripts/dev/lite/task_runtime.py shell -- scripts/dev/lite/start-qualification.sh --bootstrap-principal-id "{{.PRINCIPAL_ID}}" --bootstrap-public-key-file "{{.PUBLIC_KEY_FILE}}" --bootstrap-profile security-assurance-runner --enable-fault-control`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/start-qualification.sh, scripts/dev/lite/task_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:qualification:start:key-bound:faults`

## `lite:qualification:start:key-bound:fleet-role`

**Purpose:** Explicitly start qualification with one exact synthetic Secondary-device role-change target

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `python3 scripts/dev/lite/task_runtime.py shell -- scripts/dev/lite/start-qualification.sh --bootstrap-principal-id "{{.PRINCIPAL_ID}}" --bootstrap-public-key-file "{{.PUBLIC_KEY_FILE}}" --bootstrap-profile fleet-role-qualifier --target-device-id "{{.TARGET_DEVICE_ID}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/start-qualification.sh, scripts/dev/lite/task_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:qualification:start:key-bound:fleet-role`

## `lite:qualification:start:key-bound:recovery`

**Purpose:** Explicitly start qualification with a target-main/schema-bound recovery bootstrap

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `python3 scripts/dev/lite/task_runtime.py shell -- scripts/dev/lite/start-qualification.sh --bootstrap-principal-id "{{.PRINCIPAL_ID}}" --bootstrap-public-key-file "{{.PUBLIC_KEY_FILE}}" --bootstrap-profile recovery-qualifier --recovery-target-main-sha "{{.TARGET_MAIN_SHA}}" --recovery-target-schema "{{.TARGET_SCHEMA}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/start-qualification.sh, scripts/dev/lite/task_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:qualification:start:key-bound:recovery`

## `lite:qualification:start:key-bound:ui-performance`

**Purpose:** Explicitly start qualification with the operator-approved synthetic qualification-owner UI-performance bootstrap; destructive authority remains off

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `POCKETLAB_QUALIFICATION_OWNER=1 python3 scripts/dev/lite/task_runtime.py shell -- scripts/dev/lite/start-qualification.sh --bootstrap-principal-id "{{.PRINCIPAL_ID}}" --bootstrap-public-key-file "{{.PUBLIC_KEY_FILE}}" --bootstrap-profile qualification-owner`

**Environment:** POCKETLAB_QUALIFICATION_OWNER

**Inputs:** scripts/dev/lite/start-qualification.sh, scripts/dev/lite/task_runtime.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:qualification:start:key-bound:ui-performance`

## `lite:recovery:database:offline-promote`

**Purpose:** Stop the exact Pocket Lab runtime set and atomically promote one authenticated verified backup to target main

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/recover-main-database.py --receipt-file "{{.RECEIPT_FILE}}" --main-state-dir "{{.MAIN_STATE_DIR}}" --qualification-state-dir "{{.QUALIFICATION_STATE_DIR}}" --backup-root "{{.BACKUP_ROOT}}" --target-main-sha "{{.TARGET_MAIN_SHA}}" --target-schema "{{.TARGET_SCHEMA}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/recover-main-database.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:recovery:database:offline-promote`

## `lite:runtime:resilience:check`

**Purpose:** Validate Lite desired-state, Android boot recovery, PM2 idempotency, and PhotoPrism runtime-only reconciliation on the DEV PC

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lite-runtime-resilience.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lite-runtime-resilience.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:runtime:resilience:check`

## `lite:runtime:resilience:phone:check`

**Purpose:** Read-only Server Phone qualification of PM2, guardian, control-plane, remote-access, PRoot, and PhotoPrism runtime health

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lite-runtime-resilience-server-phone.sh --read-only`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lite-runtime-resilience-server-phone.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:runtime:resilience:phone:check`

## `lite:runtime:resilience:phone:faults`

**Purpose:** Run bounded Server Phone PM2/service recovery faults; requires POCKETLAB_RUNTIME_FAULTS=1

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lite-runtime-resilience-server-phone.sh --faults`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lite-runtime-resilience-server-phone.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:resilience:phone:faults`

## `lite:runtime:resilience:phone:post-reboot`

**Purpose:** Verify Lite runtime convergence after an operator-performed Android reboot

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lite-runtime-resilience-server-phone.sh --post-reboot`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lite-runtime-resilience-server-phone.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:resilience:phone:post-reboot`

## `lite:runtime:resilience:phone:remote-access-fault`

**Purpose:** Fault tailscaled only with declared out-of-band SSH; requires two explicit safety gates

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lite-runtime-resilience-server-phone.sh --remote-access-fault`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lite-runtime-resilience-server-phone.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:resilience:phone:remote-access-fault`

## `lite:runtime:stability:phone:faults`

**Purpose:** Qualify bounded PM2 crash-loop, graceful-stop, memory-ceiling, and stable recovery behavior; requires explicit guards

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lite-runtime-resilience-server-phone.sh --pm2-contract-faults`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lite-runtime-resilience-server-phone.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:runtime:stability:phone:faults`

## `lite:security:assurance:adversarial`

**Purpose:** Run the qualification-only fixed adversarial assurance suite

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py run adversarial`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:adversarial`

## `lite:security:assurance:check`

**Purpose:** Show the server-owned Runtime Security Assurance registry without starting a run

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} {{if eq (default "0" .POCKETLAB_LANE_RECEIPTS) "1"}}scripts/dev/lite/assurance_run.py registry{{else}}scripts/dev/lite/security_assurance.py check{{end}}`

**Environment:** POCKETLAB_LANE_RECEIPTS

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:security:assurance:check`

## `lite:security:assurance:compare`

**Purpose:** Read one normalized runtime security assurance baseline delta

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py compare "{{.RUN_ID}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:compare`

## `lite:security:assurance:deep`

**Purpose:** Run the explicit manual-only Deep runtime security assurance suite

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py run deep`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:deep`

## `lite:security:assurance:fault`

**Purpose:** Execute one registered non-destructive qualification service-fault control

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py fault "{{.FAULT_ID}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:fault`

## `lite:security:assurance:policy-sync`

**Purpose:** Queue the current repository Safety Rules through the qualification-only supervisor lifecycle

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py policy-sync --wait-seconds "{{.WAIT_SECONDS}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:policy-sync`

## `lite:security:assurance:preflight`

**Purpose:** Run fixed local admission checks for one registered assurance suite

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py preflight "{{.SUITE}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:preflight`

## `lite:security:assurance:qualify`

**Purpose:** Run the bounded key-bound qualification workflow with renewal, reattach, and cleanup

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py qualify --principal-id "{{.PRINCIPAL_ID}}" --key-file "{{.KEY_FILE}}" --sync-policy --policy-sync-wait-seconds "{{.POLICY_SYNC_WAIT_SECONDS}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:qualify`

## `lite:security:assurance:qualify:full`

**Purpose:** Run phone qualification plus the fixed DEV-PC Standard, Adversarial, and Deep 360-degree tool lanes

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py qualify --principal-id "{{.PRINCIPAL_ID}}" --key-file "{{.KEY_FILE}}" --sync-policy --policy-sync-wait-seconds "{{.POLICY_SYNC_WAIT_SECONDS}}" --full`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:qualify:full`

## `lite:security:assurance:report`

**Purpose:** Read one sanitized runtime security assurance report

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py report "{{.RUN_ID}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:report`

## `lite:security:assurance:report:check`

**Purpose:** Validate one published sanitized Security Assurance MkDocs report and its index link

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_report.py check --qualification-id "{{.QUALIFICATION_ID}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_report.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:security:assurance:report:check`

## `lite:security:assurance:report:generate`

**Purpose:** Validate and assemble the MkDocs report model for one completed sanitized qualification

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_report.py generate --qualification-id "{{.QUALIFICATION_ID}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_report.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:report:generate`

## `lite:security:assurance:report:publish`

**Purpose:** Atomically publish one completed sanitized Security Assurance qualification into MkDocs

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_report.py publish --qualification-id "{{.QUALIFICATION_ID}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_report.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:report:publish`

## `lite:security:assurance:reports:index`

**Purpose:** Deterministically rebuild the generated Security Assurance report index from sanitized companion JSON files

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_report.py index`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_report.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:reports:index`

## `lite:security:assurance:scenario`

**Purpose:** Run one registered scenario through the Standard assurance profile

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py scenario "{{.ID}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:scenario`

## `lite:security:assurance:smoke`

**Purpose:** Run the bounded Smoke runtime security assurance suite

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py run smoke`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:smoke`

## `lite:security:assurance:standard`

**Purpose:** Run the bounded Standard runtime security assurance suite

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance.py run standard`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:standard`

## `lite:security:assurance:tools:check`

**Purpose:** Check every registered assurance tool as READY, NOT_APPLICABLE, or FAILED

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_toolchain.py check`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_toolchain.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:security:assurance:tools:check`

## `lite:security:assurance:tools:install`

**Purpose:** Install or promote the fixed DEV-PC Runtime Security Assurance toolchain outside Git

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_toolchain.py install`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_toolchain.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:tools:install`

## `lite:security:assurance:tools:run`

**Purpose:** Run one fixed DEV-PC assurance tool lane for a registered suite

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_toolchain.py run "{{.SUITE}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_toolchain.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:tools:run`

## `lite:security:assurance:tunnel:check`

**Purpose:** Discover fixed Server Phone/Tailnet runtime facts through the managed SSH alias without printing address values

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_runtime_tunnel.py check`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_runtime_tunnel.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:security:assurance:tunnel:check`

## `lite:security:assurance:tunnel:hold`

**Purpose:** Hold the fixed DEV-PC Runtime Security Assurance SSH forwards using runtime-derived phone and Tailnet addresses

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/security_assurance_runtime_tunnel.py hold`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/security_assurance_runtime_tunnel.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:security:assurance:tunnel:hold`

## `lite:setup`

**Purpose:** Install only missing repository development dependencies without upgrading protected tools

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:setup`

## `lite:setup:check`

**Purpose:** Verify repository dependencies and protected development-tool versions

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-check.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-check.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:setup:check`

## `lite:setup:system`

**Purpose:** Explain optional system packages; never installs or invokes sudo silently

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-system.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-system.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:setup:system`

## `lite:system-health:candidate:android:qualify`

**Purpose:** Run the narrow exact-SHA System Health candidate against a run-owned Server Phone root

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/run-system-health-android-qualification.py --candidate-sha "{{.CANDIDATE_SHA}}" --base-sha "{{.BASE_SHA}}" {{if .NATS_SERVER_BIN}}--nats-server-bin "{{.NATS_SERVER_BIN}}"{{end}} {{if .EVIDENCE_DIR}}--evidence-dir "{{.EVIDENCE_DIR}}"{{end}}`

**Environment:** NATS_SERVER_BIN

**Inputs:** scripts/dev/lite/run-system-health-android-qualification.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:system-health:candidate:android:qualify`

## `lite:test:android`

**Purpose:** Run the existing Android/Termux smoke helper; requires explicit SSH/device configuration

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/android-termux-smoke.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/android-termux-smoke.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:android`

## `lite:test:app-governance`

**Purpose:** Run focused Universal App Platform governance backend and frontend source contracts

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `PYTHONPATH=tests:pocket-lab-final-structure/runtime PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONFAULTHANDLER=1 {{.PYTHON}} -m pytest -q tests/backend/test_lite_app_registry.py tests/backend/test_lite_app_governance.py tests/backend/test_lite_app_governance_integration.py tests/backend/test_lite_app_governance_continuations.py tests/backend/test_lite_app_governance_source_guards.py tests/backend/test_lite_policy_approvals_p3_1.py`
- `npm run test:unit -- src/lib/liteAppGovernance.test.js`

**Environment:** None source-discovered

**Inputs:** src/lib/liteAppGovernance.test.js, tests/backend/test_lite_app_governance.py, tests/backend/test_lite_app_governance_continuations.py, tests/backend/test_lite_app_governance_integration.py, tests/backend/test_lite_app_governance_source_guards.py, tests/backend/test_lite_app_registry.py, tests/backend/test_lite_policy_approvals_p3_1.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:app-governance`

## `lite:test:backend`

**Purpose:** Run the focused Lite backend API, Recovery, and Security suites

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare

**Aliases:** None

**Commands:**

- `PYTHONPATH=tests:pocket-lab-final-structure/runtime PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONFAULTHANDLER=1 {{.PYTHON}} {{if eq (default "0" .POCKETLAB_LANE_RECEIPTS) "1"}}scripts/dev/lite/assurance_run.py backend {{end}}-m pytest -q -p pytest_timeout --timeout=60 --timeout-method=thread tests/backend/test_lite_api.py tests/backend/test_lite_recovery.py tests/backend/test_lite_security.py tests/backend/test_lite_ux_maturity_contract.py`

**Environment:** POCKETLAB_LANE_RECEIPTS

**Inputs:** tests/backend/test_lite_api.py, tests/backend/test_lite_recovery.py, tests/backend/test_lite_security.py, tests/backend/test_lite_ux_maturity_contract.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:backend`

## `lite:test:contracts`

**Purpose:** Export and validate Lite OpenAPI, fixtures, frontend routes, reason codes, and compatibility

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/check-contracts.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/check-contracts.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:contracts`

## `lite:test:frontend`

**Purpose:** Run all frontend unit tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:frontend`

## `lite:test:redaction`

**Purpose:** Check generated docs, fixtures, HARs, traces, and validation evidence for forbidden secret material

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} {{if eq (default "0" .POCKETLAB_LANE_RECEIPTS) "1"}}scripts/dev/lite/assurance_run.py negative{{else}}scripts/dev/lite/redaction_check.py --paths contracts/generated src/test/fixtures/generated docs/generated "{{.VALIDATION_DIR}}"{{end}}`

**Environment:** POCKETLAB_LANE_RECEIPTS

**Inputs:** src/test/fixtures/generated

**Outputs:** contracts/generated, docs/generated

**Generated artifacts:** contracts/generated, docs/generated

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:test:redaction`

## `lite:test:runtime`

**Purpose:** Run non-destructive Lite runtime and prepared-projection contract tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTHONPATH=tests:pocket-lab-final-structure/runtime PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} {{if eq (default "0" .POCKETLAB_LANE_RECEIPTS) "1"}}scripts/dev/lite/assurance_run.py events {{end}}-m pytest -q tests/backend/test_lite_fastapi_runtime_diagnostics.py tests/backend/test_lite_projection_semantic_hardening.py tests/backend/test_nats_required.py`

**Environment:** POCKETLAB_LANE_RECEIPTS

**Inputs:** tests/backend/test_lite_fastapi_runtime_diagnostics.py, tests/backend/test_lite_projection_semantic_hardening.py, tests/backend/test_nats_required.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:runtime`

## `lite:test:ux:maturity`

**Purpose:** Run the repository-owned Pocket Lab Lite UX maturity contract and mocked cross-tab qualification

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:ux:maturity`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/backend/test_lite_ux_maturity_contract.py`

**Environment:** None source-discovered

**Inputs:** tests/backend/test_lite_ux_maturity_contract.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:ux:maturity`

## `lite:ui:home:flow:a11y`

**Purpose:** WCAG 2.2 AA behavioral focus and contrast qualification in Home panels

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:home:flow:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:home:flow:a11y`

## `lite:ui:home:flow:mocked`

**Purpose:** Real native scroll geometry and theme/focus regression on mocked desktop/mobile

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:home:flow:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:home:flow:mocked`

## `lite:ui:home:flow:perf`

**Purpose:** Reuse PR 588 and 589 performance contract and baseline attribution

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:home:premium:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:home:flow:perf`

## `lite:ui:home:flow:unit`

**Purpose:** Authoritative shared Home navigation and workflow state unit regressions

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:home:flow:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:home:flow:unit`

## `lite:ui:home:flow:visual:candidates`

**Purpose:** Explicitly gated visual candidate review; never auto-promote PNG baselines

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:home:flow:visual:candidates`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:home:flow:visual:candidates`

## `lite:ui:identity:azure:a11y`

**Purpose:** Exercise Azure Identity accessibility scenarios

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:identity:azure:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:identity:azure:a11y`

## `lite:ui:identity:azure:geometry`

**Purpose:** Exercise desktop movement resizing reset and mobile sheet fallback

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:identity:azure:geometry`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:identity:azure:geometry`

## `lite:ui:identity:azure:mocked`

**Purpose:** Exercise mocked Personal Enterprise and protected Identity flows

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:identity:azure:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:identity:azure:mocked`

## `lite:ui:identity:azure:perf`

**Purpose:** Collect Identity interaction samples without modifying the 60 FPS gate

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:identity:azure:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:identity:azure:perf`

## `lite:ui:identity:azure:qualification`

**Purpose:** Run post-implementation qualification after baseline approval (not an implementation step)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:identity:azure:qualification`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:identity:azure:qualification`

## `lite:ui:identity:azure:unit`

**Purpose:** Exercise source-level identity projection, Manage and shared desktop geometry

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:identity:azure:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:identity:azure:unit`

## `lite:ui:identity:azure:visual`

**Purpose:** Capture and review unapproved Identity screenshot references with explicit authorization

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:identity:azure:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:identity:azure:visual`

## `lite:ui:p4:android`

**Purpose:** Run existing physical Android/CDP qualification with external preflight

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:perf:android-cdp`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:p4:android`

## `lite:ui:p4:full-mocked`

**Purpose:** No canonical description declared.

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:ui:p4:mocked`
- `npm run test:mock-regression`
- `npm run test:perf:mocked`
- `npm run build:budget`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:p4:full-mocked`

## `lite:ui:p4:live`

**Purpose:** Run existing read-only live UI and performance qualification after authorization

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:e2e:live`
- `npm run test:perf:live`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:p4:live`

## `lite:ui:p4:mocked`

**Purpose:** No canonical description declared.

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:ui:p4:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:p4:mocked`

## `lite:ui:p4:unit`

**Purpose:** No canonical description declared.

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test -- src/lite/LiteDesignSystemP0.test.jsx src/lite/components/LiteNextSteps.test.jsx src/lite/components/LiteEvidenceGuide.test.jsx src/lite/components/LiteQuickNavigate.test.jsx`

**Environment:** None source-discovered

**Inputs:** src/lite/LiteDesignSystemP0.test.jsx, src/lite/components/LiteEvidenceGuide.test.jsx, src/lite/components/LiteNextSteps.test.jsx, src/lite/components/LiteQuickNavigate.test.jsx

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:p4:unit`

## `lite:ui:p4:visual-review`

**Purpose:** Compare committed P4 visual contracts against manually approved reference snapshots

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm exec playwright test tests/e2e/lite-p4-visual-contract.spec.ts -- --project=mocked-desktop --project=mocked-mobile`

**Environment:** None source-discovered

**Inputs:** tests/e2e/lite-p4-visual-contract.spec.ts

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:p4:visual-review`

## `lite:ui:perf:android:baseline`

**Purpose:** Run repeated exact-SHA physical Android qualification with contemporaneous platform controls and normalized attribution

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:perf:android-baseline`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:perf:android:baseline`

## `lite:ui:perf:android:baseline:analyze`

**Purpose:** Re-analyze existing repeated Android baseline evidence without touching the Server Phone

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run analyze:perf:android-baseline`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:perf:android:baseline:analyze`

## `lite:ui:perf:android:baseline:check`

**Purpose:** Fail when normalized repeated Android evidence shows material app incremental cost

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run check:perf:android-baseline`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:ui:perf:android:baseline:check`

## `lite:ui:perf:qualified`

**Purpose:** Run renewable synthetic qualification-owner UI performance with bounded between-interaction session/bridge rotation

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `LITE_BASE_URL="{{if eq .MODE "live"}}http://127.0.0.1:18444{{else}}{{.LITE_BASE_URL}}{{end}}" {{.PYTHON}} scripts/dev/lite/run-ui-performance-qualified.py --mode "{{.MODE}}" --principal-id "{{.PRINCIPAL_ID}}" --key-file "{{.KEY_FILE}}" --ttl-seconds "{{.TTL_SECONDS}}"`

**Environment:** LITE_BASE_URL

**Inputs:** scripts/dev/lite/run-ui-performance-qualified.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:perf:qualified`

## `lite:ui:personal-history:backend`

**Purpose:** Validate durable per-human reviewed revision, source projection and authenticated routes

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/backend/test_lite_home_activity_cursor.py tests/backend/test_lite_phase3c_system_aggregates.py`

**Environment:** None source-discovered

**Inputs:** tests/backend/test_lite_home_activity_cursor.py, tests/backend/test_lite_phase3c_system_aggregates.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:personal-history:backend`

## `lite:ui:protected-confirmation:unit`

**Purpose:** Validate reusable form error and protected confirmation contracts

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test -- src/lite/components/LiteSafeForms.test.jsx src/lite/homeActivityEvidence.test.js`

**Environment:** None source-discovered

**Inputs:** src/lite/components/LiteSafeForms.test.jsx, src/lite/homeActivityEvidence.test.js

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:protected-confirmation:unit`

## `lite:ui:shared-home-apps:registry`

**Purpose:** Run canonical UAP registry and contract tests against integrated main foundation

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/backend/test_lite_app_registry.py`

**Environment:** None source-discovered

**Inputs:** tests/backend/test_lite_app_registry.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:shared-home-apps:registry`

## `lite:ui:shared-home-apps:unit`

**Purpose:** No canonical description declared.

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test -- src/lite/components/LiteSafeForms.test.jsx src/lite/homeAttentionPriority.test.js src/lite/homeActivityEvidence.test.js src/lite/catalog/catalogPresentation.test.js`

**Environment:** None source-discovered

**Inputs:** src/lite/catalog/catalogPresentation.test.js, src/lite/components/LiteSafeForms.test.jsx, src/lite/homeActivityEvidence.test.js, src/lite/homeAttentionPriority.test.js

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:ui:shared-home-apps:unit`

## `lite:validation:check`

**Purpose:** Verify validation evidence is sanitized and contains no unrecorded PASS claims

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/redaction_check.py --paths "{{.VALIDATION_DIR}}" allure-results allure-report`
- `{{.PYTHON}} -c "import json,pathlib; p=pathlib.Path(\"{{.VALIDATION_DIR}}/readiness-matrix.json\"); d=json.loads(p.read_text()); assert d[\"status\"] in {\"passed\",\"failed\",\"not_run\"}; print(\"PASS validation evidence index is coherent\")"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/redaction_check.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:validation:check`

## `lite:validation:evidence`

**Purpose:** Generate Allure-compatible results, validation manifest, readiness matrix, and artifact index

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/validation_evidence.py allure --validation-dir "{{.VALIDATION_DIR}}" --output allure-results`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/validation_evidence.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:validation:evidence`

## `lite:validation:record`

**Purpose:** Record one bounded validation command. Usage: task lite:validation:record NAME=gate COMMAND="command args"

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/validation_evidence.py run --name "{{.NAME}}" --validation-dir "{{.VALIDATION_DIR}}" -- bash -lc "{{.COMMAND}}"`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/validation_evidence.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:validation:record`

## `lite:a11y:check`

**Purpose:** Run the existing mocked accessibility gate

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:test:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:test:a11y

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:a11y:check`

## `lite:api:breaking-changes`

**Purpose:** Check the current OpenAPI contract against an explicitly promoted baseline

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/test/parity/run_oasdiff.sh`

**Environment:** None source-discovered

**Inputs:** scripts/test/parity/run_oasdiff.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:api:breaking-changes`

## `lite:api:read-latency`

**Purpose:** Capture bounded cold and warm read latency evidence from the configured loopback API

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/test/parity/probe_read_latency.py --base-url "{{.LITE_PARITY_API_URL}}" --output "{{.VALIDATION_DIR}}/parity/read-latency.json" --samples 3 --timeout 30`

**Environment:** LITE_PARITY_API_URL

**Inputs:** scripts/test/parity/probe_read_latency.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:api:read-latency`

## `lite:api:schemathesis`

**Purpose:** Run bounded read-only Schemathesis checks against safe Recovery GET endpoints

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `LITE_API_DIRECT_URL="{{.LITE_PARITY_API_URL}}" LITE_PARITY_OPENAPI_URL="{{.LITE_PARITY_API_URL}}/openapi.json" bash scripts/test/parity/run_schemathesis.sh`

**Environment:** LITE_API_DIRECT_URL, LITE_PARITY_API_URL, LITE_PARITY_OPENAPI_URL

**Inputs:** scripts/test/parity/run_schemathesis.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:api:schemathesis`

## `lite:api:schemathesis:discovery`

**Purpose:** Record broad read-only API/OpenAPI conformance findings without gating parity

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `LITE_API_DIRECT_URL="{{.LITE_PARITY_API_URL}}" LITE_PARITY_OPENAPI_URL="{{.LITE_PARITY_API_URL}}/openapi.json" bash scripts/test/parity/run_schemathesis_discovery.sh`

**Environment:** LITE_API_DIRECT_URL, LITE_PARITY_API_URL, LITE_PARITY_OPENAPI_URL

**Inputs:** scripts/test/parity/run_schemathesis_discovery.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:api:schemathesis:discovery`

## `lite:docs:parity:check`

**Purpose:** Check deterministic generated parity documentation and MkDocs navigation linkage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/parity/generate_parity.py check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/parity/test_contract_generation.py -k generated_documentation`

**Environment:** None source-discovered

**Inputs:** scripts/docs/parity/generate_parity.py, tests/parity/test_contract_generation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:parity:check`

## `lite:docs:parity:generate`

**Purpose:** Generate the complete Development parity portfolio and Production readiness page

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/parity/generate_parity.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/parity/generate_parity.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:parity:generate`

## `lite:docs:parity:local`

**Purpose:** Render the latest sanitized local runtime comparison without promoting it

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `.venv/bin/python scripts/docs/parity/render_local_runtime_comparison.py generate`

**Environment:** None source-discovered

**Inputs:** .venv/bin/python, scripts/docs/parity/render_local_runtime_comparison.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:docs:parity:local`

## `lite:docs:parity:local:check`

**Purpose:** Check the latest local runtime comparison report against current local evidence

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `.venv/bin/python scripts/docs/parity/render_local_runtime_comparison.py check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/parity/test_local_runtime_report.py`
- `node --test tests/dev/runtime-evidence-sanitizer.test.mjs`

**Environment:** None source-discovered

**Inputs:** .venv/bin/python, scripts/docs/parity/render_local_runtime_comparison.py, tests/dev/runtime-evidence-sanitizer.test.mjs, tests/parity/test_local_runtime_report.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:docs:parity:local:check`

## `lite:evidence:parity:check`

**Purpose:** Validate parity evidence schemas, bounds, linkage, and redaction

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/test/parity/parity_evidence.py check`

**Environment:** None source-discovered

**Inputs:** scripts/test/parity/parity_evidence.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:evidence:parity:check`

## `lite:evidence:parity:generate`

**Purpose:** Generate sanitized unvalidated evidence templates without fabricating PASS results

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/test/parity/parity_evidence.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/test/parity/parity_evidence.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:evidence:parity:generate`

## `lite:evidence:runtime:check`

**Purpose:** Validate the committed sanitized runtime verification baseline

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/test/parity/promote_runtime_verification.py check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/parity/test_runtime_verification_promotion.py`

**Environment:** None source-discovered

**Inputs:** scripts/test/parity/promote_runtime_verification.py, tests/parity/test_runtime_verification_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:evidence:runtime:check`

## `lite:evidence:runtime:preflight`

**Purpose:** Fail-closed release, Git, and live-evidence checks before runtime promotion

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/test/parity/preflight_runtime_promotion.py --release-tag "{{.LITE_PARITY_RELEASE_TAG}}"`

**Environment:** LITE_PARITY_RELEASE_TAG

**Inputs:** scripts/test/parity/preflight_runtime_promotion.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:evidence:runtime:preflight`

## `lite:evidence:runtime:promote`

**Purpose:** Explicitly promote sanitized all-tab semantic evidence, including truthful drift, for a tagged release

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:evidence:runtime:preflight`
- `{{.PYTHON}} scripts/test/parity/promote_runtime_verification.py promote --release-tag "{{.LITE_PARITY_RELEASE_TAG}}"`
- `task lite:docs:health:generate`
- `{{.PYTHON}} scripts/docs/parity/generate_parity.py generate`

**Environment:** LITE_PARITY_RELEASE_TAG

**Inputs:** scripts/docs/parity/generate_parity.py, scripts/test/parity/promote_runtime_verification.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=True

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** lite:docs:health:generate, lite:evidence:runtime:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:evidence:runtime:promote`

## `lite:parity:api`

**Purpose:** Verify Recovery API contracts, pagination, property-test guardrails, and safe GET filters

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/parity/test_guardrails.py tests/parity/test_api_contract_fences.py`

**Environment:** None source-discovered

**Inputs:** tests/parity/test_api_contract_fences.py, tests/parity/test_guardrails.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:api`

## `lite:parity:backend`

**Purpose:** Verify Recovery backend authority to allowlisted API projection parity

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/parity/test_backup_recovery_parity.py tests/backend/test_lite_recovery.py`

**Environment:** None source-discovered

**Inputs:** tests/backend/test_lite_recovery.py, tests/parity/test_backup_recovery_parity.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:backend`

## `lite:parity:check`

**Purpose:** Aggregate deterministic Backend-to-Frontend parity readiness gate; live phone checks remain separate

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:parity:tools:check`
- `task lite:parity:model:check`
- `task lite:parity:contracts:check`
- `task lite:parity:fixtures:check`
- `task lite:parity:backend`
- `task lite:parity:api`
- `task lite:parity:selectors`
- `task lite:parity:storybook`
- `task lite:parity:playwright:mocked`
- `task lite:a11y:check`
- `task lite:visual:check`
- `task lite:evidence:parity:generate`
- `task lite:evidence:parity:check`
- `task lite:evidence:runtime:check`
- `task lite:docs:parity:check`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:a11y:check, lite:docs:parity:check, lite:evidence:parity:check, lite:evidence:parity:generate, lite:evidence:runtime:check, lite:parity:api, lite:parity:backend, lite:parity:contracts:check, lite:parity:fixtures:check, lite:parity:model:check, lite:parity:playwright:mocked, lite:parity:selectors, lite:parity:storybook, lite:parity:tools:check, lite:visual:check

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:parity:check`

## `lite:parity:contracts:check`

**Purpose:** Validate parity schemas, fingerprints, linkage, redaction, and contract drift

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/parity/generate_parity.py check`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/parity/test_contract_generation.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/parity/generate_parity.py, tests/parity/test_contract_generation.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:parity:contracts:check`

## `lite:parity:contracts:generate`

**Purpose:** Generate canonical seven-tab parity contracts from one repository-owned model

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/parity/generate_parity.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/parity/generate_parity.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:contracts:generate`

## `lite:parity:fixtures:check`

**Purpose:** Check generated fixtures plus real all-tab selector/presentation linkage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/parity/generate_parity.py check`
- `node scripts/test/parity/check_recovery_selector.mjs`
- `node scripts/test/parity/check_domain_selectors.mjs`
- `npm run test:parity:selectors`

**Environment:** None source-discovered

**Inputs:** scripts/docs/parity/generate_parity.py, scripts/test/parity/check_domain_selectors.mjs, scripts/test/parity/check_recovery_selector.mjs

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:parity:fixtures:check`

## `lite:parity:fixtures:generate`

**Purpose:** Preserve deterministic Recovery fixtures and generate the all-tab semantic scenario registries

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/parity/generate_parity.py generate`

**Environment:** None source-discovered

**Inputs:** scripts/docs/parity/generate_parity.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:fixtures:generate`

## `lite:parity:model:check`

**Purpose:** Validate the canonical seven-tab parity model, comparators, runtime scenarios, and bounded pairwise catalog

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/parity/generate_parity.py fingerprint`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/parity/test_intelligent_runtime_parity.py -k model`

**Environment:** None source-discovered

**Inputs:** scripts/docs/parity/generate_parity.py, tests/parity/test_intelligent_runtime_parity.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:parity:model:check`

## `lite:parity:playwright:live`

**Purpose:** Run existing live read-only browser verification against the configured Lite origin

**Audience:** developer

**Dependencies:** lite:playwright:preflight

**Aliases:** None

**Commands:**

- `LITE_E2E_LIVE=1 LITE_E2E_MODE=live npx playwright test tests/e2e/lite-live.spec.ts --project=live-desktop --project=live-mobile`

**Environment:** LITE_E2E_LIVE, LITE_E2E_MODE

**Inputs:** tests/e2e/lite-live.spec.ts

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:playwright:live`

## `lite:parity:playwright:mocked`

**Purpose:** Run deterministic mocked semantic parity in desktop and mobile Chromium

**Audience:** developer

**Dependencies:** lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:e2e:parity`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:playwright:mocked`

## `lite:parity:runtime:capture`

**Purpose:** Capture bounded sanitized backend observations for all seven Lite tabs

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/test/parity/capture_runtime_parity.py --kind backend --base-url "{{.LITE_PARITY_API_URL}}" --release-tag "{{.LITE_PARITY_RELEASE_TAG}}"`

**Environment:** LITE_PARITY_API_URL, LITE_PARITY_RELEASE_TAG

**Inputs:** scripts/test/parity/capture_runtime_parity.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=True; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:runtime:capture`

## `lite:parity:runtime:compare`

**Purpose:** Compare backend, Termux, live desktop, and live mobile observations semantically without changing app behavior

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/test/parity/compare_runtime_parity.py`

**Environment:** None source-discovered

**Inputs:** scripts/test/parity/compare_runtime_parity.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:runtime:compare`

## `lite:parity:selectors`

**Purpose:** Verify repository-derived all-tab selector and direct-render presentation contracts

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `node scripts/test/parity/check_recovery_selector.mjs`
- `node scripts/test/parity/check_domain_selectors.mjs`
- `npm run test:parity:selectors`

**Environment:** None source-discovered

**Inputs:** scripts/test/parity/check_domain_selectors.mjs, scripts/test/parity/check_recovery_selector.mjs

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:selectors`

## `lite:parity:storybook`

**Purpose:** Build Storybook and verify repository-linked parity story coverage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run build-storybook`
- `test -f storybook-static/index.html`

**Environment:** None source-discovered

**Inputs:** storybook-static/index.html

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:storybook`

## `lite:parity:termux`

**Purpose:** Capture bounded sanitized all-tab observations through the managed read-only Termux SSH loopback

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/test/parity/capture_runtime_parity.py --kind termux --ssh-alias "{{.POCKETLAB_TERMUX_SSH_ALIAS}}" --base-url "{{.LITE_PARITY_TERMUX_API_URL}}" --release-tag "{{.LITE_PARITY_RELEASE_TAG}}"`

**Environment:** LITE_PARITY_RELEASE_TAG, LITE_PARITY_TERMUX_API_URL, POCKETLAB_TERMUX_SSH_ALIAS

**Inputs:** scripts/test/parity/capture_runtime_parity.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=True; promotes evidence=False

**Runtime:** requires Termux=True; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:parity:termux`

## `lite:parity:tools:check`

**Purpose:** Verify locally pinned parity tools without changing the host

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `bash scripts/dev/lite/setup-parity-tools.sh --check`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/setup-parity-tools.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:parity:tools:check`

## `lite:performance:edge`

**Purpose:** Run one-VU bounded read-only parity checks for edge hardware

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PARITY_TOOLS}}/k6 run performance/parity/edge-readonly.js`

**Environment:** None source-discovered

**Inputs:** performance/parity/edge-readonly.js

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:performance:edge`

## `lite:performance:wsl`

**Purpose:** Run three-VU bounded read-only parity checks from WSL2

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PARITY_TOOLS}}/k6 run performance/parity/wsl-readonly.js`

**Environment:** None source-discovered

**Inputs:** performance/parity/wsl-readonly.js

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:performance:wsl`

## `lite:visual:check`

**Purpose:** Run the existing mocked visual-regression gate

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `task lite:test:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:test:visual

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:visual:check`

## `lite:readme:capture:mocked`

**Purpose:** Explicit future opt-in mocked UI capture, not a live production screenshot

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `VITE_POCKETLAB_MOCKS=1 LITE_E2E_MODE=mocked POCKETLAB_README_CAPTURE=1 npx playwright test tests/e2e/lite-readme-capture.spec.ts --project=mocked-desktop`

**Environment:** LITE_E2E_MODE, POCKETLAB_README_CAPTURE

**Inputs:** tests/e2e/lite-readme-capture.spec.ts

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:readme:capture:mocked`

## `lite:readme:check`

**Purpose:** Check README links, capability inventory, asset safety, and mocked screenshot provenance

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/docs/check_readme.py`
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {{.PYTHON}} -m pytest -q tests/docs/test_readme_contract.py`

**Environment:** None source-discovered

**Inputs:** scripts/docs/check_readme.py, tests/docs/test_readme_contract.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:readme:check`

## `lite:readme:visual`

**Purpose:** Later SVG viewport qualification at 320–1920 pixels (not GitHub-render qualification)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `VITE_POCKETLAB_MOCKS=1 LITE_E2E_MODE=mocked npx playwright test tests/docs/readme-responsive.spec.ts --project=mocked-desktop`

**Environment:** LITE_E2E_MODE

**Inputs:** tests/docs/readme-responsive.spec.ts

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=True; safe local=True; class=heavy-dev

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:readme:visual`

## `lite:release:artifact-check`

**Purpose:** Validate an existing dist.zip, checksums.txt, and optional Lite release manifest

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `{{.PYTHON}} scripts/dev/lite/release_artifact_check.py --root .`

**Environment:** None source-discovered

**Inputs:** scripts/dev/lite/release_artifact_check.py

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:release:artifact-check`

## `lite:release:dry-run`

Build dist.zip and validate the Lite release manifest/checksum without publishing

**Producer work** · [Options, prerequisites and evidence](../../development/storage/adjacent.md#task-lite_c_release_c_dry-run)

## `lite:storybook`

**Purpose:** Start Lite Storybook with deterministic MSW fixtures

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run storybook -- --host 127.0.0.1`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:storybook`

## `lite:storybook:build`

**Purpose:** Build the Lite Storybook static site

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run build-storybook`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** not-a-validation-task

**Example:** `task lite:storybook:build`

## `lite:storybook:screenshots`

**Purpose:** Capture canonical Lite Storybook screenshots with the verified browser resolver

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `node scripts/docs/lite/capture-storybook.mjs`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/capture-storybook.mjs

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** not-a-validation-task

**Example:** `task lite:storybook:screenshots`

## `lite:test:a11y`

**Purpose:** Run Playwright Axe checks for every Lite tab at mobile and desktop widths

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:a11y`

## `lite:test:apps:azure:a11y`

**Purpose:** Run Azure Apps Light/Dark, Axe and keyboard checks

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:azure:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:azure:a11y`

## `lite:test:apps:azure:geometry`

**Purpose:** Run Apps and Devices shared desktop Manage movement/regression checks

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:azure:geometry`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:azure:geometry`

## `lite:test:apps:azure:mocked`

**Purpose:** Run Azure Apps mocks, lifecycle, responsive and desktop panel interactions

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:azure:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:azure:mocked`

## `lite:test:apps:azure:perf`

**Purpose:** Run supplemental interaction samples with PR 588 thresholds unchanged

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:azure:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:azure:perf`

## `lite:test:apps:azure:qualification`

**Purpose:** Run Azure Apps source and browser qualification; visual separately gated

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:azure:qualification`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:azure:qualification`

## `lite:test:apps:azure:unit`

**Purpose:** Run Azure Apps catalog and shared geometry unit checks

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:apps:azure:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:azure:unit`

## `lite:test:apps:azure:visual`

**Purpose:** Compare Azure Apps visuals after owner-approved baseline capture

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:azure:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:azure:visual`

## `lite:test:apps:final:a11y`

**Purpose:** Axe, focus, disclosure and tab semantics

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:final:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:a11y`

## `lite:test:apps:final:android`

**Purpose:** Run the Apps-only physical Android candidate qualification without the seven-screen matrix

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:perf:android:apps`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:android`

## `lite:test:apps:final:android:baseline`

**Purpose:** Run scoped Apps-only Android baseline attribution with PR588/PR589 thresholds unchanged

**Audience:** developer/operator

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:perf:android:apps:baseline`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:android:baseline`

## `lite:test:apps:final:geometry`

**Purpose:** Reused desktop panel and opt-in mobile sheet interaction contract

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:final:geometry`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:geometry`

## `lite:test:apps:final:mocked`

**Purpose:** Mocked Daylight Black System and responsive Apps interactions

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:final:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:mocked`

## `lite:test:apps:final:performance`

**Purpose:** Preserve existing PR588/PR589 performance gates and sample Apps interactions

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:final:performance`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:performance`

## `lite:test:apps:final:qualification`

**Purpose:** Deferred all-scope Apps final-polish qualification (visual references need owner approval)

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:final:qualification`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:qualification`

## `lite:test:apps:final:storybook`

**Purpose:** Build Apps final-polish Storybook states

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:apps:final:storybook`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:storybook`

## `lite:test:apps:final:unit`

**Purpose:** Test Apps description, shared sheet snaps and existing geometry

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:apps:final:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:unit`

## `lite:test:apps:final:visual`

**Purpose:** Capture and compare new baselines only after explicit owner review

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:final:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:final:visual`

## `lite:test:apps:premium:a11y`

**Purpose:** Run Apps P0/P1 premium accessibility and Axe coverage

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:a11y`

## `lite:test:apps:premium:devices-regression`

**Purpose:** Run Apps P0/P1 premium shared Apps/Devices geometry regression coverage

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:devices-regression`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:devices-regression`

## `lite:test:apps:premium:geometry`

**Purpose:** Run Apps P0/P1 premium desktop geometry coverage

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:geometry`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:geometry`

## `lite:test:apps:premium:mocked`

**Purpose:** Run Apps P0/P1 premium mocked desktop/mobile coverage

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:mocked`

## `lite:test:apps:premium:performance`

**Purpose:** Run Apps P0/P1 premium performance samples with existing budgets

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:performance`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:performance`

## `lite:test:apps:premium:storybook`

**Purpose:** Build and exercise Apps P0/P1 premium Storybook coverage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:storybook`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:storybook`

## `lite:test:apps:premium:theme`

**Purpose:** Run Apps P0/P1 premium Daylight/Black/System theme coverage

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:theme`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:theme`

## `lite:test:apps:premium:unit`

**Purpose:** Run Apps P0/P1 premium unit and selector coverage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:unit`

## `lite:test:apps:premium:visual`

**Purpose:** Compare Apps P0/P1 premium visuals against accepted baselines

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:apps:premium:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:apps:premium:visual`

## `lite:test:azure:a11y`

**Purpose:** Run Azure WCAG AA, text scaling and mobile regression

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:azure:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:a11y`

## `lite:test:azure:home`

**Purpose:** Run Azure Home state, activity and Details component tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:home`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:home`

## `lite:test:azure:home:premium:mocked`

**Purpose:** Home light/dark/system panels, keyboard, desktop geometry, mobile, responsive, Axe mocked coverage

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:azure:home:premium:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:home:premium:mocked`

## `lite:test:azure:home:premium:perf`

**Purpose:** Capture premium Home interactions with PR 588 budgets unchanged

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:azure:home:premium:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:home:premium:perf`

## `lite:test:azure:home:premium:unit`

**Purpose:** Authored Home navigation, activity presentation and shared geometry unit contracts

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:home:premium:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:home:premium:unit`

## `lite:test:azure:home:premium:visual`

**Purpose:** Compare Home panel screenshots only after owner review/approval of new baselines

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:azure:home:premium:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:home:premium:visual`

## `lite:test:azure:mocked`

**Purpose:** Run Azure responsive browser interaction and theme regression

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:azure:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:mocked`

## `lite:test:azure:perf`

**Purpose:** Measure Azure theme and Home Details with existing PR 588 thresholds

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:azure:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:perf`

## `lite:test:azure:qualification`

**Purpose:** Run full Azure qualification only after visual baselines are owner-approved

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:azure:qualification`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:qualification`

## `lite:test:azure:storybook`

**Purpose:** Build existing Lite Storybook with Azure appearance stories

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:storybook`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:storybook`

## `lite:test:azure:unit`

**Purpose:** Run Azure Horizon appearance and shared portal unit coverage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:azure:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:unit`

## `lite:test:azure:visual`

**Purpose:** Compare Azure appearance scenarios only after manual baseline capture and approval

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:azure:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:azure:visual`

## `lite:test:devices:azure:a11y`

**Purpose:** Run Devices Azure Black/Daylight keyboard and Axe checks

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:devices:azure:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:devices:azure:a11y`

## `lite:test:devices:azure:geometry`

**Purpose:** Run shared desktop Manage movement, resize and mobile fallback scenarios

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:devices:azure:geometry`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:devices:azure:geometry`

## `lite:test:devices:azure:mocked`

**Purpose:** Run mocked Devices connection and safe action regression

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:devices:azure:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:devices:azure:mocked`

## `lite:test:devices:azure:perf`

**Purpose:** Collect Devices interaction samples and retain PR 588 performance gates

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:devices:azure:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:devices:azure:perf`

## `lite:test:devices:azure:qualification`

**Purpose:** Run Devices source/mock/a11y/geometry/performance; visual approval remains separate

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:devices:azure:qualification`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:devices:azure:qualification`

## `lite:test:devices:azure:storybook`

**Purpose:** Build existing Storybook with Azure Devices scenarios

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:devices:azure:storybook`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:devices:azure:storybook`

## `lite:test:devices:azure:unit`

**Purpose:** Run Devices Azure projection, card and shared Manage geometry unit coverage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:devices:azure:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:devices:azure:unit`

## `lite:test:devices:azure:visual`

**Purpose:** Compare Devices Azure screenshots only after manual capture and owner approval

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:devices:azure:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:devices:azure:visual`

## `lite:test:e2e:live`

**Purpose:** Run read-only live integration tests against Caddy/FastAPI; requires LITE_E2E_LIVE=1

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:e2e:live`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:e2e:live`

## `lite:test:e2e:mocked`

**Purpose:** Run mocked Lite integration tests on desktop and mobile Chromium

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:e2e:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:e2e:mocked`

## `lite:test:identity:premium:mocked`

**Purpose:** Run premium Identity mocked desktop/mobile, responsive and Axe AA contracts

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:identity:premium:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:identity:premium:mocked`

## `lite:test:identity:premium:unit`

**Purpose:** Run premium Identity pure selectors and interactive component tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:identity:premium:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:identity:premium:unit`

## `lite:test:identity:premium:visual`

**Purpose:** Compare premium Identity screenshots to separately owner-reviewed baselines

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:identity:premium:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:identity:premium:visual`

## `lite:test:lighthouse`

**Purpose:** Run the existing development-PC Lighthouse PWA gate

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `bash scripts/dev/check-lighthouse.sh`

**Environment:** None source-discovered

**Inputs:** scripts/dev/check-lighthouse.sh

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:lighthouse`

## `lite:test:recovery:azure:a11y`

**Purpose:** Recovery WCAG, 200 percent enlargement and reduced motion cases

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:azure:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:azure:a11y`

## `lite:test:recovery:azure:geometry`

**Purpose:** Recovery desktop shared geometry and mobile non-draggable Manage contract

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:azure:geometry`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:azure:geometry`

## `lite:test:recovery:azure:mocked`

**Purpose:** Recovery mocked responsive, protected flow and operational truth cases

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:azure:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:azure:mocked`

## `lite:test:recovery:azure:perf`

**Purpose:** Recovery supplemental interaction sampling with PR 588 budgets unchanged

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:azure:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:azure:perf`

## `lite:test:recovery:azure:qualification`

**Purpose:** Future Codex qualification after implementing Recovery P0–P4

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:azure:qualification`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:azure:qualification`

## `lite:test:recovery:azure:storybook`

**Purpose:** Build existing Storybook with Azure Recovery synthetic states

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:recovery:azure:storybook`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:azure:storybook`

## `lite:test:recovery:azure:unit`

**Purpose:** Unit and presentation safety cases for Azure Recovery; deferred qualification

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:recovery:azure:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:azure:unit`

## `lite:test:recovery:azure:visual`

**Purpose:** Recovery visual scenarios; baseline capture and owner approval deferred

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:azure:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:azure:visual`

## `lite:test:recovery:premium:mocked`

**Purpose:** Run Recovery mocked desktop/mobile, responsive, keyboard and Axe contracts

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:premium:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:premium:mocked`

## `lite:test:recovery:premium:perf`

**Purpose:** Capture Recovery component/Manage timing for comparison to existing budgets

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:premium:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:premium:perf`

## `lite:test:recovery:premium:unit`

**Purpose:** Run authored Recovery truth selectors and educational Journey component coverage

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:recovery:premium:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:premium:unit`

## `lite:test:recovery:premium:visual`

**Purpose:** Run Recovery visual specs after owner has reviewed and accepted baseline images

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:recovery:premium:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:recovery:premium:visual`

## `lite:test:rules:azure:a11y`

**Purpose:** Rules Axe, theme, text scaling and reduced motion

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:azure:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:azure:a11y`

## `lite:test:rules:azure:geometry`

**Purpose:** Shared Rules desktop Manage movement and mobile separation

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:azure:geometry`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:azure:geometry`

## `lite:test:rules:azure:mocked`

**Purpose:** Azure Rules desktop/mobile mocked scenarios and protected UX

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:azure:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:azure:mocked`

## `lite:test:rules:azure:perf`

**Purpose:** Supplemental Rules performance evidence with PR 588 gates unchanged

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:azure:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:azure:perf`

## `lite:test:rules:azure:qualification`

**Purpose:** Authoritative Rules stabilization after human visual baseline approval

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:azure:qualification`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:azure:qualification`

## `lite:test:rules:azure:storybook`

**Purpose:** Build the existing Lite Storybook including Azure Rules stories

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:rules:azure:storybook`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:azure:storybook`

## `lite:test:rules:azure:unit`

**Purpose:** Rules Azure selectors, Journey and shared geometry unit tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:rules:azure:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:azure:unit`

## `lite:test:rules:azure:visual`

**Purpose:** Azure Rules visuals after independent owner baseline review

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:azure:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:azure:visual`

## `lite:test:rules:premium:mocked`

**Purpose:** Run authored Rules mocked browser, accessibility and activation tests

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:premium:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:premium:mocked`

## `lite:test:rules:premium:perf`

**Purpose:** Collect Rules interaction timing without relaxing existing budget gates

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:premium:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:premium:perf`

## `lite:test:rules:premium:unit`

**Purpose:** Run authored premium Rules selector, Journey and Insight tests

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:rules:premium:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:premium:unit`

## `lite:test:rules:premium:visual`

**Purpose:** Run Rules visual specs against later owner-approved baselines

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:rules:premium:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:rules:premium:visual`

## `lite:test:safety:azure:a11y`

**Purpose:** Safety Axe WCAG AA and 200 percent enlargement; definition only

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:safety:azure:a11y`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:safety:azure:a11y`

## `lite:test:safety:azure:geometry`

**Purpose:** Reused desktop Safety panel movement/resizing, clamping and mobile sheet

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:safety:azure:geometry`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:safety:azure:geometry`

## `lite:test:safety:azure:mocked`

**Purpose:** Synthetic Safety flows, nine-section Manage, semantic and mobile/desktop cases

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:safety:azure:mocked`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:safety:azure:mocked`

## `lite:test:safety:azure:perf`

**Purpose:** Supplemental Safety interaction samples; PR588 and PR589 budgets unchanged

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:safety:azure:perf`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:safety:azure:perf`

## `lite:test:safety:azure:qualification`

**Purpose:** Full future Codex stabilization; intentionally not executed now

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:safety:azure:qualification`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:safety:azure:qualification`

## `lite:test:safety:azure:storybook`

**Purpose:** Build existing Storybook with new Azure Safety synthetic states

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:safety:azure:storybook`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:safety:azure:storybook`

## `lite:test:safety:azure:unit`

**Purpose:** Safety result provenance, measurement, coverage and profile matching (deferred)

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `npm run test:safety:azure:unit`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:safety:azure:unit`

## `lite:test:safety:azure:visual`

**Purpose:** Unapproved Azure Safety visual scenario baselines; capture requires stabilization

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:safety:azure:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:safety:azure:visual`

## `lite:test:storybook`

**Purpose:** Build Storybook and run Lite inventory plus browser interaction checks

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run build-storybook`
- `{{.PYTHON}} scripts/docs/lite/generate_docs.py check-storybook`
- `node scripts/docs/lite/test-storybook.mjs`

**Environment:** None source-discovered

**Inputs:** scripts/docs/lite/generate_docs.py, scripts/docs/lite/test-storybook.mjs

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=True; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, generated drift

**Validation outcome:** gate-defined

**Example:** `task lite:test:storybook`

## `lite:test:visual`

**Purpose:** Run canonical Lite visual regression screenshots against committed baselines

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:visual`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:visual`

## `lite:test:visual:update`

**Purpose:** Create or deliberately refresh canonical Lite visual baselines for review

**Audience:** developer

**Dependencies:** lite:dev:scratch:prepare, lite:playwright:preflight

**Aliases:** None

**Commands:**

- `npm run test:visual:update`

**Environment:** None source-discovered

**Inputs:** No explicit file inputs discovered

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** lite:dev:scratch:prepare, lite:playwright:preflight

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:test:visual:update`

## `lite:windows:host:check`

**Purpose:** Run the existing Windows host WSL2 preflight

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/windows/check-wsl2-host.ps1`

**Environment:** None source-discovered

**Inputs:** scripts/windows/check-wsl2-host.ps1

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=False; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=True; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:windows:host:check`

## `lite:windows:vscode:check`

**Purpose:** Validate VS Code workspace files without installing extensions

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/windows/configure-vscode.ps1 -SkipExtensionInstall`

**Environment:** None source-discovered

**Inputs:** scripts/windows/configure-vscode.ps1

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:windows:vscode:check`

## `lite:windows:wsl:check`

**Purpose:** Validate the established Ubuntu/WSL2 Lite development environment

**Audience:** developer

**Dependencies:** None

**Aliases:** None

**Commands:**

- `pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/windows/bootstrap-wsl2-ubuntu.ps1 -CheckOnly`

**Environment:** None source-discovered

**Inputs:** scripts/windows/bootstrap-wsl2-ubuntu.ps1

**Outputs:** No explicit file outputs discovered

**Generated artifacts:** None discovered

**Side effects:** repository mutation=False; runtime mutation=True; captures runtime=False; promotes evidence=False

**Runtime:** requires Termux=False; requires WSL2=False; safe local=False; class=bounded

**Related tasks:** None

**Failure modes:** dependency task failure, missing required local tool or evidence, command failure

**Validation outcome:** gate-defined

**Example:** `task lite:windows:wsl:check`
