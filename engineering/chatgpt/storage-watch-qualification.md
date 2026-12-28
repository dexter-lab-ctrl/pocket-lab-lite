# Storage Watch · independent Codex qualification and corrective finalization

**Draft [PR #679](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/679) · branch `feat/dev-storage-contextual-notifications` · unvalidated**

Use one primary Codex agent. Work against the actual current GitHub head. Verify the head and tree before relying on this file. The starting main commit was `b7a66493767f2d7e8101f4b787104c9a87478981`, tree `73fa8cee3507313f48ca4805e32b39531812de05`. The PR ledger identifies the published checkpoints. Carry forward corrections on this branch only under the Owner's instructions. Preserve unrelated work.

The authoring session supplied source only. Treat every local, native and hosted gate as unvalidated until independently evidenced. No production access, protected qualification enrollment, live lifecycle, reservation manipulation, timer change, auto-installation, cleanup campaign, merge, release or deployment. Recommendation 7 stays separate.

## Evidence and decision model

Maintain a private ledger, timestamped checkpoints, bounded transcript, measurements and final report outside the checkout. Record command, source head/tree, host class, fixture identity, UTC start/end, exit, counts, skips, evidence digest, limitation and corrective commit per gate. Use PASS, FAIL, BLOCKED, UNAVAILABLE or UNVALIDATED with evidence. Distinguish source review, simulation, compilation, local OS acceptance and operator-observed display. Preserve the previous history when appending updates to the draft. Publish only sanitized results.

### Q0 · Reconcile and contain

1. Read root AGENTS.md, current PR metadata, [canonical guide](../../docs/development/developer-storage-lifecycle.md) and actual code. Capture `git status --short --branch`, `git rev-parse HEAD HEAD^{tree}`, remote branch and PR head. Identify unexpected divergence and preserve other changes.
2. Record tool availability, local filesystem and inodes. On the Dev-PC measure guest and real Windows backing capacity independently. H: is a site-specific historical clue only. Confirm the current mapping. Keep all fixtures private, bounded and disposable. Preserve the installed Observe timer, existing Insights cache and live R01 accounting. No real producers, NAS or protected host work.
3. Use repository-pinned tools and an isolated checkout. Document missing prerequisites. Do not relax platform, identity, coverage, reporting or size gates to obtain a pass.

### Q1 · Focused contracts

```bash
task lite:dev:storage:watch:validate
task lite:dev:storage:watch:regression
task lite:dev:storage:terminal:regression
task lite:dev:storage:productivity:regression
task lite:dev:storage:policy:validate
task lite:dev:storage:p5:validate
```

Run changed-source syntax checks, YAML/JSON parsing, isolated Task quoting with spaces and adversarial inputs, and shell completion tests in available Bash and Zsh. Verify exact machine shapes, no hidden writes, no stdout decoration or new exit-code interpretation. Verify only the occurrence ID selected can be acknowledged. Reconcile the generated task catalog, VS Code tasks and menu ordering.

### Q2 · Integration and fault injection

Use isolated Linux/WSL2 ext4 fixtures, a deterministic clock, independent readers/writers and blocked native adapters. Demonstrate the following with actual evidence.

- Instrument manual and scheduled paths from the existing dispatcher. Capture the accounting commit, optional cache publication, coordinator release, Watch transaction, durable claim, adapter stub and token-bound outcome in order. Compare canonical result bytes and exits with Watch unavailable. Force rollback, stale source, insufficient time, busy ledger, cache failure, unavailable R03 and absent P3. Ensure no notification-induced retries of P5 work.
- Exercise complete, partial, unknown and invalidated observations, routine conservative peaks, same and changed source/policy, three-day growth and an incomplete seven-day data set. Check attribution and exact reservations across volume, guest, inode and destination boundaries. A missing dimension must never establish recovery. Demonstrate same-source recovery and a fresh recurrence after acknowledgement.
- Exercise private member alias, ownership, wrong parent, symlink, mount boundaries, hot journal, oversized sidecar, invalid page/schema/application ID, interrupted commit, full storage, 64 open conditions, 512 events and 256 delivery records. Use disposable databases only. Verify active and uncertain evidence survives retention pressure. Confirm R01 pages advance across Watch and Insights publication, retained members rebase, and an unknown sibling remains visible.
- Simulate simultaneous claims, an interrupted adapter outcome, denial, missing interop, timeouts, cooldown, expiry, disabled and switched adapters. Check that only pre-submission deferrals retry and no burst occurs after opt-in. Test a signed-off helper installation in an isolated environment before trusting registration, dependency lookup and host ACLs.
- Inspect current task definitions and run the existing safe synthetic lanes `task lite:dev:storage:regression`, `task lite:dev:storage:p2:regression`, `task lite:dev:storage:p3:regression`, `task lite:dev:storage:p4:regression`, `task lite:dev:storage:p5:regression`, `task lite:dev:storage:p5:r03:regression` and `task lite:dev:storage:p5:r04:regression`. Map actual R01–R05 coverage and record exclusions. No live or enrollment task is implied.

### Q3 · Resource and terminal evidence

Measure a cold and warm fixture series. Capture process CPU, elapsed time, peak RSS, SQLite page count, database and journal high-water bytes, retained row counts, query latency and bounded adapter nonresponse. Include a filled store and simultaneous users of the same workspace. Compare Observe and CLI overhead against the base checkout and report distributions, storage deltas and missing samples. Confirm the 4 MiB cap and quantify journal overhead on target filesystems. Review the proposed limits before accepting them.

On the actual Dev-PC, restrict live access to ordinary read-only commands. Review Overview, Doctor, Insights, Alerts, history and notification status. Confirm native absence is visible. Use PTYs for rich, plain, narrow, no-color, arrow and numeric review, EOF and cancellation. Exercise invalid input and missing optional dependencies. Do not create sample incidents in the developer workspace.

### Q4 · Optional desktops, separate approvals

Follow the platform-specific build and operator instructions in the canonical guide. The manual workflow `storage-watch-native.yml` is a build/parser lane only. A new workflow may require default-branch availability before dispatch. Run its equivalent locally where necessary. Record SDK/runtime versions, dependency graph and reviewed artifact digests. Generate native dependency locks only through the actual supported toolchain if required. Never fabricate lockfiles.

| Evidence lane | Required observations |
|---|---|
| Linux desktop | Confirm same-user session owner and server information, missing service and headless fallback. Capture acceptance independently from visible UI |
| Windows | Establish trusted install and dependency ACLs, real current-user identity, register/status/unregister, denied settings and bounded response |
| WSL2 | Test actual interop in each available distribution, drive mapping, host session, missing socket, bad pin, untrusted path and absence of a second channel |
| macOS | Confirm signed app identity, explicit authorization, denied permission, clean exit and inert interaction |

Only an operator-approved disposable profile may register, authorize, enable or send a synthetic test. Use the fixed `test` payload and the approved channel. For a helper-only host use the canonical bytes from `storage_watch_native.payload("a"*64, "test")` over binary stdin to the reviewed helper's `send` action. No arbitrary command arguments. Disable and unregister the disposable setup afterward. Record unavailable platforms honestly. Neither parser success nor adapter acceptance proves a visible notification.

### Q5 · Documentation and final gates

Make new source paths Git-visible. Regenerate through the canonical pipeline. The full docs task already runs the Codebase Map projection last. Repeat that projection after any subsequent tracked-source change and before checks.

```bash
task lite:docs:generate
task lite:docs:codebase-map:generate
task lite:docs:codebase-map:check
task lite:docs:check
task lite:check
git diff --check
```

Preserve the strict browser projection size cap and complete source census. Fix actual generator inputs, never hand-edit generated outputs to conceal drift. Rerun affected evidence after every corrective change. Record final branch head/tree, local and remote agreement, exact-head hosted CI jobs, run IDs and dispositions. Do not reuse another head's results.

### Q6 · Owner review

Append a sanitized qualification ledger to PR #679. Identify remaining risks and provide the exact rerun point for any blocked lane. Separate CLI readiness from each desktop claim. Keep the PR draft/open/unmerged pending explicit Owner direction. Preserve local Watch and authoritative evidence. Rollback means disabling optional submission and returning to previously reviewed source through normal change control.
