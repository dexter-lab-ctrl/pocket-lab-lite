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
