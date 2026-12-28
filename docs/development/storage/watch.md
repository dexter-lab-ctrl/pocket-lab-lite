# Storage Watch

Use Watch to answer “what changed?” A quiet alert list can mean no qualifying transition, an absent store or incomplete evidence. Check Doctor as well.

```bash
task lite:dev:storage:alerts
task lite:dev:storage:alerts -- --history --days 7 --producer browser-tests
task lite:dev:storage:alerts -- --severity critical --format text
task lite:dev:storage:notifications:status
```

## From observation to alert

Only a published Observe result feeds Watch. Preview, an aborted transaction or a paused run cannot clear a warning. A deferred publication can still contain valid physical capacity. Opening, escalating, resolving and recurring each depend on evidence for the same condition.

| Example | Why it changes |
| --- | --- |
| Managed pressure | A complete high watermark can open a warning. Only a complete low result can clear it. |
| Coverage | A comparable loss after known coverage can warn. Initial incomplete accounting can stay quiet. |
| Growth | Three consecutive comparable daily samples must rise across at least the high-to-low interval. Three non-increasing comparable days can clear growth. |
| Producer recovery | A stopped or unsettled slot needs the matching terminal evidence. Time alone cannot resolve it. |

Review **state**, **freshness** and **occurrence**. To record that you have seen one issue, the explicit local change is `task lite:dev:storage:alerts:acknowledge -- --alert-id <FULL_CURRENT_ALERT_ID>`. Copy the complete identifier privately from the JSON listing. The acknowledgement records attention only. A later recurrence has its own identity.

## Delivery is optional

SQLite commits each transition and any eligible delivery together. Claiming the row precedes the native call. An interrupted attempt may be uncertain, so do not resend by assumption. Known pre-submission deferrals can retry on later eligible observations within one day. A daily timer may miss that window. Critical escalation can bypass cooldown. Configuration changes cancel waiting attempts without replaying history.

[Inspect the data model](../../generated/development/storage/data.md) · [Set up a desktop](notifications.md) · [Troubleshoot a quiet queue](troubleshooting.md).
