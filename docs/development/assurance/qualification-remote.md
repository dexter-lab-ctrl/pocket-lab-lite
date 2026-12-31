# Qualify remote security evidence

**D5–D11 source implemented · unvalidated · Codex qualification pending**

Use one independent Codex Goal Mode session on the Dev-PC without subagents. Read the [advanced guide](advanced.md) first. Add these checkpoints to [the D0–D4 gates](qualification-d.md). Reuse compatible evidence only at its observed scope. All commands on this page are for later qualification. The runbook itself provides no device or effect approval.

## Q0 · Establish the candidate

Resolve the latest GitHub PR #684 head, tree and main merge base. Confirm the actual checkout of `feat/enterprise-qualification-harness-increment-d` in a clean isolated worktree. Record accepted prior scope separately. Check the managed Python environment, Node and Temurin pins, Task paths, tool provenance, current host, WSL guest bytes and inodes and independent backing reserve. Preserve held data, unknown accounting, reservations and private reports. Do not rely on future savings, a drive letter, an assumed distro or a new controller.

Start one private ledger with command, time, original exit, output summary, source, evidence reference, failure, correction and repeat. Keep checkpoints, resource observations and the session transcript outside Git. Never place credentials, addresses, local paths or raw captures on the PR.

## Q1 · Preserve D0–D7 and the original remote checkpoints

Run the focused task once and separate the results by the following original D5–D7 groups. Retain these earlier gate names in historical comparisons. The Q2–Q4 sections below extend them. Use the project interpreter and recorded Task environment for focused repeats.

```bash
task lite:dev:assurance:remote:regression
task lite:dev:assurance:remote:doctor -- --format json
task lite:dev:assurance:remote:plan -- --base main --candidate HEAD --suite deep --format json
task lite:dev:assurance:remote:plan -- --perspective S2 --scenario tls-identity-drift
task lite:dev:assurance:remote:status
task lite:dev:assurance:remote:report -- --format text
```

| Gate | Files under tests/dev | Expected evidence |
|---|---|---|
| Q1 · Scope | test_assurance_remote.py and test_assurance_plan.py | Exact source, closed intents, canonical suite overlap and all required views. Unknown targets, owners, applicability, policy or future versions fail closed. Verify one scenario appears once. |
| Q2 · Transport | test_assurance_remote_transport.py | Doubles only. Refuse collisions, foreign ownership, stale state, expired leases and changed identities. Confirm fixed forwards, authenticated TLS versus UI HTTP, terminal cleanup and retained uncertainty. No credential or actual SSH requirement. |
| Q3 · Fixtures | test_assurance_remote_fixture.py | Scoped non-Owner, exact objects, expiry and revocation, preparation conflicts, positive baseline, denied operation, unchanged state and interruption. Verify duplicate cleanup and preservation of unexpected generations. These results apply to memory doubles. |
| Q4 · Evidence and UX | test_assurance_remote.py plus M01–M09 regressions | Original failure and retry, role attribution, stale and foreign evidence, cleanup gaps, machine JSON, narrow text, Rich fallback, cancellation, completions and editor tasks. No connection, scan, provisioning or implicit approval. |

Use the following existing gates where affected. Retain the D0–D4 security and edge coverage, controller and isolated cases, private file custody and first-attempt evidence. Check applicable backend scenario, toolchain, worker, harness and proxy coverage under the original test owners. Review R01 incomplete observations, full-peak fallback, reservation failure, interruption, R03/R04 and the absence of new protected writes. Do not repeat enrollment or maintenance campaigns.

```bash
task lite:dev:assurance:regression
task lite:dev:assurance:diagnostics:regression
task lite:dev:assurance:invariants:regression
task lite:dev:assurance:resilience:regression
task lite:dev:assurance:security:regression
task lite:dev:assurance:edge:regression
task lite:dev:storage:regression
task lite:dev:storage:p5:regression
```

If a retained owner report exists, use the [fixed selectors](remote.md#choose-one-evidence-owner). Compare observed source, tool pins, revision, cleanup and coverage directly against its private owner. Document unavailable evidence without copying it between custody roots. Keep hosted, synthetic, isolated, physical and independent evidence separate.

## Q2 · D8 scoped observation tests

Confirm the managed venv and locked development dependencies on Linux or WSL2. Reuse the managed Temurin 17, Node, browser, Graphviz and OPA pins from Q0. Native macOS work is deferred. Stop for incompatible pins or insufficient peak, backing reserve or inodes. No system-wide tool change or new enrollment.

```bash
task lite:dev:assurance:doctor -- --lane product-review --base main --candidate HEAD --format json
task lite:dev:assurance:remote:plan -- --base main --candidate HEAD --suite standard --scenario authorization-resource-boundary --perspective S2 --details
task lite:dev:assurance:advanced:regression
```

Run the fixed product selection once for Q2–Q4. For a retained pytest report use the private option below instead of the last command. Keep each original exit and the exact failed assertion. Q2 covers prepared identity changes, Caddy namespace and proof handling, candidate mismatch, certificate failure and runtime adapter dispositions with doubles. Confirm the inventory, suite safety classes and registered contributors against source. Unknown roles and foreign child, registry, source, route or lease bindings must fail closed. Require S4 even when the plan filters to S2. Confirm no connection or live permission.

### Retain one product observation when permitted

Use an isolated, clean checkout with private, owner-controlled output and fresh pytest scratch. Confirm the fixed destination and its parents are free of symlinks, no file or writer exists there and storage permits the write. Defer capture on any uncertainty. Preserve previous receipts in their original custody. The ordinary task does not request an XML file. For a fresh capture only, use the existing M05 location.

```bash
(
  umask 077
  PYTEST_ADDOPTS='-o junit_family=legacy --junitxml=.pocketlab-dev/validation/pytest.xml' task lite:dev:assurance:advanced:regression
)
```

Keep that exit before reading anything else. Check that the file is complete and belongs to this run. Keep XML, private fixture failures and trace contents out of Git, CI artifacts and the public summary. Use its exact lower-case SHA-256 as DIGEST.

```bash
sha256sum .pocketlab-dev/validation/pytest.xml
task lite:dev:assurance:remote:report -- --report pytest --run DIGEST --details
task lite:dev:assurance:remote:status -- --report pytest --run DIGEST --format json
```

The fixed reader requires the same clean candidate. Check each product marker, M04 scope, before and after references, XML terminal result, first failure and cleanup. Missing evidence leaves a gap. Reject foreign source or scope and unsupported comparison. No product marker can establish live coverage. Keep the report with the original owner.

## Q3 · D9 disposable workflows

Review each assertion separately. Two Operators must see only their own approval. Check exact exception fields and expiry, one-use continuation, role and expiry rejection before invitation acceptance, no duplicate enrollment or audit effect, CSRF denial, logout and revoked-session readback. Require positive success and authoritative rows. Confirm preparation failure, cancellation and foreign ownership never authorize disposal. If quiescence fails retain the uncertain state. The initial identity setup is confined to the established private test fixture.

```bash
opa test security/policies/opa/pocketlab -r 'test_catalog_install_legacy_alias_operator_requires_exact_temporary_exception|test_app_resource_operator_install_requires_temporary_access|test_app_resource_viewer_and_auditor_fail_closed_for_mutation'
npm exec --offline -- vitest run src/lite/components/TrustedLifecyclePanel.test.jsx
task lite:lifecycle:mocked
```

Require all selected Rego cases to execute under the pinned evaluator. Check the desktop and mobile mocked lifecycle paths, denied activation, offline state, no credential persistence in the selected storage keys and no unintended write. Preserve visual and accessibility failures for review. Distinguish the test client, policy test and browser mock from a real login on a phone.

## Q4 · D10 isolated evidence

Reconcile the Q1 invariants and resilience regressions with the Q2 worker and admission cases. Require one durable terminal operation and event sequence after duplicate delivery, no cancelled queue effect, permit recovery, the actual newer SQLite row after refused recovery, and retention on incomplete cleanup. Review M07 invalid owner, role, workload, missing isolation, foreign root, missing process, mismatched report and budget refusals. A simulated interruption proves only its fixture property.

A real disposable run needs separate exact approval, the existing isolated controller, current process and private root ownership, the approved local broker and policy toolchain, stop limits and applicable producer reservation. Review existing evidence first. Only when independently eligible may the original owner use its registered `lite:photo-backup:candidate:full` workflow. Read its fixed retained manifest with `task lite:dev:assurance:remote:report -- --report isolated --run RUN --details`. Keep process replacement, broker probe, domain effect, measured resources, session revocation and cleanup separate. A historical report with no ownership extension leaves recovery unbound. If prerequisites are missing mark actual isolated execution deferred. Never substitute a phone.

## Q5 · Optional native L1 readiness

Default **OWNER_ONLY_DEFERRED**. Require fresh, separate approval for the exact candidate, test device, role, purpose, route, expiry, resource scope and permitted observations. Confirm independent device and artifact identity, effective managed alias and host-key policy, SNI, isolation as applicable, capability, current storage claim, physical reserve and phone health. Only the existing approved owner may establish the minimum connection and read bounded observations. Record whether connectivity was observed and whether teardown completed. No credential provisioning, automatic enrollment, host changes, broad scans, service interruption or fallback. If the owner cannot demonstrate the required binding, defer.

A historical physical candidate pair may contain staging, enrollment and recovery under a broader owner-equivalent role. Check its source snapshot, fixed component hashes, service roles, transport and preservation evidence separately. The physical pair command is outside Q5 and Q6. Neither a private forward nor the snapshot identifies the installed service or the approved hardware.

An approved observation must fit one registered PASSIVE or SAFE_ACTIVE route in full. Confirm current device, installed artifact, candidate, runtime and policy identity independently. Inspect ordinary S2 and signed S3 evidence only for their own roles. Require separate S5 physical proof, fresh permission before each effect and verified teardown. No broad mixed suite on the strength of a single filtered plan. If no exact path fits, defer.

## Q6 · Optional native L2 workflow

Default **OWNER_ONLY_DEFERRED**. Require a second exact approval following Q5. Review the registered operation and its actual reach. A mixed full suite can exceed the approved scope. Require a disposable owner, affirmative grant, exact objects, positive control, denial or invariant, before and after readbacks, correlated decision and worker receipts where applicable, resource bounds and confirmed cleanup. No live S4 preparer is introduced. No S6 experiment may touch the ordinary phone. If prerequisites are absent retain synthetic results and explicitly defer the live claim.

On interruption, stop. Reconcile the original run through its continuity owner. Preserve uncertain state and leases. Do not replay writes, force-clear or infer success. Record session revocation, process quiescence, fixture disposition and reservation settlement independently.

## Q7 · D11 integration, canonical docs and broad gates

Read back the fixed pytest, unified, controller, physical and isolated selectors only with matching retained evidence. Check first attempts, unknown metrics, unsupported versions and mismatched context. Exercise text, Rich fallback, narrow and JSON output, CLI options, editor tasks and inert completions. Reconcile P1–P5 before and after, including R01 unknown accounting, R02 full peak, R03 interruptions and R04 cross-workspace claims. Preserve all holds. Inspect the original backend/API, worker and harness gates for effects before execution.

```bash
task lite:api:check
task lite:test:e2e:mocked
```

The inputs are the Taskfiles, suite, scenario and tool registries, assurance schemas, Python declarations, guides, architecture metadata, IA and change-advisor rules. Use the established publisher for the assurance reference, manifest, light and dark diagrams and portal projections. Keep new paths Git-visible and the Codebase Map last. Verify a deterministic second generation, fingerprints, link anchors, offline assets, contrast, narrow displays, keyboard access and the existing 10,000,000-byte map limit. Record initial drift before regeneration. Include the advanced test symbols, source counts, diagrams and owner gaps. Never edit a projection by hand.

```bash
task lite:docs:generate
task lite:docs:assurance:check
.venv/bin/python -B -m pytest -q tests/docs/test_assurance_reference.py
task lite:docs:check
task lite:test:docs
task lite:check
```

## Q8 · Stop for Owner review

Correct only demonstrated scope defects. Keep original failures and revalidation linked. Publish forward on the same branch and report actual head, tree and exact checkout for quick-and-docs, isolated-devpc-qualification and ui-performance-qualification. Distinguish the hosted merge checkout. Update the PR, badges, scope ledger and private final report with source, fixture, Dev-PC, hosted and physical dispositions. Record any blocked measurement or unsupported owner. A wider P7 assessment needs separate rules of engagement and explicit scope. No M10, merge, release, deployment or operational activation.

Report each level, pack and perspective in one private ledger with the candidate and exact tree, environment, tool versions, resource report, sanitized transcript, command exits, original failures, corrections and revalidation. Maintain checkpoint notes and one private final report. Verify required jobs at the corrected head, distinguish hosted merge refs and record any unexecuted or blocked gate. Public updates contain only bounded scope and disposition. P7 requires separate reviewed rules of engagement and explicit Owner authorization.
