# Qualification increments B and C · source ledger

## BC0 · starting point and acceptance boundary

GitHub main `7dfa66dbddb56830795c2dfeb1c7013a64fc3887`, tree `4ffc871a957a36a0ce26fb3290f73ec99347a582`, is the squash of #682 on #681 (`911bf91a33c88c1e9f1ef25515d5f06df122f7a5`). The old branch head is historical. Accepted A covers managed preparation, reservation settlement and P4 cleanup with evidence retained. Execution stayed BLOCKED with unresolved base_dir/runtime roles. No services started or clean single full Lite exit established. A cleanup retry before start has narrow authority. Neither the reported service restart nor profile mismatch is resolved here.

## Integration and test contract

| Requirement and owner | Existing fact and gap | Extension and negative fixture | Later proof |
|---|---|---|---|
| M04.1 controller and assurance_contract | qualification-run v2 has run_id, candidate_sha, phase, cleanup and optional proposal. Cleanup can succeed after a block | Exact private receipt, keep prior status and missing authority distinct. Reject foreign run | Q1 compare status and history |
| M04.2 Playwright and API | JSON spec.id, project, retry, steps and attachment names. No guaranteed edge through Caddy | Use scoped attempt and opaque references. Never parse HAR or replay bridge proof | Q1 compare two attempts |
| M04.3 API, OPA and harness | Signed challenge, purpose, target, principal and policy remain server owned. Harness audit correlation can denote a session | Fixture-only explicit request association. No grant or session material. Missing decision stays unknown | Q1 negative transport and policy |
| M04.4 nats_bus, worker, agents | v2 id/event_id, trace_id/correlation_id, data.command_id, generation. Delivery metadata and ACK are independent | Test compact and legacy envelopes, reordering and ambiguous parents. Supervisor evidence limited to owner observation | Q1 event and projection receipts |
| M05.1 validation_evidence, Playwright, isolated, security and controller | v2 commands, Allure-compatible command results, JSON and JUnit, v1 isolated manifest, unified security 1.0.0 and actual run receipts have different coverage | Normalize in memory. Reject malformed, missing, aliased or mixed evidence. Preserve failures | Q2 actual formats and privacy |
| M05.2 results and history | CI checkout may differ from PR head. Reports can omit tree, fixture or attempt | Require explicit comparable scope, retain first result. Fixed advisory recipes only | Q2 and Q3 |
| M06.1 API, NATS, SQLite, UI and A | Existing OpenAPI, operation-event, OPA negatives, migrations and projection consumers are authoritative | Exercise denied and valid sequences, replay, stale evidence and newer writes with independent oracles | Q4 |
| M07.1 isolated candidate owner | Existing full run restarts API, worker, agent and broker and arms one private PUT 503. No independently authorized per-action command | Observe existing owner scenarios. Use only synthetic transitions for separate cases and unknown ownership | Q5 and Q6 |
| BC3 catalog, planner and portal | Task wrappers, route policy, assurance_reference, Graphviz, Codebase Map and CI own discovery | Closed routes, source-derived tables, diagrams and drift tests. Preserve 10 MB budget | Q7 through Q9 |

Source census at BC0 covers 31 tool definitions, 51 scenarios and four profiles in security/assurance. Counts describe definitions only. The isolated guide gives a temporary-directory example. Source uses the platform temporary root and an optional evidence override. Use the owning receipt, never guess a device or scan temp. P2 retention, P3 custody, P4 process visibility, P5 full peak, R01 uncertainty, R03 recovery, R04 claims and Observe stay with their owners. There is no new producer or persistent index.

#663 C05 prior candidate, C06 startup and recovery, C08 second phone, C09 live projection, C10 performance and C11 historical CI remain separate. M08–M10, physical targets, release and activation stay outside scope. The PR records exact forward commits and trees, including this file's enclosing commits. Every new test, command, generator and gate is **NOT EXECUTED**.

## Publication checkpoints

| Point | Commit | Tree | Source disposition |
|---|---|---|---|
| BC0 | `711493242311c3eafdd9a0dbac94a0564070f31f` | `613e90c838f32dd3b5044843002ffd0a77022398` | SOURCE IMPLEMENTED · NOT EXECUTED |
| B1 · M04 | `8dde6693475c146d46bdd57c05ef9467cf1bdacc` | `5d5d21cad03e1642e508eab9f9972d89cd829192` | SOURCE IMPLEMENTED · NOT EXECUTED |
| B2 · M05 | `f828990fa97cac5ba6094da3549d6ed6972f0a49` | `c86b6fc0381c4c9656e00e96da3ad6ec76139d83` | SOURCE IMPLEMENTED · NOT EXECUTED |
| C1 · M06 | `19abe32764a25cd7b6e7de71efe5db6151870581` | `8c35c960ff153495804ebe63dd429abfffdbc581` | SOURCE IMPLEMENTED · NOT EXECUTED |
| C2 · M07 | `e0c9eea3a57ef3e3ced5e6c8a268e768e47fdd72` | `8f558ba8c788a4631bbdf69e007c681283406a8a` | SOURCE IMPLEMENTED · NOT EXECUTED |
| BC3 · tasks and CI | `d89bbacd2c5414387bf706a06b5c42ef2671996a` | `f47bf0716bd9bcf35984446dbecfc9439ac67dbd` | SOURCE IMPLEMENTED · NOT EXECUTED |
| BC3 · JUnit linkage | `5355fa35d92d182389efbacf3046fc250139d099` | `e7179d004c61b3fa2ceca7df0354104f5e00de63` | SOURCE IMPLEMENTED · NOT EXECUTED |

The enclosing documentation and integration commit is recorded on [PR #683](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/683). The [handover](../../docs/development/assurance/qualification-bc.md) maps Q0–Q9 to tests and evidence. The ledger describes source scope only. Original A history and #663 operational evidence are unchanged.

- **B1** · The typed attempt, policy consumer, event, projection, browser and owner adapters expose partial traces. There is no always-on proxy, API or worker capture. Native joins lacking source references stay unobserved.
- **B2** · Nine report selectors reuse in-memory projections. Only distinct receipts with complete comparable pins qualify for deltas. Legacy artifacts can remain incomparable. File custody requires Linux/WSL primitives.
- **C1** · Ten invariant mappings, deterministic sequences and real consumer fixtures. Optional JUnit metadata carries a bounded trace, original status, seed and prefix. No dependencies were added.
- **C2** · Nine fixed scenarios. Six have owner manifest keys. Three are fixture-only. No native per-action dispatch or new storage owner. Native effects and physical verification are deferred.
- **BC3** · Read wrappers, fixed regressions, planner and advisor, IDE tasks, CI registration, Graphviz model, Mermaid flows, references, Codebase Map links and learning pages. Regenerate only at Q7. Strict size and custody checks are unchanged. All new qualification is pending.
