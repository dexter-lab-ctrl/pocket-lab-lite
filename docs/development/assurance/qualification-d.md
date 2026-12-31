# Qualify Increment D

**SOURCE IMPLEMENTED · UNVALIDATED · independent qualification pending**

Use a single Codex Goal Mode session on Dev-PC for [draft PR #684](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/684) and its existing feature branch. Do not spawn agents. Execute these gates only in that independent session. Give separate M08 and M09 dispositions. Preserve the [earlier B and C handover](qualification-bc.md) and [A limits](qualification.md).

Use the [D5–D11 overlay](qualification-remote.md) alongside these gates. Keep a single evidence ledger and record the extra transport, fixture and independent device decisions separately.

## Q0 · Resolve exact source and custody

Record the current main, merge base, PR head and corresponding Git trees, a clean dedicated worktree and the actual checkout. The implementation baseline is the squash of #683. Accepted #682 covers bounded prepare and cleanup. The local B/C Java mismatch and deferred controller linkage are separate from hosted fixture evidence. Reuse compatible managed Node and Temurin from earlier qualification, current project venv, Python constraints, lockfile, browser, Graphviz and OPA pins. Provision missing prerequisites only with separate authorization. No global Java change.

Start private checkpoints, a ledger, sanitized transcript and final report outside the repository. Capture start and end times, actual source identity, original failures, corrections, CPU, RSS, elapsed time, retained bytes, free bytes and inodes. Discover WSL backing storage independently. Record full peak and unresolved reservations. Preserve holds and recovery obligations. Only exact disposable scratch may be cleaned by its owner. No privileged changes, service restart, claim clearing, NAS, mounts or compaction.

## Q1–Q3 · Security

| Gate | Source and test | Evidence to record |
|---|---|---|
| Q1 normalized evidence | assurance_inputs.py, security_assurance_toolchain.py, assurance_security.py, test_assurance_security.py | Compare a supported private unified 1.0.0 receipt and Dev-PC members against the source inventory. Inspect checksums, tool versions, target, scope, conflicts, CVE equivalence, per-tool and grouped counts. Reject foreign, aliased, malformed or oversized data. |
| Q2 disposition | assurance_controls.py, assurance_review.py, validation_evidence.py, security and review schemas | Check applicability, direct observations, manual gaps, expired proposals, changed rules, supersession, moved findings, exact retest pins, positive and negative cases, recurrence and SARIF omissions. Use illustrative notes privately. No Owner acceptance. |
| Q3 coverage and compatibility | assurance_results.py, assurance_plan.py, assurance_doctor.py, test_assurance_plan.py, test_assurance_results.py | Record unavailable tools, DB age, scope drift, missing duration and prior failures. Check fixed plans, no effect, source-only routes, safe exit semantics, adverse selection, shell completion and IDE parity. |

```bash
task lite:dev:assurance:security:regression
task lite:dev:assurance:diagnostics:regression
task lite:dev:assurance:regression
task lite:dev:assurance:security:overview -- --format json
task lite:dev:assurance:plan -- --base main --candidate HEAD --intent qualification
task lite:dev:assurance:completion -- --shell bash
task lite:dev:assurance:completion -- --shell zsh
```

Use the [security walkthrough](security.md) for a known retained run. Compare against the existing report owner. If no supported evidence exists, record a fixture-only disposition. Inspect the affected existing toolchain, portability and scenario contract tests before selecting offline cases. Do not install scanners, run a live scan, refresh a DB, upload SARIF or invoke a suite for this review.

## Q4–Q6 · Edge roles, performance and integration

| Gate | Source and test | Evidence to record |
|---|---|---|
| Q4 capabilities | assurance_edge.py, assurance_performance.py, edge and performance schemas, test_assurance_edge.py, test_assurance_performance.py | Check platform detection, configured versus authorized roles, hosted merge identity, cleanup and terminal status. Refuse wrong devices, time windows, units, sample counts, missing pins and incomplete gates. |
| Q5 existing native evidence | lite-performance-helpers.ts, analyze-ui-performance-android-baseline.mjs, liteAndroidBaselineAnalyzer.test.js, test_lite_android_performance_baseline.py | Compare selected retained evidence with the unchanged gate and method owners. Retain failed gates, incomplete controls, retry exits and unknown attribution. Keep raw fixtures apart from real observations. |
| Q6 integration | assurance.py, assurance_catalog.py, existing assurance and storage fixtures | Check text, narrow and non-TTY, NO_COLOR, rich fallback, JSON, cancellation, no dispatch, original recovery, active claims, separate WSL measurements and plan fallback. Record actual overhead on comparable input. |

```bash
task lite:dev:assurance:edge:regression
npm exec --offline -- vitest run src/performance/liteAndroidBaselineAnalyzer.test.js src/performance/liteAndroidBaselinePolicy.test.js
.venv/bin/python -B -m pytest -q tests/backend/test_lite_android_performance_baseline.py
task lite:dev:assurance:edge:matrix -- --format json
task lite:dev:assurance:edge:preflight -- --lane controller --format json
task lite:dev:assurance:performance:reproduce -- --lane android-browser
```

Follow the [selector table](edge.md) for real reports already in custody. Only use an existing admitted mocked or isolated owner if needed and eligible. No new controller merely to fill history. Require separate exact Owner approval and current target, artifact and capacity for physical work. Otherwise explicitly defer Android, Termux, ARM64, multi-device, backend System UI and actual cutover. Do not repeat broad P0–P5, security, QTC or Trusted Lifecycle campaigns. #663 C05, C06, C08–C11 and M10 remain separate.

## Q7 · Generate and qualify the portal

Use the canonical publisher. Make new source and output paths Git-visible before the final map generation. Repeat generation to prove determinism. Preserve ownership and orphan refusal. Inspect links, anchors, diagrams, light and dark rendering, keyboard access, narrow layouts, redaction and packaged assets. Record actual browser projection bytes against the unchanged 10,000,000-byte cap. Retain source drift as a blocker until corrected.

```bash
task lite:docs:generate
task lite:docs:assurance:check
.venv/bin/python -B -m pytest -q tests/docs/test_assurance_reference.py
task lite:docs:check
task lite:test:docs
task lite:check
```

## Q8 · Finalize for Owner review

Correct observed in-scope defects only, retest affected scope, commit regenerated projections with their source identity and publish forward on the same branch. Keep private logs outside Git. Reconcile the actual final head, checkout and tree per job for isolated-devpc-qualification, quick-and-docs and ui-performance-qualification. Preserve the original failure beside each successful repeat. A different synthetic merge or dirty worktree cannot be attributed to the PR head. Record local environment-partial separately from relevant hosted proof.

Update the PR with safe links and separate evidence tables for each module, remaining limitations and exact CI runs. Require all applicable source gates, deterministic portal and required hosted jobs at the corrected candidate. No fixture proves physical parity, production behavior or certification. Stop for Owner review. No squash, merge, release, activation or deployment.
