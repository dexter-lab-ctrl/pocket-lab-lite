# Package QL-V — qualification handover (blocked on QL-I source completion)

**Source checkpoint only. QL-I is partial; QL-V full execution is not ready.**
Do not treat this handover as authorization to provision trust, operate the
server phone, run live downloads, promote a runtime, or execute recovery.
The historical Q-R result remains PARTIAL (27 PASS, 3 PARTIAL, 0 FAILED for
its own exact tested revision).

## Source identification and present interfaces

Use the exact feature HEAD/tree from GitHub publication readback, not a
historical Q-R revision or the main branch. Preserve all prior evidence and
keep PR #668 draft. This document does not embed the commit containing itself.

Present source-only interfaces:

    task lite:dev:storage:p5:r01:live:status
    task lite:dev:storage:p5:r01:live:status -- --json

The child status CLI intentionally exits 2 and cannot report host readiness.
It performs no provisioning, no network requests and no runtime actions.
The machine-readable output contract is
contracts/dev-storage/r01-ql-i-source-status.schema.json.

After separate authorization for source qualification, the following focused
regression task can be run. It was authored but not executed in QL-I:

    task lite:dev:storage:p5:r01:live:regression

Do not use the following as if they existed: unified live qualify/resume,
host setup, credential rotate/revoke. They remain mandatory source work.

## Remaining source gates before QL-V

1. Independently administered trusted entry point and effective policy pins.
   C3 root execution of candidate paths must not be reused unchanged. Resolve
   administrator approval, protected code/config, authority epoch, exact
   candidate, isolated environment and resource delegation.
2. Existing harness integration: narrowly scoped runtime machine capability,
   principal/session/bootstrap, expiry/revocation, purpose/target/run binding,
   persisted OPA decision and one-shot claim. Preserve Human Owner admission
   and independently approve any change to mandatory qualification semantics.
3. Existing native coordinated-runtime promotion and recovery owners: actual
   authorized preparation, claim, signed promotion/recovery authority,
   checkpoint, service convergence and terminal readback. Do not simulate
   human provenance or change production execution.
4. Existing real producer collection/signing: use Q4-005 and Q4-006 with
   independently reviewed exact catalog and tool scope, Enhanced resources,
   verified evidence, no untrusted subprocess egress, actual fresh generation,
   separate signing and reference/accounting readback.
5. External anchor: actual separate service/client/reviewer UIDs, current-proof
   transport, ledger continuity, independent custody and authorization for
   setup, rotation and revocation. C3 fixture results are not R01 evidence.
6. Unified CLI, durable safe resume and uncertain-effect reconciliation;
   bounded evidence, cleanup, credential revocation and complete behavioral
   regression source. Never replay an uncertain cutover.

## QL-V01 — local preparation (future, separately authorized)

Resolve origin/main and the feature branch, confirm source identity and
cleanliness, ensure native WSL2/ext4 and disposable workspace. Verify
independently approved policy and administrator trust pins outside candidate
control, Enhanced resource prerequisites and isolated services, disjoint
operational state, evidence custody and available capacity. Confirm scope and
authorization without exposing keys. If not ready, stop and record the reason.
No candidate-controlled root command or Server Phone access.

## QL-V02 — authority/bootstrap regressions (future)

Run the focused source regressions and subsequently the complete authored
authority and isolation suites. Verify all mandatory negative cases: production,
release, wrong principal/session/purpose/runtime/target/candidate/policy/artifact,
expired/revoked/replayed grant, duplicate claim, forwarded headers, symlink and
mount escape, untrusted privileged execution and signer/key custody. Preserve
human authority and synthetic provenance independently.

## QL-V03 — live producers (future)

Use the real P4 collect/sign/assemble owners and exact Q4-005/Q4-006 Enhanced
case contracts. Review resolved pinned versions/platform and independent egress
limits. Demonstrate actual live generation, upstream digest and offline exact
readback, fresh owner/run/terminal identity, pre-existing protected references,
reservation terminal and actual accounting observations. The newly authored
managed HTTP retry tests are local transport fixtures only. PyPI subprocess
egress and real producer dispatch remain source blockers.

## QL-V04 — external trust (future)

Exercise actual separate service, client, administrator and reviewer identities
and socket peer enforcement, fresh current proof, wrong peer/key, stale/replay,
wrong invocation/workspace, ledger/migration fence and independently authorized
rotation/revocation. Verify independent key custody and signer readback. Do not
substitute locally signed fixtures or historical C3 evidence.

## QL-V05 — unattended cutover (future)

Use the existing native coordinated promotion owners only after independently
approved machine scope is integrated and exact source is bound. Demonstrate
actual preparation, one-shot claim, authenticated backend/PWA, OPA/SQLite
convergence, checkpoint/journal, terminal readback and safe cleanup. Recovery
requires its separate scoped authority; do not automatically replay or revert
an uncertain effect. Preserve the historical Human Owner qualification lane.

## QL-V06 — reconciliation (future)

Reconcile R01-001/R01-016/R01-026, F002/F003/F004, Q-G08/Q-G13/Q-G28 and
QR-G11/QR-G17 against actual exact-source evidence. Record live result, resource
bounds, independent evidence provenance, cleanup and unresolved dimensions.
Do not mark a missing behavior as deferred execution or treat a fixture as
external evidence. Preserve historical Q/Q-R. No release, deployment or merge
decision without separate authorization and complete applicable qualification.

## Rollback and unresolved effects

This source checkpoint creates no actual qualification state. Review source
reverts in reverse order if needed; preserve previous Q/Q-R evidence, producer
reservations, unknown paths and operational state. Do not clear reservations,
remove unknown processes, erase keys or delete incomplete evidence to obtain
a passing result. If a future actual effect is uncertain, use the applicable
existing owner reconciliation/recovery procedure and record recovery-required.

No tests, builds, contract validation commands, live qualification, host setup,
network workloads, signing, runtime cutover or recovery executed in QL-I.


## Continuation update — after c26d2352 (supersedes prior command inventory)

The continuation adds protected policy discovery, actual P4 Enhanced Q4-005/Q4-006 collection, independent signed receipt verification, fresh current anchor readback, durable stage start/terminal and resume, and a dedicated synthetic runtime authority backed by persisted OPA admission and existing release worker/native promotion owners. The new machine controller performs in-memory Ed25519 bootstrap, prepares the native checkpoint and accepts separately issued promotion/recovery authority. A terminal revoke command is authored for the exact runtime principal after recovery disposition.

**Source is still partial.** See the continuation section of developer-storage-r01-package-ql-i-implementation.md. Do not interpret the new task names as evidence of successful execution. Independent automatic signer custody and live artifact readback, effective egress, independent C3 transition/service lifecycle, consolidated authorized host setup, runtime recovery/cleanup/renewal and persistent key rotation, full unified orchestration and comprehensive regression coverage remain source work. The historical partial Q/Q-R remains unchanged. No QL-V command or test has run. The next implementation must finish these source blockers before QL-V; do not merge or mark ready.
