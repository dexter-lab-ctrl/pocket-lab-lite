# Choose checks for a change

Use a local base and candidate. The default compares HEAD~1 directly to HEAD. There is no fetch,
implicit merge base or moving remote. Give full commit IDs for a review you need to repeat.

```bash
task lite:dev:assurance:plan -- --base main --candidate HEAD --intent qualification
task lite:dev:assurance:plan -- --base main --intent release --details
```

Use `development` for a short list with wider obligations. `qualification` retains mandatory local,
security and isolated gates. `release` adds packaging and separately approved live work. Always retain
the hosted jobs. A required lane marked deferred still needs its prerequisites and authority.

## Read the reasons

- A button change reaches Vitest, stories, responsive mocked desktop/mobile, accessibility and visual checks. Shared tokens broaden the plan.
- An endpoint change reaches backend, OpenAPI, consumer contracts, parity and the mocked UI.
- A worker acknowledgement change reaches runtime diagnostics, contract checks and isolated recovery. Only actual results show whether reconnect and retry worked.
- A SQLite migration adds restore and restart obligations. An OPA or identity change adds authorization negatives and security review. Keep the full gate.
- A storage view change stays focused. Admission changes add producer and controller dependencies. Never start a live P5 campaign from a recommendation.

## Reproduce a selection

Use `--export` for the closed canonical plan on stdout. Feed that same byte stream to
`task lite:dev:assurance:plan:check -- --base main --intent qualification` with matching options.
Normal JSON adds a separate observations array. Free bytes, observation time and renderer never enter
the plan ID. No report is persisted by the CLI.

The planner uses committed objects only. Dirty and untracked work is provisional. Ignored material
is excluded and preserves the full gate. Missing history, unresolved routes or unsupported paths
broaden the recommendation. Both rename paths participate. A projected path is a public rule prefix,
never a changed filename. Missing comparable measurements mean cost is unknown. A successful comparison
proves consistency only. Run the existing admitted route separately.
