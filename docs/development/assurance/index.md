# Qualification and assurance

Use the console to locate a task and its evidence. Doctor observes the prerequisites for one lane.
A plan recommends work for a source change. A contract records the conditions under which the
existing controller may be asked to prepare a disposable run.

[Architecture](architecture.md) · [Plan a change](planning.md) · [Run contracts](contracts.md) ·
[Release readiness and continuous qualification](qualification-e.md) ·
[Exact lane receipts and Phase E](qualification-receipts.md) ·
[Reference](../../generated/development/assurance/reference.md) · [Troubleshooting](troubleshooting.md)

Start with [remote security qualification](remote.md) to choose the right perspective and identify missing proof.
Use [advanced device validation](advanced.md) to connect a scenario to a product assertion, its limits and the evidence still needed.
For a retained run, [review security evidence](security.md) or [compare edge measurements](edge.md).
Use the [Increment D runbook](qualification-d.md) for independent verification. A plan, finding,
measurement, trace or review proposal cannot grant execution authority.

## First five minutes

From the repository root use the project's development virtual environment and Task.

```bash
task lite:dev:assurance
task lite:dev:assurance:help
task lite:dev:assurance:doctor -- --lane backend --details
task lite:dev:assurance:doctor -- --lane docs --format json
task lite:dev:assurance:status
task lite:dev:assurance:history
task lite:dev:assurance:readiness -- --base main --candidate HEAD --intent qualification
task lite:dev:assurance:readiness:checklist -- --base main --candidate HEAD --intent release
```

Choose a number or use the supported arrow keys and Enter. Q cancels. Each view returns to the menu.
Pipes and CI get a summary. Select text or set NO_COLOR for plain output.
Use `task lite:dev:assurance:completion -- --shell bash` or select `zsh`.
The optional completion command prints a reviewed Bash or Zsh script for the current shell.
The workspace editor tasks are process invocations and have no automatic trigger.

**Illustrative only** — a machine with Python and pytest but no Node can report
`backend OBSERVED` and `docs BLOCKED / TOOL_BLOCKED`. Observed means the mandatory local
checks for this lane were present. It says nothing about tests passing. A physical target
remains deferred until independently approved and observed. No console selection starts a task.

History reads up to eight retained coordinated manifests from a window of 64 entries.
A reported PASS may be stale and cleanup is separate. Uninitialized, inaccessible or removed evidence
cannot establish success. Use the existing controller status and Storage recovery routes for reconciliation.

M10 readiness is an advisory projection over exact candidate identity, dynamic obligations and supported
receipts. Use an explicit `--ci-run RUN_ID` only for one authenticated read-only GitHub observation;
it distinguishes source/fixture review from release, native, lifecycle and Owner evidence;
`READY FOR SCOPED OWNER REVIEW` never grants execution authorization. See the [Increment E runbook](qualification-e.md).

**Source implementation only · UNVALIDATED**. Existing approval, profile, lease and production boundaries apply.

## Investigate an existing result

Use [Debug one attempt](debugging.md) to distinguish a first failure from a later retry.
[Contracts and resilience](resilience.md) explains the fixed examples and owner boundaries.
See the [B and C qualification handover](qualification-bc.md) for separate acceptance criteria.
