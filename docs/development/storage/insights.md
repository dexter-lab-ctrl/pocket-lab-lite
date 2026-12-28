# Read seven-day insights

Use Insights when a checkout seems to grow between builds. It reads existing observations without running another inventory.

```bash
task lite:dev:storage:insights -- --days 7
task lite:dev:storage:insights -- --days 3 --json
```

## Compare like with like

Choose one to seven UTC days. First check `missing_days`, observation count and issues. The optional history holds at most 84 compact rows within 128 KiB. A current SQLite-backed Observe sample may supplement it. Matching run identities are reconciled.

A delta needs two non-null measurements at different instants, with consistent workspace, platform, configuration, policy and source head/tree across the window. A branch update can invalidate comparison. A shorter matching window can be more informative.

!!! example "Illustrative comparison"
    Monday has complete managed allocation. Tuesday has only a lower bound. Wednesday has a complete value on a different tree. You cannot conclude that the missing bytes were reclaimed or that growth stopped.

Physical, guest, source and managed deltas are separate. CPU and elapsed totals cover measured runs only. Inspect scheduled publication counts, producer high-water samples and settlement issues before interpreting overhead. Missing samples stay missing. Never backfill them by editing JSON.

[Watch growth rules](watch.md) require stronger continuity than a two-point delta. [Data ownership](../../generated/development/storage/data.md) explains which records can settle work.
