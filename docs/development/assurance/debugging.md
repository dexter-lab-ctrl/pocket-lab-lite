# Debug one qualification attempt

A browser assertion failed. Did the worker receive the command twice, or was the screen waiting for an update? Start with the reports that already exist. [Doctor](index.md) describes local prerequisites. [Plan](planning.md) recommends lanes. The [controller contract](contracts.md) records a proposal. This page explains what happened during an observed attempt.

## Five minutes with an existing report

1. Run `task lite:dev:assurance:results -- --report playwright --format json` from the repository root. Look at `meta.receipt`, `meta.commit`, the target and missing pins. A missing file returns an unavailable observation. No browser starts.
2. Use `task lite:dev:assurance:failures -- --report playwright`. Copy the digest of the report and the case from one failed row. The case groups a spec and project. Attempt 1 means Playwright retry 0. A report digest is a local selector and changes when the report changes.
3. Substitute those two values for REPORT and CASE below. Inspect one attempt at a time. A changed report must be selected again.
4. Read the suggested Doctor route. Check the private HTML report only under the existing evidence owner's permissions. The attachment list reflects what the report references. Files may have expired. Never share the trace archive, browser state or screenshots by default.

```bash
task lite:dev:assurance:trace:explain -- --report playwright --run REPORT --case CASE --attempt 1
task lite:dev:assurance:reproduce -- --report playwright --run REPORT --case CASE
```

For a coordinated run, start with `task lite:dev:assurance:history`. Replace RUN and PRIOR with two retained controller IDs. Use the second command only with a distinct baseline.

```bash
task lite:dev:assurance:trace -- --report controller --run RUN --details
task lite:dev:assurance:results:compare -- --report controller --run RUN --baseline-run PRIOR
```

The read views have no export effect. Text works on pipes, narrow terminals and with NO_COLOR. JSON keeps the original status separate from the CLI exit. Exit 0 means a view was returned, including guidance and incomparable reports. Exit 2 means input or observation unavailable. Doctor also uses 1 for partial or blocked prerequisites.

## How the links work

[Layer fields and relationship rules](../../generated/development/assurance/reference.md#trace-coverage) describe possible links. Fields are scoped to a run, source, producer, case and attempt. Public references use opaque digests. A shared reference means two observations refer to the same identifier. It cannot prove that one caused the other.

```mermaid
sequenceDiagram
    participant T as Test
    participant A as API fixture
    participant B as Event bus
    participant P as Projection
    participant U as Consumer
    T->>A: Scoped request reference
    A->>B: Existing command reference
    B->>P: Recorded event identity
    P->>U: Observed revision
    U-->>T: Assertion on that revision
    Note over A,B: Missing decision or ACK stays unknown
```

This sequence illustrates possible fixture evidence. No browser-to-broker connection exists. A test can supply the common request ID from a fixture it owns. The API, proxy and OPA receive no new tracing header. A policy observation requires the actual decision association. Harness session identifiers and idempotency keys have different meanings and cannot substitute for it.

| Source | Observable here | Remains unobserved without additional owner evidence |
|---|---|---|
| Coordinated v2 | Run, candidate, cleanup, cutover and recovery checkpoints. A present proposal is checked against schema, run, source and content digest | Fresh authority, claim settlement, per-request or SQL history |
| Playwright | Case, project, result, retry, reported steps, duration and private attachment kinds | Cross-origin request, actual policy input, screenshot contents and individual assertion semantics |
| API, Caddy and OPA | Fixture request and policy references when supplied together | Native proxy transit, absent decision ID, proof or human approval |
| NATS and worker | v2 event aliases, legacy id, trace and command references, delivery count and explicit ACK double | Missing broker ACK, durable effect count from delivery alone |
| Agent and supervisor | Server-owned recovery scenario from an isolated manifest | Physical process health or device scope |
| SQLite and UI | Fixture operation IDs, event identity, observed generation and consumer assertions | Live database contents, projection freshness inferred from time |

Source times are UTC at second precision with unknown synchronization. Elapsed milliseconds use the same capture clock only. Reordered inputs retain observation order and resolve joins across the entire window. Multiple candidate parents remain ambiguous. A partial trace never authorizes another request.

## Read outcomes and compare runs

**Illustrative** · A first browser failure followed by a green retry contributes one case, two attempts, zero first passes, one eventual pass and one retry signal. This is insufficient evidence to call a test flaky. A second JetStream delivery can accompany just one audit mutation. Check the operation key and projection revision. Without a common field leave the question open.

[Adapters and reasons](../../generated/development/assurance/reference.md#adapters) list supported dialects. The validation manifest and Allure-compatible files describe commands. JUnit has no inferred retry order. When the existing pytest runner emits JUnit with the new fixture properties, use `--report pytest` on results and trace. Select the report digest and case from results. The reader rebuilds the bounded fixture timeline and refuses an inconsistent property. Its fixture run ID is distinct from the report digest. No timeline is inferred for a legacy case. Security summaries report observed counts without finding acceptance. File-based selectors use the existing validation directory with `playwright-results.json`, `playwright-junit.xml`, `validation-manifest.json` or optional `pytest.xml` and `vitest.json` when emitted there. Allure uses the local result UUID. The unified security selector uses the existing qualification ID. Supply only IDs from your own retained reports. Native file reads require the Linux or WSL descriptor and ownership primitives. Do not change file permissions merely to obtain a view.

The window allows 2,000,000 bytes per file, 512 observations, 32 rows per page and 128 trace nodes. Use `--page 2` to continue. An empty selection is not a passing gate. Redaction or malformed data, wrong owner, hard link, alias, unknown version, oversized input or expired processing budget can make the view unavailable. Look up the original protected report through its owner. No automatic search, cleanup, follow-up query or rerun occurs.

Comparisons require independent receipts and matching environment, tools, fixture, definition, configuration, profile and target. Legacy formats often lack these pins. A linked controller receipt can provide them. Specify `--compare-source` only for a deliberate cross-revision comparison. Record both sources. A hosted merge checkout may differ from the PR head. A skipped case is not a resolution. Review a retry before interpreting a duration change.

**Illustrative** · A missing module calls for Doctor on the owning lane. An unknown assertion needs evidence before attribution. A refused grant needs a separate owner decision. A delayed screen needs the observed generation, followed by [the consumer fixture](resilience.md). None of these outcomes warrants replaying stored credentials.

## Related owners

[Architecture](architecture.md) · [Storage](../storage/index.md) · [Security assurance](../../validation/security-assurance/README.md) · [Event flows](../../generated/development/knowledge/events-nats.md) · [Independent qualification](qualification-bc.md)
