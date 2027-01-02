# Contracts and controlled resilience

A contract describes what a consumer can depend on. For example, a command can be delivered more than once. The important question for the commands view is how many acknowledged changes and audit entries were committed. A delivery counter alone cannot answer it.

## Follow an example

The [invariant registry](../../generated/development/assurance/reference.md#invariants) links each provider and test. The event example builds envelopes with the real bus, validates the operation-event schema, supplies a local ACK double and records the actual command attention change in a disposable migrated database. Its independent expectation is a set of acknowledged commands. For every step the commands revision must advance once per new member. An unknown command must leave it unchanged.

The session model starts with a malformed request, then a mismatched profile, one admissible signature, a replay and revocation. The oracle checks response status against session counts and audit events. A separate policy test checks that diagnostic fields cannot add capabilities. The migration example requires no partial receipt after a failed statement and one receipt after a successful migration and its replay.

Each bounded generated example uses a fixed seed, a required prefix and twelve additional choices. At most twenty transitions run, subject to a fifteen-second transition budget and the Task timeout. On failure, keep the first failing prefix and original exception. The prefix removes the unexecuted suffix. It does not claim the smallest possible input. A pytest property carries seed, case, scope, source, definition, sequence and trace identity when captured. A second property can carry a compact timeline up to 120,000 bytes. The JUnit reader retains its link and the runner's verdict. Repeat the exact test and seed in a fresh disposable fixture only after preflight.

## Read an experiment description

```bash
task lite:dev:assurance:experiments
task lite:dev:assurance:experiments:describe -- --experiment worker-restart
```

The [scenario catalog](../../generated/development/assurance/reference.md#experiments) documents the initial state, fixed action and required recovery. The commands above perform no fault. To inspect an already retained default isolated receipt, add `--run RUN --candidate REF`, using the actual run ID and matching local Git revision. A coordinated-runtime run may use an explicitly selected external evidence directory only when it is an existing or newly created final leaf owned by the current user, private, and free of an existing preflight report; the exact path is bound into the R03 locator before effects. Arbitrary, public, symlinked, or repository-internal nondefault paths remain unsupported. Ask the original owner for a sanitized summary. The catalog cannot accept custom paths.

**Illustrative worker interruption** · A replacement PID and a fresh heartbeat can support an owner recovery observation. They cannot establish application idempotency, durable ACK, final cleanup or P5 settlement. The original workload might have failed. Keep each finding. Only the [isolated candidate owner](../../validation/isolated-runtime-qualification-lane.md) can operate its fixed full sequence. There is no individual native experiment command. The node process, PM2 marker, broker and HTTP doubles exercise the fixture branches only.

**Illustrative newer write** · The simulation interrupts activation, retains the journal and checkpoint, and commits another SQLite change. A valid recovery request must still refuse the older image when the digest changes. The unchanged-image control uses the same recovery owner. Never force a restore, edit the journal or treat an already terminal journal as a new recovery proof. See the [trusted lifecycle ledger](../../security/trusted-lifecycle-t3-t5-execution-ledger.md).

## Stop and preserve evidence

A disposable fixture permits one action per trial. Existing owners retain native process, storage and recovery authority. Stop on uncertain source, lost permission, target or boot identity, unknown capacity, expired budget, failed steady state, unexpected mutation or missing teardown proof. No second attempt after an uncertain mutation. Preserve the claim and use the original owner and R03. An unreadable process is a P4 blocker. Neither the P5 Observe timer nor an old cleanup retry authorizes a new operation.

The [qualification matrix](qualification-bc.md) distinguishes synthetic evidence from physical, protected and live work. See [debugging](debugging.md) for reports and [contributing](contribute.md) to add a case.
