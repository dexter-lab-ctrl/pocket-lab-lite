# Your first five minutes

Find out whether the checkout has a storage problem without starting a job. Use an existing [development environment](platforms.md) at the repository root. Nothing in this walk-through needs administrator access.

## 1. Find the overview

```bash
task lite:dev:storage
```

Choose **01** for cached status. Use **B** to go back or **Q** to leave. If a menu just prints and exits, use the commands below. Skip **03** for this tour. It requests a real Observe run and may notify the current user.

## 2. Ask what is known

```bash
task lite:dev:storage:maintenance:status
task lite:dev:storage:doctor
task lite:dev:storage:maintenance:preview
```

Status reads the last publication. Doctor checks the conditions behind it. Preview inspects a bounded set of current facts without committing an Observe result. Look for the scope, time, status and reason before comparing numbers.

!!! example "Illustrative finding, simplified"
    **Deferred** · `P5_ACCOUNTING_COVERAGE_INCOMPLETE`

    A browser report tree still needs proof. The verified lower bound might be small while the overall allocation remains **unknown**. Keep the tree. A later ordinary Observe can continue the work.

## 3. Decide where to go

| Result | Next step |
| --- | --- |
| Current and complete | [Preview the specific producer](produce.md). |
| No observation yet | Read [what Observe writes](capacity.md). No setup is necessary to finish this tour. |
| Blocked or recovery required | [Inspect the original job](recover.md). |
| A warning is hard to interpret | Search by code or [read the diagnostic guide](troubleshooting.md). |

```bash
task lite:dev:storage:help -- --search recovery
task lite:dev:storage:alerts
```

There is nothing to clean up from this tour. [Explore the commands](../../generated/development/storage/everyday.md) or [return to the overview](index.md).
