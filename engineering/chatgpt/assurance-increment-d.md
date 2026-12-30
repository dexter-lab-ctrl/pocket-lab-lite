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
