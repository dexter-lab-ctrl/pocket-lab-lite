# Troubleshoot development storage

Start with the first failing boundary. Preserve the original report privately. If an operation might have changed an artifact, stop further work until the Owner can reconcile its receipt and journal.

```bash
task lite:dev:storage:doctor -- --json
task lite:dev:storage:help -- --search recovery
```

## What did you see?

| Symptom or reason | What it means | Next safe action |
| --- | --- | --- |
| `P5_ACCOUNTING_COVERAGE_INCOMPLETE`, `P5_ACCOUNTING_DEADLINE` | Some namespaces or proofs remain unresolved within the budget. | Read [preview and lower bounds](capacity.md). Wait for a normal continuation. |
| `P5_ACCOUNTING_STALE` or `P5_ACCOUNTING_INVALIDATED` | Prior proofs no longer establish the current total. | Compare the source and policy. Do not import an older ledger. |
| Partial R02 sample or full-peak fallback | Sampling missed a stage or the binding is incomparable. | Read [measurement status](produce.md). Keep capacity for the full peak. |
| `P5_PHYSICAL_CAPACITY_UNPROVEN` or `P5_PRODUCER_CAPACITY_UNPROVEN` | A required volume, path or inode reading is missing. | Verify the physical observation separately from Linux free bytes. Leave an unknown destination unused. |
| `P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE` | The assurance tool candidate is unavailable. | Restore the approved toolchain. Never substitute an unreviewed binary. |
| `P3_LOCK_BUSY`, `ACTIVE_LEASE`, `CONSUMER_REFERENCE_PRESENT` | Another owner or dependency protects the artifact. | [Review references](preserve.md). Wait for its owner. |
| `P5_RESERVATION_UNRESOLVED` or `P5_R04_SHARED_SLOT_BUSY` | Local or shared work is outstanding. | [Check both slots](recover.md) from the original workspace. |
| `P5_R03_FINALIZATION_MISSING` or source/policy mismatch | Terminal evidence or original authority cannot be established. | Preserve the owner, native checkpoints and current state. Stop for Owner review. |
| `P3_UNRESOLVED_OPERATION`, `P3_PRIVATE_OWNERSHIP_REQUIRED` or unsafe journal | A prior effect, path custody or recovery dependency is uncertain. | Keep the journal intact. Follow the exact original recovery protocol. |
| `P5_PAUSED` or `P5_SYSTEMD_UNAVAILABLE_USE_MANUAL_TASK` | Maintenance is paused or the optional user manager is absent. | Read [timer status](capacity.md). Respect the pause. Use a manual Observe only when appropriate. |
| `P5_STANDING_AUTHORIZATION_UNSUPPORTED` | No standing grant exists. | Return to review. Do not change policy to force Automatic. |
| Missing Rich, Zsh or IDE | Presentation or discovery is limited. | Use [plain text](terminal.md) or [CLI help](tools.md). |
| Insufficient comparable history | Missing observations, source change or no complete metric pair. | Inspect [dates and bindings](insights.md). Never manufacture samples. |
| `WATCH_CAPACITY`, `WATCH_INTERRUPTED` or `WATCH_UNSAFE` | Derived storage is full, interrupted or cannot be trusted. | Preserve private files and inspect the authoritative maintenance result. Never remove the journal. |
| No adapter, failed pins or missing interop | Session or helper identity could not be confirmed. | [Verify the full installation](notifications.md) and both launcher environments. Stay CLI-only. |
| Accepted but invisible | The adapter accepted submission. The OS may suppress the banner. | Check the exact user, Notification Center, focus and permission settings. Do not resend automatically. |
| Environment-partial qualification | A host capability or optional fixture was unavailable. | Record the exact skipped boundary and [scope](../../generated/development/storage/evidence.md). A different platform cannot prove it. |

## Escalate safely

Provide the task name, sanitized reason, time, producer, affected boundary, current source revision and what was already attempted. Keep exact occurrence and reservation records in the authorized workspace. Never post private paths, raw databases, approval material or credentials.

[Reason index](../../generated/development/storage/reasons.md) · [Data contracts](../../generated/development/storage/configuration.md) · [Watch regressions](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_watch.py) · [R03 retained-incomplete fixtures](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_dev_storage_p5_r03_retained_incomplete.py).
