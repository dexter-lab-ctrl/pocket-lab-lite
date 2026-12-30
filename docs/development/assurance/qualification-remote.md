# Qualify remote security evidence

**D5–D7 source only · unvalidated · Codex qualification pending**

Use one independent Codex session on Dev-PC. Add these checkpoints to [the D0–D4 gates](qualification-d.md). Reuse compatible evidence only at its observed scope. All commands on this page are for later qualification. The runbook itself provides no device or effect approval.

## Q0 · Establish the candidate

Resolve the latest GitHub PR #684 head, tree and main merge base. Confirm the actual checkout of `feat/enterprise-qualification-harness-increment-d` in a clean isolated worktree. Record accepted prior scope separately. Check the managed Python environment, Node and Temurin pins, Task paths, tool provenance, current host, WSL guest bytes and inodes and independent backing reserve. Preserve held data, unknown accounting, reservations and private reports. Do not rely on future savings, a drive letter, an assumed distro or a new controller.

Start one private ledger with command, time, original exit, output summary, source, evidence reference, failure, correction and repeat. Keep checkpoints, resource observations and the session transcript outside Git. Never place credentials, addresses, local paths or raw captures on the PR.

## Q1–Q4 · Local, deterministic work

Run the focused task once and separate the results by the following groups. Use the project interpreter and recorded Task environment for focused repeats.

```bash
task lite:dev:assurance:remote:regression
task lite:dev:assurance:remote:doctor -- --format json
task lite:dev:assurance:remote:plan -- --base main --candidate HEAD --suite deep --format json
task lite:dev:assurance:remote:plan -- --perspective S2 --scenario tls-identity-drift
task lite:dev:assurance:remote:status
task lite:dev:assurance:remote:report -- --format text
```

| Gate | Files under tests/dev | Expected evidence |
|---|---|---|
| Q1 · Scope | test_assurance_remote.py and test_assurance_plan.py | Exact source, closed intents, canonical suite overlap and all required views. Unknown targets, owners, applicability, policy or future versions fail closed. Verify one scenario appears once. |
| Q2 · Transport | test_assurance_remote_transport.py | Doubles only. Refuse collisions, foreign ownership, stale state, expired leases and changed identities. Confirm fixed forwards, authenticated TLS versus UI HTTP, terminal cleanup and retained uncertainty. No credential or actual SSH requirement. |
| Q3 · Fixtures | test_assurance_remote_fixture.py | Scoped non-Owner, exact objects, expiry and revocation, preparation conflicts, positive baseline, denied operation, unchanged state and interruption. Verify duplicate cleanup and preservation of unexpected generations. These results apply to memory doubles. |
| Q4 · Evidence and UX | test_assurance_remote.py plus M01–M09 regressions | Original failure and retry, role attribution, stale and foreign evidence, cleanup gaps, machine JSON, narrow text, Rich fallback, cancellation, completions and editor tasks. No connection, scan, provisioning or implicit approval. |

Use the following existing gates where affected. Retain the D0–D4 security and edge coverage, controller and isolated cases, private file custody and first-attempt evidence. Check applicable backend scenario, toolchain, worker, harness and proxy coverage under the original test owners. Review R01 incomplete observations, full-peak fallback, reservation failure, interruption, R03/R04 and the absence of new protected writes. Do not repeat enrollment or maintenance campaigns.

```bash
task lite:dev:assurance:regression
task lite:dev:assurance:diagnostics:regression
task lite:dev:assurance:invariants:regression
task lite:dev:assurance:resilience:regression
task lite:dev:assurance:security:regression
task lite:dev:assurance:edge:regression
task lite:dev:storage:regression
task lite:dev:storage:p5:regression
```

If a retained owner report exists, use the [fixed selectors](remote.md#choose-one-evidence-owner). Compare observed source, tool pins, revision, cleanup and coverage directly against its private owner. Document unavailable evidence without copying it between custody roots. Keep hosted, synthetic, isolated, physical and independent evidence separate.

## Q5 · Optional native readiness

Default **OWNER_ONLY_DEFERRED**. Require fresh, separate approval for the exact candidate, test device, role, purpose, route, expiry, resource scope and permitted observations. Confirm independent device and artifact identity, effective managed alias and host-key policy, SNI, isolation as applicable, capability, current storage claim, physical reserve and phone health. Only the existing approved owner may establish the minimum connection and read bounded observations. Record whether connectivity was observed and whether teardown completed. No credential provisioning, automatic enrollment, host changes, broad scans, service interruption or fallback. If the owner cannot demonstrate the required binding, defer.

## Q6 · Optional narrow workflow

Require a second exact approval following Q5. Review the registered operation and its actual reach. A mixed full suite can exceed the approved scope. Require a disposable owner, affirmative grant, exact objects, positive control, denial or invariant, before and after readbacks, correlated decision and worker receipts where applicable, resource bounds and confirmed cleanup. No live S4 preparer is introduced. No S6 experiment may touch the ordinary phone. If prerequisites are absent retain synthetic results and explicitly defer the live claim.

On interruption, stop. Reconcile the original run through its continuity owner. Preserve uncertain state and leases. Do not replay writes, force-clear or infer success. Record session revocation, process quiescence, fixture disposition and reservation settlement independently.

## Q7 · Publish the canonical docs and run broad gates

The inputs are the Taskfiles, suite, scenario and tool registries, assurance schemas, Python declarations, guides, architecture metadata, IA and change-advisor rules. Use the established publisher for the assurance reference, manifest, light and dark diagrams and portal projections. Keep new paths Git-visible and the Codebase Map last. Verify a deterministic second generation, fingerprints, link anchors, offline assets, contrast, narrow displays, keyboard access and the existing map limit.

```bash
task lite:docs:generate
task lite:docs:assurance:check
.venv/bin/python -B -m pytest -q tests/docs/test_assurance_reference.py
task lite:docs:check
task lite:test:docs
task lite:check
```

## Q8 · Stop for Owner review

Correct only demonstrated scope defects. Keep original failures and revalidation linked. Publish forward on the same branch and report actual head, tree and exact checkout for quick-and-docs, isolated-devpc-qualification and ui-performance-qualification. Distinguish the hosted merge checkout. Update the PR, badges, scope ledger and private final report with source, fixture, Dev-PC, hosted and physical dispositions. Record any blocked measurement or unsupported owner. A wider P7 assessment needs separate rules of engagement and explicit scope. No M10, merge, release, deployment or operational activation.
