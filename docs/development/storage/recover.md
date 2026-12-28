# Investigate interrupted work

If a package build, browser suite or qualification controller disappeared, first determine whether the **original owner** can prove an outcome. Closing a terminal window does not release a reservation.

```bash
task lite:dev:storage:p5:r03:status -- --json
task lite:dev:storage:p5:r04:status
task lite:dev:storage:history -- --outcome interrupted
```

## Read the local slot

| R03 result | Safe interpretation |
| --- | --- |
| `none` or `completed` | Check for separate P3 operations and R04 claims before starting new work. |
| `active` | Leave the writer and its leases alone. |
| `terminal_ready` | A recorded result awaits settlement. Confirm original producer, source head/tree, policy, reservation and current custody. |
| `stopped_incomplete` or `unresolved` | Preserve owner, terminal, checkpoints, receipts and native evidence. Escalate any mismatch. |
| `abandoned` or `retained_incomplete` | Review the exact disposition receipt. Neither means successful production or physical deletion. |

For an authorized operator, `task lite:dev:storage:p5:r03:reconcile -- --reservation <EXACT_ID>` changes records. Only use the producer-specific supported path. The optional `--finalize-incomplete` is an explicit request for supported evidence, never a way to override missing proof. Browser ownership, a docs terminal checkpoint and a controller's native cleanup evidence cannot substitute for each other.

## Two different package failures

**Before effects.** The [abandonment assessment](../developer-storage-p5-r03-abandoned-reservation-disposition.md) needs a bound closure or the narrow retrospective no-effect proof, unchanged policy, quiescence and an unenrolled R04 workspace. Review `p5:r03:abandonment:status` then the exact proposal. A missing terminal alone is insufficient.

**After protected output.** A skipped software bill of materials can leave an immutable incomplete terminal, archive and provenance. [Retained-incomplete accounting](../developer-storage-p5-retained-incomplete.md) additionally checks allocation, holds and the matching active R04 transaction.

1. Inspect `task lite:dev:storage:p5:r03:retained-incomplete:status -- --reservation <EXACT_ID>`.
2. Only for an eligible assessment, request `p5:r03:retained-incomplete:proposal` with the same selection. Review the exact identity, evidence, lifetime and unused allowance.
3. Stop for a separate purpose-bound Owner approval. The protected execution requires `--proposal <FILE> --approval <SEALED_FILE>` on the retained-incomplete execute route. Changed or expired inputs require new review.
4. Verify the receipt and R04 history. Only unused allowance is released. The payload remains protected. R02 preserves the historical sample and rollover record before moving its latest slot. Do not re-create the old run.

## Two checkouts, one claim

An enrolled worktree can hold the domain slot while another waits. Compare the local marker and original workspace identity with the user-state domain. Never override `XDG_STATE_HOME` to escape a busy claim. Opt-in enrollment requires a clear local slot. An unenrolled checkout has no shared guarantee.

R04 passes through prepared, local publication, execution, pending settlement and completion. Interrupted stays non-terminal. For the owning operator, `task lite:dev:storage:p5:r04:reconcile -- --transaction <EXACT_ID>` follows matching local settlement. A replay outside history needs Owner review. Never edit SQLite, remove a lock or clear a slot by age.

[Coordination record](../developer-storage-r04-cross-workspace-coordination.md) · [Recovery commands](../../generated/development/storage/recovery.md) · [Reason codes](../../generated/development/storage/reasons.md).
