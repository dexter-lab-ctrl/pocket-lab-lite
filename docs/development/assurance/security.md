# Review a security run

Use the [security playbook](../../validation/security-assurance/README.md) for execution. These views never start a suite. A phone Smoke run alone supports [result history](debugging.md), without Dev-PC detail. Use an existing full qualification ID from private custody and a retained Standard, Deep or Adversarial child. The first command needs no evidence.

## Five minutes

```bash
task lite:dev:assurance:security:overview
task lite:dev:assurance:results -- --report security --run RUN
task lite:dev:assurance:security:overview -- --run RUN --suite standard
task lite:dev:assurance:security:coverage -- --run RUN
task lite:dev:assurance:security:findings -- --run RUN --page 1 --format json
task lite:dev:assurance:security:remediation -- --run RUN --baseline-run PRIOR --compare-source
```

1. Check the actual revision, receipt and cleanup. Match the unified manifest to its suite ID, revision, registry, counts, time window and checksummed private members. A local file digest detects substitution relative to its checksum. It cannot authenticate its author. Missing ownership, a foreign run or an oversized member means stop and consult the evidence owner. Never copy a hosted report into a local producer directory.
2. Read native suite status first. Configured describes a registry entry. A recorded version indicates presence during that run. Executed describes a tool attempt. Qualification requires independent acceptance. Duration zero differs from unknown. CPU, memory, cache age, DB freshness and battery can be absent. Use the follow-up for each tool. INSPECT_RESOURCE_LIMIT points to a timeout or output cap. CHECK_DATABASE_SCOPE means the version of the advisory database still needs verification by its owner. CONSULT_WORKER_RECEIPT points to separate phone evidence. Inspect failures, timeouts and unavailable versions before discussing overlap. Keep sequential heavy-tool policy, existing Trivy cache and SBOM handling and every mandatory gate.
3. Inspect observations. Registry membership alone contributes no evidence. A tool can exit successfully without observing an invariant. The [mapping](../../generated/development/assurance/reference.md#security-mapping) covers only selected local cases. Unobserved checks, indirect results and missing manual evidence cannot earn PASS. A failed observation stays visible. No score or ASVS certification follows.
4. Compare native count, the producer's correlated count and diagnostic groups. Contributors retain native IDs and the producer's normalized severity and confidence. Original provider score and exploitability may be unknown. M08 reads pre-correlation records, retains conflicts, and never reconstructs a credential. Use `--tool bandit`, `--severity low` or `--case GROUP`. Pages contain up to 32 contributors.
5. Investigate one issue. For example, two providers may identify one CVE on the same declared package version and manifest. This is an overlap at manifest scope. An unknown dependency path, DB revision or target prevents absence claims. A missing tool cannot establish a fix. Source comparisons require explicit opt-in, linked clean source pins, matching rules and complete supported static parsing. RESOLVED here means absence at the same rule and coordinate. Check movement and behavior separately.

## Private review

Keep the note with the existing private evidence owner. No database update occurs. The [review schema](../../generated/development/assurance/reference.md#schema-review) describes canonical JSON on stdin. Use `security:remediation -- --run RUN --review` with a redirected private note. Use `--baseline-run PRIOR --compare-source` to review a fix originally scoped to PRIOR. Select its group and binding from findings. Store the binding in scope. Start with UNDER_REVIEW and null previous. For each successor use the preceding history ID (SHA-256 over canonical JSON of the scope and event as a two-element array). Keep earlier events unchanged. Only opaque reviewer and evidence references belong here. This is an unsigned proposal with no trusted reviewer authentication or approval.

Use a specific reason and a separate affirmative evidence reference for excluded versions or disabled features. A compensating control goes to EXCEPTION_PROPOSED. A deadline is mandatory for either and for deferral. Expiry or incompatible new evidence reopens review. For a proposed change, identify the exact corrective commit and the validation manifest digest with distinct positive and negative command case IDs from M05. An eligible retest must show absence and both cases passing on their first attempts with stable per-command pins on the corrected tree. A manifest-wide revision alone cannot prove both commands ran against that checkout. The owner must still assess test relevance, moved findings and any recurrence. For a subsequent candidate, add `--resolved-run FIXED` alongside `--baseline-run PRIOR --compare-source` and point `--run` at the later report. REGRESSED requires a verified intermediate absence followed by the same coordinate in a comparable report. The exact private validation index for FIXED must remain available. Otherwise retain the original note and reassess. A proposal does not silently follow a changed artifact. No suppression, risk acceptance or release effect.

## Local interchange

`task lite:dev:assurance:security:sarif -- --run RUN` writes only JSON to stdout. Review locally. SARIF 2.1.0 includes bounded tracked static locations, tool-qualified rules, a generic message and a partial fingerprint. Unsupported, unbound, runtime and sensitive findings are omitted with a count. No CI upload. The existing [remediation playbook](../../validation/security-assurance/14-findings-remediation.md) owns follow-up.
