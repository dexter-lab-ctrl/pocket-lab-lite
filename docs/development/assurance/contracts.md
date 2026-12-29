# Reproduce a coordinated preparation

A run proposal answers which inputs must match. The controller's existing v2 manifest answers what
was staged. Its authority, service observations, promotion journal and cleanup receipt answer
different questions. A contract supplies none of those approvals.

## Before requesting admission

Use the exact clean Linux or WSL2 Dev-PC checkout with full history, a distinct local baseline,
the project virtual environment, npm installation metadata, Task, Git, Node, NATS server, Caddy
and OPA on PATH. Use ordinary developer settings without live harness switches, custom tool
overrides, P4 qualification transport or protected context. Keep the checkout under trusted
local control. Review both revisions before allowing builds.

```bash
task lite:dev:assurance:doctor -- --lane controller --base main --details
task lite:dev:assurance:plan -- --intent qualification --base main
task lite:dev:assurance:contract:describe -- --base main --details
```

Describe uses the qualification intent and explicitly elects controller prepare, even when
a change alone would require fewer checks. The plan's gate list remains intact. Use
`contract:describe -- --base main --export` under the same Task prefix for canonical stdout.
Review the bytes privately. Supply them on stdin to `task lite:dev:assurance:contract:check -- --base main`.
The check recomputes current identity and preflight, with exit 2 for a mismatch. A valid
comparison grants no authority. No command here saves a file. Avoid publishing exports.

## Explicit handoff

Only in a separately authorized disposable Dev-PC session, feed the reviewed bytes to the existing
controller using the project interpreter. Replace both placeholders with literal full commit IDs.
This form invokes the same prepare handler as the lifecycle Task without interpolating a free-form
argument variable.

```text
.venv/bin/python -B scripts/dev/lite/qualification_controller.py prepare --baseline-sha BASE_SHA --candidate-sha HEAD_SHA --assurance-contract-stdin
```

This is **producer work**. It creates a new private run, reserves the full peak, stages both Git
archives, builds assets, verifies backend packages and prepares disposable trust. Never use it as
a way to inspect a proposal. The controller picks a fresh run ID, private state and loopback ports.
It owns process cleanup and the 1,440-minute initial lease. The existing archive and build
timeouts and service list live in the coordinated runner. Reproduction preserves input identities.
Timestamps, ephemeral keys, ports and output archive digests can differ between genuine runs.

| Route | Coverage | Outstanding authority |
| --- | --- | --- |
| Coordinated controller prepare, standard new root and nested evidence | Optional stdin binding, existing P5 gate and R03 owner. Revalidation before start, candidate review and promotion allocation | Actual toolchain, capacity, trust and downstream Owner grants remain independent |
| Existing controller without flag, protected P4 cases, coordinated preflight | Legacy contracts unchanged | Existing workflows |
| Photo-backup isolated and Android, server assurance, UI, docs and release | Discovery and advisory plan only. Describe with a non-controller lane returns discovery only | Separate exact candidate, target and local or physical admission |

## Read the result

The proposal contains exact commits and trees, plan ID, tool and lock fingerprints, source fixtures,
resource floors and a digest of the previous workspace slot. Service executable content is compared
exactly when version strings are unavailable. The installed npm lock and selected Python distribution
metadata describe the environment. They cannot prove every installed byte. Time zone and locale are
unbound. No compatibility waiver is inferred.

The optional `assurance` in `qualification-run.json` links the proposal to the actual root, ports,
packages, reservation and shared claim by digest. The R03 owner retains the contract ID.
A different predecessor, stale source, changed package or missing required proof stops the bound
route. A second valid execution needs a new proposal after settlement. A failure following admission
can leave protected evidence and a claim. Follow [Storage recovery](../storage/recover.md).
Use normal controller recovery and cleanup. Never clear a slot, remove a checkpoint or retry
without the flag to work around a refusal.

The controller's own status and terminal receipts remain authoritative. A transient history summary
can disappear when normal cleanup removes the run. Neither a retained summary nor a plan proves that
an isolated run completed, that a device was exercised or that a release is ready.
