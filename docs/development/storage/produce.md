# Run a managed producer safely

Choose the job first. Preflight answers whether that producer appears to fit now. It never reserves space. The real producer repeats admission and can still refuse if another job started.

## 1. Match the producer

```bash
task lite:dev:storage:preflight -- --producer source-packaging
task lite:dev:storage:preflight -- --producer browser-tests
task lite:dev:storage:preflight -- --producer developer-tool-cache
task lite:dev:storage:preflight -- --producer qualification-controller
```

Use the applicable line. The controller check is advisory only and cannot start qualification. The docs Playwright suite has its own setup and admission. Its registry ID is outside the productivity preflight choices.

## 2. Read the decision

| Disposition | What to do |
| --- | --- |
| `proceed` | Reconfirm intent and scope. Let the producer take its reservation. |
| `proceed_with_warning` | Read each warning. Postpone large work if capacity is marginal. |
| `blocked` | Resolve the reported prerequisite or existing claim first. |
| `unknown` | Stop and locate missing evidence. |

R02 samples selected stage boundaries, which can miss a short-lived maximum. Missing, stale or incomparable samples leave the conservative full peak in force. The original reservation and terminal result remain the source of truth.

## 3. Start only the intended work

These examples are **producer choices**. Each writes to disk. Use one for an approved development job, never to test the handbook.

| Job | Task and prerequisites | Expected result |
| --- | --- | --- |
| Developer source package | `task lite:dev:storage:p4:source:managed` after Syft and private temporary-path checks | Retained developer archive, provenance and terminal evidence. No publication. |
| Mock browser | `task lite:dev:storage:p4:browser:managed` with the approved browser | Mocked run and protected reports. |
| Documentation | `task lite:test:docs` after browser preflight and the docs build prerequisites | A unique scratch tree owned by the wrapper, plus retained results. |
| Cache refresh | `task lite:dev:storage:p4:cache:regenerate` with reviewed `POCKETLAB_P4_TOOL_ID` and matching `POCKETLAB_P4_CACHE_INTENT` of `regenerate:managed-tool-cache:<TOOL_ID>` | Fresh supported generation, possibly external downloads. No retirement of the old one. |

## 4. Account for the result

```bash
task lite:dev:storage:p5:r02:status
task lite:dev:storage:p5:r03:status
```

Read the terminal outcome before considering another run. Producer-owned scratch can be finalized only after the owner proves it is disposable. Keep reports, failed diagnostics, active leases and their references. If finalization stopped, [investigate the exact slot](recover.md). For old protected output use [artifact review](preserve.md).

[Producer ownership and authority](../../generated/development/storage/producers.md) · [Operations reference](../../generated/development/storage/operations.md).
