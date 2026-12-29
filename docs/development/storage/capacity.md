# Monitor capacity and Observe

When Linux reports plenty of space but packaging still refuses to start, look at each boundary separately. A WSL2 guest can have free blocks while its physical backing volume is nearly full.

```bash
task lite:dev:storage:maintenance:status -- --json
task lite:dev:storage:maintenance:preview
task lite:dev:storage:maintenance:schedule:status
```

## Read the boundaries in order

1. Check **source** and **guest** free bytes and inodes. Many tiny files can exhaust inodes before capacity. A sparse file can have a large logical size and fewer allocated blocks. Hardlinks can refer to the same allocation.
2. On WSL2 check **physical host** freshness separately. Never infer that deleting guest files shrinks a VHDX. Compaction is outside this workflow.
3. Check **destination** only for work that needs it. `POCKETLAB_DEV_ARCHIVE_ROOT` identifies the configured local archive root. Missing measurement is unknown. An unset destination can be disabled. NAS needs separate qualification and activation.
4. Check **managed** coverage. `managed_observed_bytes` can be a verified lower bound. A null `managed_allocated_bytes` leaves the total unknown. Incomplete namespaces, changed revisions and expired proof budgets prevent a low-pressure conclusion.

## Understand the band

The [tracked policy](../../generated/development/storage/configuration.md) sets a high and low watermark. A high result can persist between them to avoid toggling on small changes. Only complete, comparable coverage can justify clearing pressure. Filesystem reserves, outstanding reservations and peak demand still apply below the high watermark.

## Decide whether to refresh

Read the existing timer's configured, available, enabled and active states. A loaded timer may never have fired. If a service is running or a producer holds the slot, wait. Do not create a second timer or add cron.

- For a deliberate one-shot refresh use `task lite:dev:storage:maintenance:observe` only after accepting ledger, history and possible opted-in [Watch](watch.md) effects. Re-read status. Deferred can be a normal bounded outcome.
- The optional `maintenance:schedule:enable` and `maintenance:schedule:disable` suffixes change the current user's existing daily systemd schedule. Defaults are off. Disable stops future starts, leaving an in-flight service alone. Without systemd, choose occasional manual Observe when appropriate.
- `maintenance:pause` and `maintenance:resume` change workspace state. Check why maintenance was paused before restoring it. Resume does not clear fences.
- Assisted can prepare plans requiring approval. Automatic is blocked without a supported standing grant. Neither mode is selected by the timer.

See the [scheduled path](../../generated/development/storage/maintenance.md) and [setup correction](../developer-storage-p5-operational-readiness.md).
