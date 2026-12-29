# Review and preserve an artifact

Start with the record that owns the artifact. A large directory or old modification date cannot tell you whether a report is still referenced.

## Find the owner

```bash
task lite:dev:storage:inventory -- --namespace browser --json
task lite:dev:storage:history
```

Select an exact manifest and artifact privately. Use the repository-relative metadata path from the approved namespace. Set `POCKETLAB_STORAGE_MANIFEST` and `POCKETLAB_STORAGE_ARTIFACT_ID` only for the intended shell invocation. Then use `task lite:dev:storage:explain`. Clear temporary selections after review.

Check policy classification, retention, active readers or writers, reverse references, pins, evidence promotion, owner identity and recovery dependencies. A browser trace can be old enough for review while a summary still needs it. Stop for any hold, unknown member, changed source, mount alias or incomplete evidence.

## Read a plan

For an eligible review, `task lite:dev:storage:plan` also takes `POCKETLAB_STORAGE_ACTION`. Start with `review`. The exact plan identifies what would happen, which policy and source it depends on and when it expires. A supported action in a parser does not prove that a producer has that capability.

| Intent | Separate evidence to require |
| --- | --- |
| Preserve | Approved archive plan, destination identity, free space, custody, verification and receipt. Keep the original. |
| Quarantine or retire | A new exact action decision, current activation, no holds and fresh revalidation. Do not infer permission from archive success. |
| Restore | Proven archive lineage, approved target, no conflicting occupant and an independent restore decision. |
| Recover | Original operation and journal. Resolve the uncertain effect before any new operation. |

P3 approval and application are separate manager operations. These Task inspection wrappers do not apply plans. An Owner reviews the exact intent and manager-issued approval. Revalidate all bindings immediately before the effect. A refusal calls for a fresh review. An uncertain effect calls for recovery of the original operation.

Use the [decision flow](../../generated/development/storage/lifecycle.md), [schema directory](../../generated/development/storage/configuration.md) and [historical lifecycle record](../developer-storage-lifecycle.md). Preserve immutable receipts even if a derived history index is unavailable.
