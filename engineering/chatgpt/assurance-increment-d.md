# Increment D source ledger

**SOURCE IMPLEMENTED · UNVALIDATED** · [Draft #684](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/684) · `feat/enterprise-qualification-harness-increment-d`

Single primary implementation session. Tests, CI registration and independent qualification are **AUTHORED / NOT EXECUTED**. This ledger records source scope only. No private report, device details, measurements, qualification transcript or generated evidence are stored here.

## Implementation history

Checkpoint | Commit | Tree | Scope
---|---|---|---
D0 | [bbebd967a055820b9086adc3ad592babbefeccb6](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/bbebd967a055820b9086adc3ad592babbefeccb6) | `e2287ff1edc1038142be8b58370641f9122b4f59` | Merged #683, parent #682
D1 | [3646773641083a63e73b3c003c275624d28a1c10](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/3646773641083a63e73b3c003c275624d28a1c10) | `0b4432568793d1ce86762bdbe43c07dbeb8a5c95` | feat(assurance): bind security findings, control evidence and private review proposals
D2 | [6aa1642041e780198221d4be64468ecedaacd2b4](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/6aa1642041e780198221d4be64468ecedaacd2b4) | `cadc3eb42f30cb88b26584151890ea252da4ffbc` | feat(assurance): expose bounded security review, cost and coverage views with synthetic tests
D3 | [6b1739c30f49b6688b9ebfd585b8429dd84aa25a](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/6b1739c30f49b6688b9ebfd585b8429dd84aa25a) | `bc8de7baf64fdaa149e8513f99fb43366049aaf8` | feat(assurance): project edge capabilities and matched Android and browser measurements


D4 is the commit introducing this record. The PR history records the enclosing commit and tree after publication. See the [ledger history](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commits/feat/enterprise-qualification-harness-increment-d/engineering/chatgpt/assurance-increment-d.md). All D commits are forward changes on one branch. D0 is the existing base.

## Scope carried forward

The #681 portal provides the publishing and diagram model. #682 supplied planning, Doctor and bounded controller prepare and settlement. #683 supplied trace, results, invariants and inert experiments. The accepted #683 candidate and its squash share a tree. Prior evidence stays in its original scope. The local Java pin issue, local controller linkage, coordinated execution and physical qualification remain separate. No #663 or M10 closure.

## Requirement and evidence matrix

Paths below use [developer scripts](../../scripts/dev/lite/), [schemas](../../contracts/assurance/), [developer tests](../../tests/dev/) and the [Lite task owner](../../tasks/Taskfile.lite.yml). Command suffixes follow `task lite:dev:assurance:`. Q numbers refer to the [independent runbook](../../docs/development/assurance/qualification-d.md). Every implementation row has status **SOURCE IMPLEMENTED** for the described scope. Every verification row is **AUTHORED / NOT EXECUTED**.

| Scope | Reused owner and source change | Task and later evidence | Limit |
|---|---|---|---|
| M08 3.1–3.2, D1/D4 | security_assurance.py unified 1.0.0 and security_assurance_toolchain.py checksum set, assurance_inputs.py descriptor custody, M05 adapt in assurance_security.py | security:overview, security.schema.json, test_assurance_security.py and [producer tests](../../tests/backend/test_lite_security_assurance_toolchain.py), Q1 | Fixed Dev-PC child suites. Smoke and phone summaries remain with their owners. Unbound older members cannot prove a retest. |
| M08 3.3, D1/D2 | Pre-correlation rows, static coordinates and package aliases in assurance_security.py | security:findings, contributor and conflict fixtures, Q1 | Group at the exact known scope only. DB, dependency path and reachability can be unknown. |
| M08 3.4, D1/D4 | [Existing registries](../../security/assurance/), threat controls and assurance_controls.py, ASVS 5.0.0 | security:coverage, manual and stale fixtures, existing [scenario contract](../../tests/backend/test_lite_security_assurance_scenario_contracts.py), Q2 | Three selected applicable associations. No certification or extrapolation. |
| M08 3.5, D1/D4 | assurance_review.py, review.schema.json, M05 validation v2 and stable command pins from validation_evidence.py | security:remediation, expiry, mixed identity, recurrence and moved-location cases, Q2 | Unsigned chain supplied privately. Only applicable static absence plus referenced cases can support scoped verification. No Owner exception authority. |
| M08 3.6, D2/D4 | assurance_security.py tracked regular blobs and sarif.schema.json closed local subset | security:sarif, bounds, unsupported fields and path fixtures, Q2 | Explicit stdout only. No external delivery or activation. |
| M08 3.7–3.8, D2/D4 | Existing tool budgets, versions, exits, observation states, per-tool follow-up, Change Impact Advisor and M01–M05 navigation | security:regression, test_assurance_plan.py, [review guide](../../docs/development/assurance/security.md), Q3 | No inferred cache freshness, savings, scanner installation or policy change. |
| M09 4.1–4.2, D3 | assurance_catalog.py, assurance_doctor.py and assurance_edge.py. Separate collector, server, renderer and secondary roles | edge:matrix, edge.schema.json, test_assurance_edge.py, Q4 | Configuration and retained evidence never grant access. |
| M09 4.3–4.5, D3/D4 | assurance_performance.py and performance.schema.json. M05 controller, isolated, Playwright and physical candidate v2. Browser helper, Android runner, collector and analyzer retain original gates | performance:summary, performance:compare, test_assurance_performance.py, test_assurance_edge.py, [analyzer tests](../../src/performance/liteAndroidBaselineAnalyzer.test.js), Q4–Q5 | Matched Android controls within a report. Cross-report comparison needs complete independent pins. Incomplete current formats refuse ranking. |
| M09 4.6–4.8, D3/D4 | Existing Doctor capacity, P5 observation, plan and fixed Task routes. No new execution path | edge:preflight, performance:reproduce, edge:regression, [edge guide](../../docs/development/assurance/edge.md), Q6 | R01 missing stays unknown. Retain full peak, holds, recovery and cross-workspace claims. Prepare cannot prove cutover. |
| Shared 5–8, D4 | assurance.py, assurance_plan.py, shared terminal, completions, VS Code process tasks and existing [workflow](../../.github/workflows/lite-quality.yml) | regression, diagnostics:regression, focused fixtures, Q6 | No CI inspection or bypass. Check all three required jobs later on the actual candidate. |
| Portal 7, D4 | [Reference generator](../../scripts/docs/assurance_reference.py), [diagram inputs](../../architecture/metadata/assurance.yml), MkDocs navigation, IA, Codebase Map | [Reference tests](../../tests/docs/test_assurance_reference.py), Q7–Q8 | Generated drift expected. No generator run or manual projection changes. Existing 10,000,000-byte cap retained. Size unmeasured. |

## Deferred evidence and authority

- **DEFERRED** · Independent Q0–Q8, actual retained report availability, measured overhead and hosted checks at the corrected candidate. Missing or unsupported fields never become zero, an approval or an observed success.
- **DEFERRED** · Unattested cross-run device and workload conditions, unreported CPU, transport latency, battery drain and thermal measurements. Reuse existing owners when reliable evidence exists. No new collector or blanket platform claim.
- **DEFERRED** · Live scans, risk acceptance, physical Android or Termux operation, privileged changes, production, release and activation. No hardware, authority or trusted reviewer can be inferred from a local review.
- Evolve each contract by explicit version. Keep old reports at their original scope. New producer bindings need a fixed selector, narrow reader, schema, negative fixtures, source references and independent qualification. Preserve all existing gates and raw evidence under original custody.

## Remote qualification continuation · PR #684

The D4 starting head is `5b24e499a5737b5450d9c1fbeeb15ace8c2f722b`, tree `4daee154e3baab23156a9904a94b948a0af13411`. GitHub reported open Draft, same feature, same main base as D0. All work below is source only. Independent execution, code review, CI and physical evidence remain pending.

### D5 · Target, authority and transport

- [Intent](../../scripts/dev/lite/assurance_remote.py) and [closed schema](../../contracts/assurance/remote.schema.json) associate the M02 candidate, registry, policy source, exact perspective, suite limits and optional M03 disposable proposal. The M03 owner reads back its own claim. A controller planning allowance cannot cover unrelated external tools. No new P5 reservation alias.
- [Managed transport](../../scripts/dev/lite/security_assurance_runtime_tunnel.py) rejects occupied ports, leftover state and overlapping owners. Private directory lock, no-replace marker, live SSH child and Linux listener ownership replace implicit adoption. The UI candidate keeps explicit HTTP and consecutive readiness. Manual hold is limited. The discovery-only summary cannot prove a tunnel. An ambiguous marker stays for owner recovery. No PID-based reattachment.
- [Toolchain](../../scripts/dev/lite/security_assurance_toolchain.py) chooses reviewed forward subsets from existing suite targets. Full suites still require the combined set. The [signed orchestrator](../../scripts/dev/lite/security_assurance.py) supplies preflight context. A standalone child lacks the parent binding. Recheck source and lease at tool boundaries. Existing tool timeouts remain authoritative inside an adapter. This does not continuously attest the remote device.
- Existing server owners remain the FastAPI harness and security_assurance routers, lite_harness and lite_security_assurance services, OPA, fixed subject in workers/pocketlab_worker.py and NATS. No changes to agent/supervisor, role capabilities, ordinary Caddy stripping, Quick/Full or UI startup. Existing tunnel consumers include manual check/hold, run-ui-performance-qualified.py and the external toolchain. A separate manual hold cannot be borrowed by a suite.
- [Transport doubles](../../tests/dev/test_assurance_remote_transport.py) authored for Q2. No execution. Linux procfs visibility, private directory mode, applicable SSH options and real listener ownership need independent verification. Preserve blocked state if unavailable. Qualification status and fresh device approval remain separate.

Published D5 [febfb0a9470c2356238a333b594544f57b568971](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/febfb0a9470c2356238a333b594544f57b568971), tree `9a64cea8152c9ff54e7af1cdd26215c1508dd7bf`. Branch readback and additive PR checkpoint observed.

### D6 · Component and synthetic coverage

[Case associations](../../scripts/dev/lite/assurance_remote_cases.py) join each scenario to one pack and one or more required perspectives. Suite membership, capability, class, threat references and fixed contributors come from the original registries. Application views exclude internal targets. Read-only inventory does not add executable suite members. M06 rules and related M07 experiments are references only.

[Memory fixtures](../../scripts/dev/lite/assurance_remote_fixture.py) model scoped reads, one-use invitations, expiring permissions, idempotency and newer committed generations. These use private SQLite doubles with no runtime path, immutable synthetic bindings, owner identity, projections and exact cleanup. They cannot issue real credentials, enroll devices, exercise production roles or establish live isolation. [Regression source](../../tests/dev/test_assurance_remote_fixture.py) covers Q3, including interrupted cleanup and rejected state. Registration, execution, native observation and independent qualification are separate. Physical evidence, approved live domain fixtures, unsupported WebAuthn ceremonies and an actual P7 campaign remain deferred.

Published D6 [a7fb48bd7841b0cf9630263e4cf3bb6939db187d](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/a7fb48bd7841b0cf9630263e4cf3bb6939db187d), tree `347f7ec3298cae89c1a135125857fc6de20bf76d`. Branch readback and additive PR checkpoint observed.

### D7 · Evidence and developer workflow

| Integration | Authored source and intended evidence | Independent status |
|---|---|---|
| M01–M03 | assurance.py, assurance_catalog.py, assurance_plan.py, assurance_remote.py, assurance_remote_view.py, change_advisor.py, Taskfile.lite.yml and editor process tasks. Four local reads and one fixture task. The plan retains all obligations. Only the controller can establish its actual reservation and recovery scope. | Q1, Q4 pending |
| M04–M07 | assurance_remote_evidence.py records fixture control pairs, attempt traces and original failures. Memory adapters use deterministic scopes. Only the isolated owner can execute an applicable experiment. | Q2–Q4 pending |
| M08–M09 | security_assurance.py records bounded Smoke facts. security_assurance_toolchain.py retains the transport checkpoint on interruption. assurance_security.py exposes opt-in parsing of its checksummed member. The remote view reuses original adapters, scoped tools, physical and browser evidence without inferring authorization or pass. | Q4 pending. Q5–Q6 separately gated |
| Storage | Existing Doctor observations, controller full peak, claim readback and lease teardown. No new peak policy, reservation alias or cleanup privilege. External tools retain their own limits. | No physical capacity, new admission, recovery or cleanup verified |
| Portal and CI | assurance_reference.py, architecture/metadata/assurance.yml, MkDocs and IA, Codebase Map resolution, tests/dev/test_assurance_remote*.py, tests/docs/test_assurance_reference.py and quick-and-docs. | Authored only. Generated references, diagrams, manifest and final map await Q7. CI unreviewed |

[Developer workflow](../../docs/development/assurance/remote.md) · [Q0–Q8 independent handover](../../docs/development/assurance/qualification-remote.md). The approval boundary is unchanged. No CLI or fixture grants production or live privileges. Missing physical identity, policy revision, first-attempt details or durable effect receipts keep real claims unassessed. Existing full mixed suites are distinct from narrow lane plans. Native S4 object provisioning and same-phone S6 containment are unavailable. No P7 or M10 assessment.

Acceptance requires a later independent session. D5 needs exact source, target, role, lease and ownership refusal. D6 needs canonical coverage, bounded fixture behavior and conservative recovery. D7 needs evidence binding, retention, terminal rendering, regression and publication checks. This session did not run any checks, tests, generators, tool installation, live transport, device operation, CI review, release or activation.

Published D7 [96a027a8a986d2556091ab8ea8bae03d170778b7](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/96a027a8a986d2556091ab8ea8bae03d170778b7), tree `9cdca30fb037919887e6047437d763ce72ed4162`. GitHub readback showed the original title, prior D0–D4 history, additive D5, D6 and D7 sections, open Draft and unmerged. The [PR](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/684) records the enclosing finalization commit and tree after publication.

### D7 finalization · Continuity

The existing full signed workflow rechecks the registered suite preflight before and after each external child. A changed runtime, registry, revision, readiness failure or blocked transport stops progression. Preserve an earlier failed result across a subsequent interruption. The parent member records the scope observation separately from child outcome. The remote evidence reader and terminal show missing or incomplete rechecks. Tests for these paths in test_assurance_remote.py are authored only. This does not establish a physical identity or a live fixture grant.

Only GitHub publication and source readback were observed. Behavioral acceptance, all independent gates, documentation projection and CI disposition remain pending. One primary agent. No branch rewrite, merge or release.
