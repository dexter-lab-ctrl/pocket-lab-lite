# Qualify increments B and C

**Source handover · NOT EXECUTED · separate B and C decisions required**

Use a single independent Codex Goal Mode session on the Dev-PC for [PR #683](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/683) on `feat/enterprise-qualification-harness-increments-b-c`. Record the exact published commit ledger from the PR. Increment A's [original runbook](qualification.md) describes a prior scope. The accepted #682 preparation and cleanup did not establish coordinated execution, resolved runtime roles or one clean full local Lite gate. Do not use prior evidence to qualify different bytes.

## Q0 · Establish the baseline

Resolve current main, head, tree, base and checkout. Use a clean dedicated worktree. Reconcile the [integration ledger](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/enterprise-qualification-harness-increments-b-c/engineering/chatgpt/assurance-increments-b-c.md), current pinned Python, Node, browser, Java, Graphviz and OPA installations, existing owner profile, service observations and outstanding reservations. Record unavailable tools. Provision only if independently authorized.

Keep a private ledger, checkpoint notes, sanitized transcript and report outside the worktree. Monitor guest bytes and inodes plus the independently discovered backing volume, including WSL. Record reserve, time, CPU, RSS, disk bytes, retained sizes, trace and aggregation cost for affected work. Preserve protected material. Use supported owners for exact disposable cleanup only. Never compact a disk, reset a reservation, change visibility, restart services or WSL, mount storage or run privileged work for this handover.

## Q1–Q3 · B disposition

| Requirement | Owner and authored test | Evidence to obtain |
|---|---|---|
| M04.1 run and source | assurance_inputs.py, test_assurance_trace.py, test_assurance_contract.py | Same run, proposal digest, checkout and matching candidate. Reject foreign run, stale scope and malformed selector |
| M04.2 attempt and link | assurance_trace.py, trace schema, test_lite_command_attention_audit_idempotency.py | Actual event aliases, delivery and projection, ambiguous or absent ACK, retry, clock and async isolation |
| M04.3 privacy and CLI | assurance.py, test_assurance_doctor.py, test_lite_harness.py | JSON, non-TTY, cancellation, no effect, no raw proof or foreign transport |
| M05.1 adapters | assurance_results.py, results schema, test_assurance_results.py | Match owned report fields, sample size, native failure and first attempt. Reject alias, malformed XML and oversized input |
| M05.2 comparison | test_assurance_results.py | Compare distinct known receipts, refuse incomplete pins or incompatible targets, preserve unresolved cases |
| M05.3 recipe | assurance_catalog.py, test_assurance_results.py | Only fixed advisory routes, known evidence and unmet prerequisites, no replay or automatic launch |

At Q1 run the focused B fixtures, then compare a known receipt and a mocked browser attempt with the [debugging journey](debugging.md). At Q2 inspect supported local reports, reason mapping, rejected cases and measured overhead. At Q3 check A compatibility, Storage read behavior, shell completion and route selection. Do not manufacture a report to fill missing historical scope.

```bash
task lite:dev:assurance:diagnostics:regression
task lite:dev:assurance:regression
task lite:dev:assurance:doctor -- --lane diagnostics --format json
task lite:dev:assurance:plan -- --base main --candidate HEAD --intent qualification
task lite:dev:assurance:completion -- --shell zsh
```

Publish a separate B disposition with unobserved links, missing formats, first-pass and retry evidence, measured bounds and retained blockers. Stop dependent work on a failing shared contract until corrected and rechecked.

## Q4–Q6 · C disposition

| Requirement | Owner and authored fixture | Evidence to obtain |
|---|---|---|
| M06.1 identity | test_lite_harness.py, harness_test.rego | OpenAPI and request shape, valid and refused issuance, replay, expiry, revoke and unchanged authority |
| M06.2 state | assurance_invariants.py, test_lite_sqlite_migrations.py, test_lite_command_attention_audit_idempotency.py | Fixed seeds and failing prefix, independent effect count, atomic rollback and valid repeat |
| M06.3 consumer | TrustedLifecyclePanel.test.jsx, test_assurance_invariants.py, test_assurance_contract.py | Stale state, accessible disabled action, restored review, preserved admission and evidence scope |
| M07.1 catalog and isolation | assurance_experiments.py, experiments schema, test_assurance_experiments.py | Unknown action, default off, foreign identity, missing capacity, expiry, interruption, retained claims, original failure and cleanup |
| M07.2 recovery | test_lite_backend_runtime_promotion.py, isolated manifest | Unchanged image control and newer-write refusal, missing terminal receipt, distinct recovery, workload and cleanup |
| M07.3 integration | Existing isolated owner, catalog receipt adapter | Fixture links into B and exact candidate evidence where available. Mark any absent native proof deferred |

```bash
task lite:dev:assurance:invariants:regression
npm exec --offline -- vitest run src/lite/components/TrustedLifecyclePanel.test.jsx
opa test security/policies/opa/pocketlab -r 'test_diagnostic_context'
task lite:dev:assurance:resilience:regression
task lite:dev:assurance:experiments:describe -- --experiment worker-restart
```

Q4 covers the fixed oracles and affected event, API, policy and consumer contracts. Q5 starts with synthetic fixtures. A separately admitted existing disposable run requires fresh independent authority, private root, identity, start-time and marker, approved capacity and owner controls at every material step. If the required boundary is unavailable, record the gap and defer the run. The full isolated lane groups faults and cannot be narrowed by the console. Do not invoke it solely to obtain a single scenario. Never operate on a physical or production target here. Preserve original failure, stop reason, recovery, cleanup and settlement separately.

At Q6 verify the C evidence joins B, preserve negative assertions and issue a separate C disposition covering each [invariant](../../generated/development/assurance/reference.md#invariants) and [experiment](../../generated/development/assurance/reference.md#experiments). No full storage, security, QTC or trusted lifecycle campaign.

## Q7–Q9 · Common gates and Owner review

Q7 regenerates tracked projections through the canonical owners. Make new paths Git-visible before the last Codebase Map pass. Confirm repeatability, unchanged graph reuse rules, accessible light and dark SVGs, redaction, local links, navigation, strict MkDocs and browser coverage. The 10,000,000-byte browser cap is unchanged. Measure the actual output. Generated drift is expected before regeneration.

```bash
task lite:docs:generate
task lite:docs:assurance:check
task lite:docs:check
task lite:test:docs
task lite:check
```

At Q8 correct only observed in-scope defects on the same branch, regenerate affected views and rerun relevant gates. Record exact exits and failing attempts. Confirm required hosted jobs, including isolated-devpc-qualification, quick-and-docs and ui-performance-qualification, on the final head and actual per-job checkout, including synthetic merges. CI alone cannot establish device or protected-host evidence.

At Q9 provide B, C and common-gate decisions separately. Link current source identities and sanitized evidence summaries, unresolved #663 C05/C06/C08/C09/C10/C11 and deferred M08–M10. Stop for Owner review with no automatic merge, deployment, release or activation. To withdraw proposed changes, leave the draft unmerged. For a published correction use a reviewed forward change. No runtime rollback is part of this source handover.
