# Independent qualification handover

**Increment A · SOURCE IMPLEMENTED · UNVALIDATED · tests and gates NOT EXECUTED**

Use one Codex agent on the Dev-PC. Work on [draft PR #682](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/682),
branch `feat/enterprise-qualification-harness-increment-a`. The PR holds the published A0–A4 commit
and tree ledger. [Baseline matrix](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/enterprise-qualification-harness-increment-a/engineering/chatgpt/assurance-increment-a.md).
Never infer a pass from a source commit.

| Gate | Source under scripts/dev/lite | Fixture under tests/dev | Required evidence | Status |
| --- | --- | --- | --- | --- |
| Q1 / M01 | assurance.py, assurance_catalog.py, assurance_source.py, assurance_doctor.py | test_assurance_doctor.py | doctor.schema.json, CLI exits, sanitized observations, unchanged state | NOT EXECUTED |
| Q2 / M02 | assurance_plan.py, shared scripts/docs/enterprise/change_advisor.py | test_assurance_plan.py | plan.schema.json, canonical comparisons and mandatory closure | NOT EXECUTED |
| Q3 / M03 | assurance_contract.py, qualification_controller.py, dev_storage_admission.py, dev_storage_reservation.py, dev_storage_controller_recovery.py | test_assurance_contract.py | contract.schema.json, optional controller v2 binding and R03 owner | NOT EXECUTED |
| Q5 / portal | scripts/docs/assurance_reference.py, architecture/metadata/assurance.yml | tests/docs/test_assurance_reference.py | source manifest, deterministic diagrams and portal | NOT EXECUTED |

The three schemas live under `contracts/assurance/`. The R03 owner adds an optional digest under
`contracts/dev-storage/p5-r03-controller-owner.schema.json`. Existing owner records remain supported.

## Q0 · Reconcile the checkout

Resolve current PR base, head and tree, compare with the ledger and create a clean dedicated worktree.
Record tool paths privately, versions, environment class, owner permissions and installed dependencies
from current project manifests. Discover the actual WSL distribution, guest free space and inodes and
separate Windows backing volume. Monitor both throughout. Work sequentially. Keep the private ledger,
checkpoint notes, sanitized transcript and report outside the checkout. Never publish raw run artifacts.
Install development dependencies only within separate authorization.

## Q1–Q3 · Focused work

Run the following aggregate once for a baseline. For diagnosis use the individual modules in the table
with the same pytest options as the Task. Retain failure evidence.

```bash
task lite:dev:assurance:regression
task lite:dev:assurance:help
task lite:dev:assurance:doctor -- --lane backend --format json
task lite:dev:assurance:doctor -- --lane controller --format text --details
task lite:dev:assurance:status
task lite:dev:assurance:history
task lite:dev:assurance:completion -- --shell zsh
task lite:dev:assurance:plan -- --intent qualification --base main --candidate HEAD
task lite:dev:assurance:contract:describe -- --base main --details
```

- **Q1** Exercise `task lite:dev:assurance` on WSL TTY, arrows, cancel, narrow width, rich unavailable,
  NO_COLOR, redirected text and JSON. Compare missing Node with backend scope and unobserved device.
  Confirm no operation, network target, writes or disclosure on reads. Record elapsed time, CPU, RSS,
  process count and bytes. Compare to the equivalent existing route only when comparable.
- **Q2** Use disposable local repositories and real committed examples. Compare canonical plan
  `--export` with `task lite:dev:assurance:plan:check -- --intent qualification --base main` on stdin.
  Change refs, intent, policy, routes and required gates. Confirm rejection and fresh explanations.
  Check that normal JSON includes separate storage observations.
- **Q3** Compare the reviewed proposal bytes with
  `task lite:dev:assurance:contract:check -- --base main` on stdin. Confirm that wrong profile, target,
  binary, lock, workspace, reservation, predecessor and replay fail before producer work.
  Only if separately admitted, use [the managed prepare route](contracts.md) with exact commits.
  Compare package and PWA identities, plan, fixture, workspace, R03 owner, R04 linkage when enrolled,
  actual reservation, cleanup evidence and settlement. Validate unchanged refusal, production guard,
  legacy JSON and exits. If interrupted, retain the claim and use existing recovery. Never force a retry.
  Missing prerequisites or authority mean deferred, with the exact reason.

## Q4 · Compatibility and resources

Run affected existing synthetic checks, including `task lite:dev:storage:terminal:regression`,
`task lite:dev:storage:productivity:regression`, `task lite:dev:storage:p5:regression`,
`task lite:test:runtime` and focused controller, synthetic-principal, policy and security-registry cases.
Measure overhead for Doctor, Plan, contract comparison, status and change-to-plan time without inventing
a performance threshold. Check no authority, production or startup changes. Remove only disposable
scratch through its existing owner. No NAS, disk compaction, protected qualification, physical campaign,
live maintenance or unrelated storage reruns.

## Q5 · Regenerate and qualify documentation

Missing new projections and stale tracked outputs are expected before this gate. Inspect the reservation
adapter's optional predecessor comparison against the reviewed storage blob. Regenerate only from
source. Make new outputs Git-visible before the final full generation and Codebase Map pass.

```bash
task lite:docs:assurance:generate
task lite:docs:storage:generate
task lite:docs:generate
task lite:docs:codebase-map:generate
task lite:docs:assurance:check
task lite:docs:storage:check
task lite:docs:check
task lite:test:docs
task lite:check
```

Review `docs/generated/development/assurance/reference.md`, `docs/assets/development-assurance/system/`
and `contracts/generated/assurance/manifest.json`. Repeat generation for determinism. Review all
affected enterprise, storage, IA, knowledge and contract projections. Enforce the existing 10,000,000-byte
Codebase Map limit, strict MkDocs, redaction, local assets, desktop/mobile navigation, keyboard focus,
accessibility and both themes. Never edit Graphviz reuse fingerprints or loosen a gate.

## Q6–Q7 · Finalization and Owner review

Correct evidence-confirmed defects on this branch, regenerate affected outputs and repeat affected gates.
Record the exact final head and tree and all required hosted jobs, including isolated-devpc-qualification,
ui-performance-qualification and quick-and-docs. Preserve partial, blocked and unobserved results.
Append scoped outcomes to the draft and finish the private report. Stop for Owner review.
No squash, merge, release, activation, production operation, protected enrollment or device action.
