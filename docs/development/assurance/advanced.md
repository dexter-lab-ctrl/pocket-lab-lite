# Advanced device validation

**Source implemented · unvalidated · independent qualification pending**

Start on the Dev-PC. Pick a single behavior, find the test that exercises it, and decide what evidence the actual device would still have to provide. D0–D4 supply the security and measurement readers. D5–D7 define the remote boundaries, memory models and transport. D8–D11 add product tests and readback within those boundaries.

## Try an access decision

Use the managed checkout from the repository root. These commands only read local source and prerequisites.

```bash
task lite:dev:assurance:remote:doctor -- --suite standard --scenario authorization-resource-boundary --details
task lite:dev:assurance:remote:plan -- --base main --candidate HEAD --suite standard --perspective S2 --scenario authorization-resource-boundary --format json
task lite:dev:assurance:remote:status -- --suite standard --scenario authorization-resource-boundary
```

Look for both S2 and S4 under `progression.cases`. The S2 filter narrows the view. The workflow still needs S4. The local product test gives two Operators their own pending approvals. Each can read the right approval. One must receive a refusal for the other's approval. The test reads both records and their continuation events again to catch an unexpected state change. That covers the approval service in a private database. Browser enforcement and a disposable native workflow remain open.

Use [the product table](../../generated/development/assurance/reference.md#product-evidence) to find the exact test symbol, scope, related experiment and missing proof. Follow the [component matrix](../../generated/development/assurance/reference.md#remote-cases) for canonical IDs, adapters, capabilities and control references. A test can exercise several properties. Count distinct scenarios only once.

## Choose the right perspective

| Level | Evidence route | What must still be established |
|---|---|---|
| L1 · Observation | S1 checkout and artifact, S2 ordinary Caddy TLS, S3 signed direct FastAPI, S5 approved physical owner | Bind the permitted route, role, source and runtime to a fresh observation. A physical identity needs the original device owner. |
| L2 · Controlled workflow | S4 scoped member and disposable domain object, plus any required L1 view | Prove the authorized baseline, exact negative control, durable state, expiry or revocation and cleanup. Native preparation is deferred. |
| L3 · Resilience | S6 private Dev-PC runtime under the existing isolated owner | Confirm process, root, broker, resource claim, recovery, terminal state and cleanup. Shared Android services are excluded. |

See [levels and perspectives](../../generated/development/assurance/reference.md#flow-levels), [control and state evidence](../../generated/development/assurance/reference.md#flow-product) and [independent readback](../../generated/development/assurance/reference.md#flow-boundaries). The [remote guide](remote.md) covers Dev-PC placement, managed transport, cleanup and official design references.

## What each pack can demonstrate

These examples describe authored assertions. The source table owns the inventory and current associations.

| Pack | Representative property | Remaining limit |
|---|---|---|
| Identity and access | Ordinary member sessions and approval ownership, with exact-state denial | WebAuthn and human ceremonies require their own evidence. |
| Fleet and invitations | A role-bound invitation is accepted once, followed by an unchanged enrollment and audit projection | Sequential fixture calls cannot attest a physical join or a delivery race. |
| Policy and approvals | Exact temporary scope, foreign fields, expiry and one-use continuation | Clock and resource contract are controlled in the fixture. Check the pinned OPA rules independently. |
| Command integrity | Redelivering the same domain operation preserves the durable terminal result and event sequence | JetStream recovery and business effects have separate receipts. |
| PWA and offline | In-process secure-cookie, CSRF, logout and stale-session assertions. Playwright checks offline lifecycle state and absence of a write. | A mocked desktop and an ASGI client cannot establish Android Chrome behavior or all cache contents. |
| Proxy and listeners | Product Caddy decisions, TLS failure handling and denial of management routes using doubles | Only a permitted ordinary client can establish the actual origin. A forward cannot establish peer exposure. |
| Source and artifacts | Candidate mismatch in qualification provenance and scope limits in the external adapter | An installed artifact and a registered app package each need independent evidence. |
| Durable recovery | The newer SQLite generation survives refused recovery in private state | Backup payloads, real migration and protected cutover remain outside this fixture. |
| Resource admission | A bounded queue rejects overflow, discards cancelled work and releases its permit | No load on a phone. Actual capacity and workload claims stay with their owners. |
| Evidence integrity | Foreign run, changed state, missing controls and XML failures survive interpretation | A digest identifies content. It cannot grant access or certify correctness. |

## Read an observation

1. **Source** includes the scenario definition, perspective, adapter and related assertion. `SOURCE_LINK_ONLY` says where to look. An unsupported association remains explicit.
2. **Memory** is a deterministic D6 model. **Product** means the original handler or contract was exercised in test scope. Read the linked property to distinguish a source assertion, transport double, private SQLite transition and desktop mock.
3. **Isolated** requires the original disposable owner's receipt. An observed restart or probe delivery leaves the business effect unknown unless its own durable result is available.
4. **Native** requires the correct approved device, installed artifact, runtime revision, route, role, permission, measurement context and time. Keep browser, management and physical evidence separate. **Independent acceptance** needs explicit review at that exact scope.

Use [the fixed report selectors](remote.md#choose-one-evidence-owner). For product XML, inspect the per-test baseline, accepted state, refused or repeated operation and after-state references. The fixture expects either an unchanged baseline or one intended transition followed by no further effect. Its M04 trace covers runner, assertion and cleanup only. The first XML failure survives another attempt. A missing trace, unknown cleanup or incompatible source prevents a complete observation. A partial test set cannot establish pack coverage.

For signed external suites, look for the matching child, lease, registry, parent, readiness and prepared identity before and after. Artifact, process and policy references come from the converged runtime observation when available. Unavailable facts remain unknown. The initial Smoke receipt alone cannot supply that pair. A lost lease or changed identity stops subsequent work. A historical observation cannot establish current connectivity.

The physical pair manifest identifies a staged candidate snapshot and an owner-equivalent qualification profile. Its component hashes, process custody and reverse loopback checks have meaning only for that historical pair. The reader keeps hardware identity and the installed service artifact unknown. The pair workflow includes broader operations and cannot serve as an L1 probe or an S4 provisioner.

For physical and isolated measurements, compare purpose, role, candidate, artifact, platform, device, method, fixture and workload. Review missing dimensions, raw owner disposition and cleanup first. Never combine readings from different runs to manufacture a complete result. Reported PASS applies only to the producing assertion. The consolidated reader leaves security acceptance at NOT_ASSESSED.

## Before any separately approved operation

The [qualification handover](qualification-remote.md) separates local checks from optional owner actions. The existing profile and approved operation must both fit the scope. A mixed suite cannot be reduced by a report selector. Keep signed management proof away from Caddy and the browser. Never supply an arbitrary endpoint, command, principal or report path.

Keep scanners, orchestration and evidence processing on the Dev-PC wherever supported. Android still spends CPU, memory, network and battery. Keep the one-heavy-operation rule, full peak, guest bytes and inodes, independent physical reserve and producer claim. Unknown accounting stays unknown. On scope change, cancellation, failed cleanup or uncertain effect, stop affected work and retain the original private evidence and reservation. Only its owner can reconcile the run. Never replay an uncertain write.

Keep credentials, local identifiers, raw traffic, captures and logs out of public reports. No new scanner, relay, live fixture route or change to Security Quick and Full is required. See [contributor guidance](contribute.md#deepen-an-existing-product-case) for extending coverage.
