# P5 operational readiness — Observe scheduler correction

This note records the narrow source correction for the existing optional P5
Observe-only user timer. It is a candidate implementation note, not a claim of
operational activation or producer qualification.

## Scheduler contract

The scheduler remains disabled by default and uses the existing user-level
systemd one-shot service and daily timer. The service always invokes:

```text
maintenance run --mode observe --trigger scheduled
```

`ExecStart=` uses quoted executable and script paths so systemd preserves path
arguments. `WorkingDirectory=` receives the validated absolute path directly;
it is a single path directive, not a shell argument list. Quoting that value
makes systemd treat the quotes as part of the path and reject the service.

The timer does not grant execution authorization and cannot select Assisted,
Automatic, archive, retirement, quarantine, restore or recovery behavior.
The existing P5 accounting, reservation, R03 recovery and R04 coordination
fences remain authoritative. A failed enable rolls the private schedule flag
back to disabled.

## Regression evidence

The correction is covered by:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/dev/test_dev_storage_p5_scheduler.py
task lite:dev:storage:p5:regression
```

The rendered service and timer also pass the local `systemd-analyze --user
verify` check when generated from the current source. Enabling a timer still
requires an explicit, verified operational-readiness decision; this source
note does not activate one.
