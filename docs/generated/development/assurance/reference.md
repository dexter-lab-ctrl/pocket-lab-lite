---
title: Qualification and assurance reference
description: Local routes, prerequisites and evidence.
audience: development
page_type: reference
confidence: source-derived
generated: true
generator: scripts/docs/assurance_reference.py
schema_revision: 1
source_fingerprint: 163853bdb68ea154086027c411fdd888e68255cea7a4421779a4955ab8fe165f
validation_status: generated
---

# Qualification and assurance reference

[Start here](../../../development/assurance/index.md) · [Plan](../../../development/assurance/planning.md) · [Controller](../../../development/assurance/contracts.md) · [Troubleshooting](../../../development/assurance/troubleshooting.md)

## Commands {#commands}

Use Task and the project venv. Append options after `--`. Read routes support `--details` and `--format text|rich|json`. No console entry dispatches another task. Plan and contract describe support `--export` for canonical stdout. Exit 0 denotes an observation or matching comparison, 1 denotes blocked or partial Doctor prerequisites, 2 denotes rejected input or unavailable observation. Regression retains pytest exits.

| Command | Purpose | Options or input | Effect | Owner |
| --- | --- | --- | --- | --- |
| `task lite:dev:assurance` | Discover assurance routes without executing them | Select a number or Q on a TTY. Pipes return help. | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:advanced:regression` | Exercise disposable product security controls on the Dev-PC | Offline product tests with private scratch. No selector or live grants | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:completion` | Print Bash or Zsh task completion without installing it | --shell bash or zsh, stdout only | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:contract:check` | Compare an exported proposal from stdin with current requirements | Matching refs and controller proposal on stdin | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:contract:describe` | Describe an explicit controller proposal or another lane boundary | --base REF --candidate REF --lane controller. Optional --export | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:diagnostics:regression` | Run bounded diagnostics fixtures without live service access | Pytest trace and report contracts | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:doctor` | Observe local prerequisites for one qualification lane | --lane ID --base REF --candidate REF | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:edge:matrix` | Distinguish defined routes from observed evidence | Optional --report FORMAT --run ID | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:edge:preflight` | Explain local capacity and authority limits | --lane ID [--base REF --candidate REF] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:edge:regression` | Exercise bounded edge evidence fixtures | Pytest measurement, comparison, custody and role fixtures | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:experiments` | List reviewed disposable scenarios without dispatch | Optional --experiment ID | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:experiments:describe` | Describe a fixed scenario and optionally inspect its existing receipt | --experiment ID [--run ID --candidate REF] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:failures` | Show failures without retrying | Results selectors plus optional --case DIGEST | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:help` | List registered lanes, requirements, effects and evidence | List all registered routes | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:history` | Summarize a bounded window of existing controller manifests | --candidate REF | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:invariants:regression` | Run bounded invariants fixtures without live service access | Pytest fixed seeds and disposable database | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:performance:compare` | Compare matched measurements without waiving gates | Summary selectors with --baseline-run PRIOR [--compare-source] or paired android alone | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:performance:reproduce` | Explain the existing owner route without dispatch | Optional summary selectors or --lane ID | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:performance:summary` | Read a selected workload and original gates | --report FORMAT --run ID [--case DIGEST] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:plan` | Explain a local base-to-candidate change without executing tests | --base REF --candidate REF --intent development, qualification or release. Optional --export | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:plan:check` | Check a canonical exported plan from stdin against the selected refs | Matching plan options and canonical plan on stdin | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:readiness` | Read exact candidate obligations; optional --ci-run is one authenticated read-only GitHub observation | --base REF --candidate REF --intent development, qualification or release; optional authenticated --ci-run RUN_ID and up to six distinct --owner selectors. --export writes a private report | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:readiness:checklist` | Print the bounded next-safe-step readiness checklist | Readiness blockers, evidence collection state and bounded next-safe-step checklist | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:readiness:compare` | Compare two private digest-addressed readiness exports without waiving gates | --baseline-run REPORT_ID --run REPORT_ID for private exported reports | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:readiness:explain` | Explain readiness evidence, ownership and fail-closed blockers | Readiness with evidence ownership, reason codes, collection source and next safe actions | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:readiness:regression` | Run deterministic M10 readiness and continuous-qualification fixtures | Deterministic M10 readiness and comparison fixtures | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:receipts:regression` | Exercise exact lane ownership, checkout scopes and the protected release hold boundary | Synthetic receipt, custody, CI and publication refusal fixtures | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:regression` | Run bounded offline console, planner, proposal and documentation fixtures | Bounded synthetic fixtures only | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:remote:doctor` | Show local prerequisites and unverified target roles | Local only. Optional --suite NAME --perspective S1..S6 --scenario ID | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:remote:plan` | Map registered scenarios to source and required evidence | Doctor selectors plus --base REF --candidate REF. Exact intents require a clean local candidate | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:remote:regression` | Exercise local remote qualification fixtures and ownership contracts | Pytest local evidence, in-memory objects and mock transport only | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:remote:report` | Interpret retained private receipts without dispatch | --run ID [--suite NAME] or --report pytest --run DIGEST or --report physical\|android\|isolated\|controller --run ID [--baseline-run PRIOR] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:remote:status` | Read remote scope and cleanup gaps without connecting | Local scope or --run ID with the remote report selectors | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:reproduce` | Explain fixed investigation routes without dispatch | Failures selectors. Fresh admission required for effects | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:resilience:regression` | Run bounded resilience fixtures without live service access | Pytest fixed doubles and recovery simulation | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:results` | Inspect existing local evidence and retry health | --report FORMAT [--run ID] [--page N] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:results:compare` | Compare compatible pinned reports | --report FORMAT --run ID --baseline-run ID [--compare-source] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:security:coverage` | Inspect applicable controls and evidence gaps | Same suite selectors, observations only | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:security:findings` | Show native contributors and matched deltas | --run ID [--suite NAME --tool ID --severity LEVEL --case GROUP --page N --baseline-run ID --compare-source] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:security:overview` | Review local tool history and measured cost | Optional --run ID --suite standard, deep or adversarial | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:security:regression` | Exercise bounded security evidence fixtures | Pytest synthetic manifests, controls and review chains | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:security:remediation` | Inspect private review proposals | Finding selectors plus optional --review for canonical stdin. Optional --resolved-run ID for recurrence | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:security:sarif` | Project supported tracked static locations on stdout | --run ID [--suite NAME], JSON only. No upload | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:status` | Read current source and retained controller evidence | --candidate REF | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:trace` | Show one bounded receipt or browser attempt | --report controller\|isolated\|playwright\|pytest --run ID [--case DIGEST --attempt N] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:trace:explain` | Explain absent or ambiguous receipt joins | Same selectors as trace. No producer dispatch | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |


## Lane inventory {#lanes}

Definitions only. Device, live, unobserved and missing capabilities require independent evidence. Only coordinated prepare accepts a proposal. Related tasks follow the dependency column.

| ID | Task | Scope | Requires | Depends on | Mandatory for | Effect | Evidence | Preflight |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| backend | [lite:test:backend](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | unit | git, task, python, venv, pytest | — | impact | local-tests | test-summary | — |
| frontend | [lite:test:frontend](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | unit | git, task, python, venv, node, npm, vitest | — | impact | local-tests | test-summary | — |
| stories | [lite:test:storybook](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.ui.yml) | component | git, task, python, venv, node, npm | frontend | impact | local-tests | test-summary | — |
| mocked | [lite:test:e2e:mocked](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.ui.yml) | mock | git, task, python, venv, node, npm, npx, playwright, browser | frontend | impact | managed-browser | playwright | browser-tests |
| visual | [lite:test:visual](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.ui.yml) | mock | git, task, python, venv, node, npm, npx, playwright, browser | mocked | impact | local-tests | playwright | — |
| accessibility | [lite:test:a11y](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.ui.yml) | mock | git, task, python, venv, node, npm, npx, playwright, browser | mocked | impact | local-tests | playwright | — |
| contracts | [lite:contracts:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) | contract | git, task, python, venv, node, npx | — | impact | local-tests | test-summary | — |
| consumer | [lite:test:contracts](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | contract | git, task, python, venv, node, npm | contracts | impact | local-tests | test-summary | — |
| api | [lite:api:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | contract | git, task, python, venv, pytest | backend, consumer | impact | local-tests | test-summary | — |
| openapi | [lite:api:schemathesis](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.parity.yml) | contract | git, task, python, venv, schemathesis, authority | api | impact | approved-read-only-target | test-summary | — |
| breaking | [lite:api:breaking-changes](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.parity.yml) | contract | git, task, python, venv, oasdiff | api | impact | local-tests | test-summary | — |
| parity | [lite:parity:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.parity.yml) | contract | git, task, python, venv, node, npm, npx, playwright, browser | api, mocked | impact | local-tests | test-summary | — |
| events | [lite:test:runtime](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | runtime | git, task, python, venv, pytest | backend | impact | local-tests | test-summary | — |
| event-schema | [lite:docs:platform:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) | contract | git, task, python, venv, node, npm | contracts | impact | local-tests | test-summary | — |
| sqlite | [lite:docs:sqlite:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) | contract | git, task, python, venv, java, dot | — | impact | local-tests | test-summary | — |
| migration | [lite:lifecycle:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | runtime | git, task, python, venv, pytest | events | impact | local-tests | test-summary | — |
| trust | [lite:lifecycle:t3-t5-package](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | security | git, task, python, venv, pytest | migration | impact | local-tests | test-summary | — |
| negative | [lite:test:redaction](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | security | git, task, python, venv | backend | qualification, release | local-tests | test-summary | — |
| registry | [lite:security:assurance:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | security | git, task, python, venv, registry | negative | qualification, release | registry-inspection | suite-inventory | — |
| security | [lite:security:assurance:smoke](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | security | git, task, python, venv, registry, authority | registry, trust | impact | approved-target | scenario-report | — |
| assurance | [lite:dev:assurance:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | unit | git, task, python, venv, pytest | — | qualification, release | local-tests | test-summary | — |
| diagnostics | [lite:dev:assurance:diagnostics:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | unit | git, task, python, venv, pytest | assurance | impact | local-tests | assurance-trace/v1 | — |
| invariants | [lite:dev:assurance:invariants:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | contract | git, task, python, venv, pytest | diagnostics | impact | local-tests | seeded-prefix | — |
| resilience | [lite:dev:assurance:resilience:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | mock | git, task, python, venv, pytest | invariants | impact | local-tests | assurance-results/v1 | — |
| security-review | [lite:dev:assurance:security:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | unit | git, task, python, venv, pytest, registry | diagnostics | qualification, release | local-tests | assurance-security/v1 | — |
| edge-review | [lite:dev:assurance:edge:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | unit | git, task, python, venv, pytest | diagnostics | qualification, release | local-tests | assurance-performance/v1 | — |
| remote-review | [lite:dev:assurance:remote:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | mock | git, task, python, venv, pytest, registry | security-review, edge-review, invariants, resilience | qualification, release | local-tests | assurance-remote/v1 | — |
| product-review | [lite:dev:assurance:advanced:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | contract | git, task, python, venv, pytest, registry | remote-review | qualification, release | local-tests | product-fixture/v1 | — |
| storage | [lite:dev:storage:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) | unit | git, task, python, venv, pytest | — | impact | local-tests | test-summary | — |
| admission | [lite:dev:storage:p5:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) | storage | git, task, python, venv, pytest | storage | impact | local-tests | test-summary | — |
| isolated | [lite:photo-backup:candidate:full](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | isolated | git, task, python, venv, nats-server, opa | events | qualification, release | disposable-runtime | qualification-manifest | — |
| controller | [lite:lifecycle:runtime:controller](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | isolated | git, task, python, venv, node, npm, nats-server, caddy, opa | trust | impact | managed-prepare | qualification-run/v2 | qualification-controller |
| physical | [lite:test:android](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | physical | git, task, python, venv, ssh, authority | — | impact | approved-device | android-smoke | — |
| android-pair | [lite:photo-backup:candidate:android:qualify](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | physical | git, task, python, venv, ssh, authority | isolated | impact | approved-device | physical/v2 | — |
| android-browser | [lite:ui:perf:android:baseline](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | physical | git, task, python, venv, node, ssh, authority | mocked | impact | approved-device | android-baseline/1.0.0 | — |
| ui-qualified | [lite:ui:perf:qualified](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | runtime | git, task, python, venv, node, npm, npx, playwright, browser, authority | mocked | impact | approved-target | ui/1.0.0 | — |
| sync | [lite:docs:sync](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) | docs | git, task, python, venv, node, npm, npx, playwright, browser, dot, java, fonts | — | impact | regeneration | test-summary | — |
| supply | [lite:docs:supply-chain:capture](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) | security | git, task, python, venv, syft | — | impact | explicit-capture | supply-chain | — |
| docs | [lite:docs:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) | docs | git, task, python, venv, node, npm, npx, playwright, browser, dot, java, fonts | — | qualification, release | local-tests | strict-drift | — |
| docs-browser | [lite:test:docs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) | docs | git, task, python, venv, node, npm, npx, playwright, browser | docs | impact | managed-browser | playwright | — |
| full | [lite:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | repository | git, task, python, venv, node, npm, npx, playwright, browser, dot, java, fonts, pytest | negative | qualification, release | local-tests | test-summary | — |
| package | [lite:release:dry-run](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.release.yml) | release | git, task, python, venv, node, npm | trust | release | local-package | dist-checksums | — |
| release | [lite:check:release](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | release | git, task, python, venv, node, npm, npx, playwright, browser, dot, java, fonts, authority | full, package | release | approved-live | release-check | — |


[toolchain](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/security/assurance/tools.yaml) · 31 definitions · schema 2.0.0 · `bandit`, `cosign`, `ffuf`, `gitleaks`, `grype`, `httpx`, `hurl`, `k6`, `katana`, `lynis`, `mitmdump`, `nats-cli`, `nmap`, `npm-audit`, `nuclei`, `opa`, `osv-scanner`, `owasp-zap`, `pip-audit`, `playwright`, `playwright-runtime`, `pocketlab-runtime-360`, `pocketlab-security`, `schemathesis`, `semgrep`, `syft`, `testssl.sh`, `tlsx`, `trivy`, `tshark`, `websocat`

[scenarios](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/security/assurance/scenarios.yaml) · 51 definitions · schema 1.1.0 · `adversarial-negative-auth-probes`, `android-termux-host-hardening`, `app-install-authority-boundary`, `app-package-provenance`, `approval-continuation-replay`, `attack-path-inventory`, `audit-event-attribution`, `authorization-resource-boundary`, `backup-confidentiality-integrity`, `browser-network-egress-contract`, `browser-origin-control-plane-bypass`, `caddy-proof-strip`, `control-plane-ownership`, `cookie-security-posture`, `cross-origin-session-abuse`, `csrf-protected-mutation`, `dependency-confusion-and-lock-integrity`, `device-invite-replay-and-misbinding`, `duplicate-operation-flood`, `evidence-redaction`, `harness-auth-boundary`, `harness-default-off`, `hidden-route-and-debug-surface`, `malformed-api-state-machine`, `nats-command-replay-integrity`, `owner-session-lifecycle`, `policy-known-good-recovery`, `policy-readiness`, `proxy-header-trust-confusion`, `pwa-offline-secret-retention`, `rate-limit-and-admission-resilience`, `recovery-object-authorization`, `release-artifact-tamper`, `remote-access-truthfulness`, `restore-transaction-integrity`, `runtime-env-secret-boundary`, `runtime-readiness`, `security-evidence-poisoning`, `security-projection`, `service-worker-version-integrity`, `slow-client-resource-exhaustion`, `source-boundaries`, `tailnet-service-exposure`, `temporary-exception-scope-bypass`, `threat-model-integrity`, `tls-identity-drift`, `unicode-log-and-ui-injection`, `webauthn-challenge-boundary`, `webauthn-origin-rpid-mismatch`, `websocket-auth-boundary`, `worker-reconnect-command-integrity`

[profiles](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/security/assurance/suites.yaml) · 4 definitions · schema 1.0.0 · `adversarial`, `deep`, `smoke`, `standard`

## Exact lane evidence {#lane-evidence}

[Developer workflow and Phase E](../../../development/assurance/qualification-receipts.md). Set `POCKETLAB_LANE_RECEIPTS=1` on a listed task for private validation members. Quality jobs also upload a bounded summary. A read command cannot run a producer.

| Lane | Task | Observation | Scope |
| --- | --- | --- | --- |
| backend | [lite:test:backend](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | unit |
| events | [lite:test:runtime](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | runtime |
| migration | [lite:lifecycle:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | runtime |
| trust | [lite:lifecycle:t3-t5-package](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | security |
| negative | [lite:test:redaction](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | redaction | security |
| registry | [lite:security:assurance:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | registry | security |
| assurance | [lite:dev:assurance:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | unit |
| diagnostics | [lite:dev:assurance:diagnostics:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | unit |
| invariants | [lite:dev:assurance:invariants:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | contract |
| resilience | [lite:dev:assurance:resilience:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | mock |
| security-review | [lite:dev:assurance:security:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | unit |
| edge-review | [lite:dev:assurance:edge:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | unit |
| remote-review | [lite:dev:assurance:remote:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | mock |
| product-review | [lite:dev:assurance:advanced:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | pytest | contract |
| isolated | [lite:photo-backup:candidate:full](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | isolated | isolated |
| docs | [lite:docs:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.docs.yml) | aggregate | docs |
| full | [lite:check](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | aggregate | repository |


### Original receipt {#schema-lane-receipt}

`assurance-lane-receipt/v1` · [lane-receipt.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/lane-receipt.schema.json) · [assurance_receipts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_receipts.py). Start and terminal members stay with the owner. The readiness view is derived.

| Contract | Required fields |
| --- | --- |
| receipt | schema_version, start, result, start_digest, result_digest, identity, status, reason, digest, artifact, expires_at, execution_authorization |
| start | repository, owner, run, attempt, lane, task, scope, mode, profile, candidate, tree, checkout, checkout_tree, ref_digest, base, class, definition, environment, custody, started, provider, clean |
| result | start_digest, ended, stable, exit_code, inventory, selected, required, passed, failed, skipped, blocked, member, cleanup |


Reasons include COMPLETE, PROCESS_FAILED, INTERRUPTED, SCOPE_INCOMPLETE, SOURCE_CHANGED, OWNER_BLOCKED.

### Fixed evidence owners {#receipt-owners}

Select `lanes:current`, `package:current`, `controller:ID`, `isolated:ID`, `physical:ID`, `android:ID` or `security:SUITE:ID`. Only `--ci-run` contacts GitHub. PR_INTEGRATION never satisfies EXACT_CANDIDATE. ARTIFACT_BOUND covers only verified bytes.

| Release requirement | Responsible owner | Scope |
| --- | --- | --- |
| artifact:source-package | release package owner | reproducible source package |
| artifact:sbom | release package owner | bound SBOM |
| provenance:source | release trust owner | source/build provenance |
| lifecycle:trusted-release | release trust owner | trusted lifecycle T0-T5 |
| lifecycle:migration-rollback | release lifecycle owner | migration and rollback |
| security:coverage | security assurance owner | applicable security controls |
| platform:native | device runtime owner | Android/Termux and ARM64 |
| performance:matched-baseline | performance owner | matched physical performance |
| owner:approval | Owner | independent Owner acceptance |


Protected signing and publication require independently verified proof. Missing protected readers block both operations.

## Responsibilities {#responsibilities}

<figure class="pl-architecture-diagram pl-architecture-diagram--system pl-architecture-diagram--wide pl-storage-map">
  <div class="pl-architecture-diagram__viewport">
    <a class="pl-architecture-diagram__link" href="../../../../assets/development-assurance/system/light.svg" aria-label="Open full-size Local diagnostics feed developer decisions. Only an explicit controller request enters existing storage admission and produces run evidence.">
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--light" src="../../../../assets/development-assurance/system/light.svg" alt="Local diagnostics feed developer decisions. Only an explicit controller request enters existing storage admission and produces run evidence." loading="lazy" decoding="async" />
      <img class="pl-architecture-diagram__image pl-architecture-diagram__image--dark" src="../../../../assets/development-assurance/system/dark.svg" alt="Local diagnostics feed developer decisions. Only an explicit controller request enters existing storage admission and produces run evidence." loading="lazy" decoding="async" />
    </a>
  </div>
  <figcaption>Local diagnostics feed developer decisions. Only an explicit controller request enters existing storage admission and produces run evidence. <a href="../../../../assets/development-assurance/system/light.svg">View full-size diagram</a></figcaption>
</figure>


| From | Relationship | To |
| --- | --- | --- |
| developer | inspects | terminal |
| terminal | queries | doctor |
| planner | scopes | remote |
| security | informs | remote |
| leases | records | security |
| remote | explains | terminal |
| terminal | requests | planner |
| terminal | reads | readiness |
| advisor | maps | planner |
| planner | identifies | policy |
| readiness | consumes | planner |
| readiness | explains | terminal |
| developer | separately requests | controller |
| controller | compares | policy |
| controller | requests | allocation |
| controller | records | history |
| history | informs | doctor |
| history | identifies | trace |
| invariants | records | trace |
| experiments | references | invariants |
| trace | correlates | reports |
| terminal | reads | reports |
| terminal | describes | experiments |
| reports | contextualize | security |
| security | informs | controls |
| security | scopes | review |
| terminal | reads | review |
| reports | contextualize | metrics |
| metrics | inform | edge |
| doctor | informs | edge |
| terminal | describes | edge |
| developer | runs existing task | collector |
| collector | records | custody |
| custody | informs | readiness |
| provider | informs | readiness |
| developer | separately reviews | publisher |


### Change Impact Advisor {#component-advisor}

Owns path rules. [change_advisor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/docs/enterprise/change_advisor.py)

### Storage admission {#component-allocation}

Reserves full demand under existing locks. [dev_storage_reservation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_reservation.py)

### Task observations {#component-collector}

Records the original command and terminal member. [assurance_run.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_run.py)

### Coordinated controller {#component-controller}

Owns isolated execution. [qualification_controller.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_controller.py)

### Control associations {#component-controls}

Separates applicable coverage from native execution. [assurance_controls.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_controls.py)

### Validation receipts {#component-custody}

Binds immutable attempts to their owner. [assurance_receipts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_receipts.py)

### Developer {#component-developer}

Selects a change and reviews obligations. [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml)

### Doctor {#component-doctor}

Reads local prerequisites. [assurance_doctor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_doctor.py)

### Edge roles {#component-edge}

Describes fixed routes and evidence limits. [assurance_edge.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_edge.py)

### Experiment catalog {#component-experiments}

Describes fixed disposable scenarios. [assurance_experiments.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_experiments.py)

### Run evidence {#component-history}

Binds controller ownership and cleanup. [dev_storage_controller_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_controller_recovery.py)

### Invariant fixtures {#component-invariants}

Exercise bounded transitions. [assurance_invariants.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_invariants.py)

### Private transport {#component-leases}

Owns fixed routes and exact teardown. [security_assurance_runtime_tunnel.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/security_assurance_runtime_tunnel.py)

### Performance comparison {#component-metrics}

Requires compatible scope and original gates. [assurance_performance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_performance.py)

### Planner {#component-planner}

Combines prerequisites and mandatory gates. [assurance_plan.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_plan.py)

### Run contract {#component-policy}

Compares exact expectations. [assurance_contract.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_contract.py)

### Hosted evidence reader {#component-provider}

Reconciles the requested run and its actual checkout. [assurance_ci.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_ci.py)

### Publisher boundary hold {#component-publisher}

Refuses protected effects while Workstream 3 authority is deferred. [release_scope_hold.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/release_scope_hold.py)

### Release readiness {#component-readiness}

Projects exact obligations and evidence into advisory decisions. [assurance_readiness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_readiness.py)

### Remote scope {#component-remote}

Joins source and perspectives without dispatch. [assurance_remote.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_remote.py)

### Evidence adapters {#component-reports}

Preserve outcomes and compare compatible reports. [assurance_results.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_results.py)

### Review proposals {#component-review}

Retains private history without risk acceptance. [assurance_review.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_review.py)

### Security evidence {#component-security}

Reads retained tool results and registry pins. [assurance_security.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_security.py)

### Assurance console {#component-terminal}

Displays fixed routes without dispatch. [assurance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance.py)

### Attempt trace {#component-trace}

Joins only typed references. [assurance_trace.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_trace.py)

## Prepare and preserve evidence {#flow-admission}

Any identity mismatch stops the bound request. Cleanup belongs to the run owner.

```mermaid
flowchart TD
    accTitle: Prepare and preserve evidence
    accDescr: Any identity mismatch stops the bound request. Cleanup belongs to the run owner.
    Proposal -->|"compare at prepare"| Controller
    Controller -->|"mismatch"| Stop
    Controller -->|"exact"| Storage
    Storage -->|"deny or uncertain"| Stop
    Storage -->|"reserved"| Staging
    Staging -->|"actual package identities"| Manifest
    Manifest -->|"independent grants and recheck"| Runtime
    Runtime -->|"owner evidence"| Cleanup
    Runtime -->|"interruption"| Recovery
```

## Keep diagnosis separate from approval {#flow-authority}

Future release readiness could consume evidence. No release decision or execution path is implemented.

```mermaid
flowchart TD
    accTitle: Keep diagnosis separate from approval
    accDescr: Future release readiness could consume evidence. No release decision or execution path is implemented.
    Owner -->|"authorized run"| Receipt
    Receipt -->|"read only"| Diagnostics
    Diagnostics -->|"guidance"| Developer
    Diagnostics -->|"deferred input"| FutureReadiness
    Developer -->|"separate request"| Admission
    Admission -->|"existing policy"| Owner
```

## Review native and isolated evidence separately {#flow-boundaries}

The Dev-PC reads each receipt in its own custody. Unknown identity, resource scope or cleanup leaves an open obligation. Historical reports cannot authorize another run.

```mermaid
flowchart TD
    accTitle: Review native and isolated evidence separately
    accDescr: The Dev-PC reads each receipt in its own custody. Unknown identity, resource scope or cleanup leaves an open obligation. Historical reports cannot authorize another run.
    DevPC -->|"private fixture"| Product
    DevPC -->|"separate admission"| Isolated
    DevPC -->|"exact approval"| Android
    Product -->|"scoped result"| Review
    Isolated -->|"containment and cleanup"| Review
    Android -->|"device and artifact proof"| Review
    Review -->|"missing observation"| Deferred
    Review -->|"uncertain effect"| Recovery
    Review -->|"matching scope"| IndependentReview
```

## Application and runtime components {#flow-components}

The browser uses the proxy. Admission belongs to the API and policy. The worker and device owners publish outcomes.

```mermaid
flowchart TD
    accTitle: Application and runtime components
    accDescr: The browser uses the proxy. Admission belongs to the API and policy. The worker and device owners publish outcomes.
    PWA -->|"same origin"| Caddy
    Caddy -->|"proxy"| FastAPI
    FastAPI -->|"policy"| OPA
    FastAPI -->|"registered commands"| JetStream
    JetStream -->|"delivery"| Worker
    JetStream -->|"device commands"| Agent
    Supervisor -->|"observes"| Agent
    Agent -->|"heartbeat"| JetStream
    Worker -->|"durable evidence"| SQLite
    SQLite -->|"prepared reads"| FastAPI
```

## Trace a single attempt {#flow-correlation}

These fixture observations require explicit common fields. Ambiguous edges remain gaps.

```mermaid
flowchart TD
    accTitle: Trace a single attempt
    accDescr: These fixture observations require explicit common fields. Ambiguous edges remain gaps.
    Attempt -->|"scoped case"| Browser
    Browser -->|"request reference"| API
    API -->|"decision reference"| Policy
    API -->|"command reference"| Command
    Command -->|"shared correlation"| Event
    Event -->|"delivery reference"| Worker
    Worker -->|"verified delivery"| Ack
    Event -->|"recorded event"| Projection
    Projection -->|"matching generation"| Assertion
```

## Read a failure {#flow-diagnosis}

Preserve every original outcome and offer only advisory reproduction.

```mermaid
flowchart TD
    accTitle: Read a failure
    accDescr: Preserve every original outcome and offer only advisory reproduction.
    Receipt -->|"bounded read"| Scope
    Scope -->|"unknown inputs"| Incomparable
    Scope -->|"compatible pins"| Delta
    Delta -->|"keep first failure"| Reason
    Incomparable -->|"inspect evidence"| Reason
    Reason -->|"fixed advice"| Doctor
```

## Readiness for one lane {#flow-doctor}

Unknown mandatory observations keep a lane partial.

```mermaid
flowchart TD
    accTitle: Readiness for one lane
    accDescr: Unknown mandatory observations keep a lane partial.
    Lane -->|"select requirements"| Observe
    Observe -->|"failed prerequisite"| Blocked
    Observe -->|"unknown or deferred"| Partial
    Observe -->|"all mandatory facts present"| Observed
    Partial -->|"inspect reason"| Guide
    Blocked -->|"inspect reason"| Guide
```

## Distinguish controllers and targets {#flow-edge}

Each arrow is a responsibility or required observation. Only an admitted owner can operate a device.

```mermaid
flowchart TD
    accTitle: Distinguish controllers and targets
    accDescr: Each arrow is a responsibility or required observation. Only an admitted owner can operate a device.
    Controller -->|"workspace bytes and inodes"| Guest
    Controller -->|"independent capacity"| Backing
    Controller -->|"separate admission"| Owner
    Owner -->|"disposable runtime"| Server
    Owner -->|"separate endpoint"| Secondary
    Renderer -->|"browser evidence"| Controller
    Server -->|"service evidence"| Controller
```

## Exercise a contract {#flow-examples}

A fixed seed determines a bounded sequence. A failing example ends at the first failing prefix.

```mermaid
flowchart TD
    accTitle: Exercise a contract
    accDescr: A fixed seed determines a bounded sequence. A failing example ends at the first failing prefix.
    Seed -->|"fixed generator"| Sequence
    Sequence -->|"next step"| Fixture
    Fixture -->|"actual transition"| Oracle
    Oracle -->|"mismatch"| Prefix
    Oracle -->|"remaining budget"| Sequence
    Oracle -->|"exhausted steps"| Evidence
```

## Observe a disposable experiment {#flow-experiment}

The catalog has no execution edge. Existing owners retain control of admission and cleanup.

```mermaid
flowchart TD
    accTitle: Observe a disposable experiment
    accDescr: The catalog has no execution edge. Existing owners retain control of admission and cleanup.
    Owner -->|"exact authority and capacity"| Steady
    Steady -->|"one fixed action"| Observation
    Observation -->|"test invariant"| Recovery
    Recovery -->|"exact owner proof"| Cleanup
    Steady -->|"uncertainty"| Stop
    Cleanup -->|"incomplete"| Stop
    Stop -->|"preserve claim"| Retained
```

## Disposable fixture and recovery {#flow-fixture}

An offline model exercises one scoped object. Unknown ownership prevents deletion.

```mermaid
flowchart TD
    accTitle: Disposable fixture and recovery
    accDescr: An offline model exercises one scoped object. Unknown ownership prevents deletion.
    Proposed -->|"local binding"| Prepared
    Prepared -->|"positive control"| Baseline
    Baseline -->|"negative case"| Readback
    Readback -->|"retain outcome"| Terminal
    Prepared -->|"interrupted"| Recovery
    Terminal -->|"revoke"| Cleanup
    Recovery -->|"exact scope"| Cleanup
    Cleanup -->|"uncertain state"| Retained
    Cleanup -->|"confirmed absence"| Closed
```

## Interpret the checkout {#flow-hosted-scope}

An authenticated job and artifact must agree with the executed workflow and Git tree.

```mermaid
flowchart TD
    accTitle: Interpret the checkout
    accDescr: An authenticated job and artifact must agree with the executed workflow and Git tree.
    Provider -->|"verify attempt"| Artifact
    Artifact -->|"verify checkout"| Tree
    Tree -->|"head or main"| Exact
    Tree -->|"verified merge parents"| Integration
    Tree -->|"missing proof"| Unknown
```

## Keep execution separate {#flow-isolation}

A local diagnostic projection cannot authorize a protected mutation.

```mermaid
flowchart TD
    accTitle: Keep execution separate
    accDescr: A local diagnostic projection cannot authorize a protected mutation.
    Developer -->|"read only"| Console
    Console -->|"private selectors"| Evidence
    Owner -->|"independent request"| Admission
    Admission -->|"scoped authority"| Disposable
    Disposable -->|"original receipt"| Evidence
    Admission -->|"unavailable"| Blocked
```

## Follow a lane attempt {#flow-lane-origin}

The command runs once. A missing terminal member remains incomplete even when other lanes pass.

```mermaid
flowchart TD
    accTitle: Follow a lane attempt
    accDescr: The command runs once. A missing terminal member remains incomplete even when other lanes pass.
    Task -->|"capture source"| Attempt
    Attempt -->|"observe execution"| Member
    Member -->|"verify scope"| Receipt
    Member -->|"missing terminal"| Incomplete
    Receipt -->|"fixed owner lookup"| Readiness
```

## Three levels across six perspectives {#flow-levels}

L1 covers S1 source, S2 ordinary Caddy, S3 signed management and S5 physical observations. L2 needs an S4 disposable owner. L3 stays inside S6 on the Dev-PC.

```mermaid
flowchart TD
    accTitle: Three levels across six perspectives
    accDescr: L1 covers S1 source, S2 ordinary Caddy, S3 signed management and S5 physical observations. L2 needs an S4 disposable owner. L3 stays inside S6 on the Dev-PC.
    Scenario -->|"required observation"| Observation
    Observation -->|"source"| Checkout
    Observation -->|"ordinary client"| Caddy
    Observation -->|"signed client"| Management
    Observation -->|"physical role"| Android
    Scenario -->|"controlled workflow"| Disposable
    Disposable -->|"exact grant"| Domain
    Disposable -->|"missing owner"| Deferred
    Scenario -->|"resilience"| Isolated
    Isolated -->|"private claim"| Controller
```

## Compare matched measurements {#flow-measurement}

Absolute gate outcomes remain independent of advisory direction and relative platform cost.

```mermaid
flowchart TD
    accTitle: Compare matched measurements
    accDescr: Absolute gate outcomes remain independent of advisory direction and relative platform cost.
    Report -->|"native gate"| Original
    Report -->|"before and after controls"| Pairs
    Pairs -->|"missing conditions or retry"| Incomparable
    Pairs -->|"complete scope"| Relative
    Baseline -->|"matching pins"| Comparator
    Candidate -->|"matching pins"| Comparator
    Comparator -->|"missing or incompatible"| Incomparable
    Comparator -->|"eligible"| Direction
```

## Which authority can supply each observation {#flow-perspectives}

Each path names an evidence perspective. An observation cannot grant another path.

```mermaid
flowchart TD
    accTitle: Which authority can supply each observation
    accDescr: Each path names an evidence perspective. An observation cannot grant another path.
    Source -->|"checkout"| StaticTools
    Application -->|"browser"| Caddy
    Internal -->|"scoped proof"| Management
    Workflow -->|"disposable role"| DomainOwner
    Native -->|"physical evidence"| Android
    Resilience -->|"containment"| IsolatedOwner
```

## Expected control and state evidence {#flow-product}

A valid read establishes the baseline. A denied action must preserve state. Only an authorized effect can have a worker receipt. Each link requires its own proof.

```mermaid
flowchart TD
    accTitle: Expected control and state evidence
    accDescr: A valid read establishes the baseline. A denied action must preserve state. Only an authorized effect can have a worker receipt. Each link requires its own proof.
    PWA -->|"ordinary request"| Caddy
    Caddy -->|"application route"| FastAPI
    FastAPI -->|"scoped decision"| OPA
    OPA -->|"positive read"| Baseline
    OPA -->|"denial"| Unchanged
    OPA -->|"admitted command"| NATS
    NATS -->|"delivery"| Worker
    Worker -->|"durable result"| SQLite
    SQLite -->|"prepared read"| Projection
    Projection -->|"compare"| Invariant
    Baseline -->|"expected state"| Invariant
    Unchanged -->|"check no new effect"| Invariant
    Invariant -->|"preserve first result"| Terminal
    Terminal -->|"verify separately"| Cleanup
```

## Release readiness and continuous qualification {#flow-readiness}

Exact candidate identity and fixed owner evidence, including an explicit bounded authenticated CI read, produce an advisory obligation matrix without dispatch or authorization.

```mermaid
flowchart TD
    accTitle: Release readiness and continuous qualification
    accDescr: Exact candidate identity and fixed owner evidence, including an explicit bounded authenticated CI read, produce an advisory obligation matrix without dispatch or authorization.
    Candidate -->|"exact identity"| Obligations
    Obligations -->|"typed receipts"| Evidence
    Evidence -->|"compatibility checks"| Decisions
    Decisions -->|"stale or missing"| Checklist
    Checklist -->|"separate owner action"| Review
    Review -->|"no execution grant"| Authority
```

## From observation to evidence review {#flow-receipts}

Attempt traces and normalized records keep original errors. Control and measurement owners decide comparability.

```mermaid
flowchart TD
    accTitle: From observation to evidence review
    accDescr: Attempt traces and normalized records keep original errors. Control and measurement owners decide comparability.
    Scenario -->|"positive and negative"| Effect
    Effect -->|"typed references"| Trace
    Trace -->|"attempt"| Results
    Results -->|"contributors"| Security
    Results -->|"measurements"| Edge
    Security -->|"scoped observations"| Report
    Edge -->|"compatible samples"| Report
```

## Check protected effects {#flow-release-boundary}

Independent issuer and trust observations are required. The draft refuses protected work while these readers are unavailable.

```mermaid
flowchart TD
    accTitle: Check protected effects
    accDescr: Independent issuer and trust observations are required. The draft refuses protected work while these readers are unavailable.
    Candidate -->|"source gates"| Preparation
    Preparation -->|"exact build"| Artifact
    Artifact -->|"separate consent"| Signing
    Signing -->|"reverify bytes and approval"| Publication
    Publication -->|"independent authority"| Activation
    Artifact -->|"missing proof"| Denied
```

## Dev PC and approved Android runtime {#flow-remote}

Private transport carries distinct registered application and management traffic. Diagnostics only consume retained evidence.

```mermaid
flowchart TD
    accTitle: Dev PC and approved Android runtime
    accDescr: Private transport carries distinct registered application and management traffic. Diagnostics only consume retained evidence.
    DevPC -->|"existing owner"| PrivateTransport
    PrivateTransport -->|"application"| Caddy
    PrivateTransport -->|"management"| SignedAPI
    Caddy -->|"ordinary requests"| FastAPI
    SignedAPI -->|"scoped requests"| FastAPI
    FastAPI -->|"phone runtime"| Termux
    Termux -->|"retained observations"| Console
```

## Follow one finding {#flow-review}

A scoped note cannot change the underlying report or approve a release.

```mermaid
flowchart TD
    accTitle: Follow one finding
    accDescr: A scoped note cannot change the underlying report or approve a release.
    Manifest -->|"checked members"| Contributors
    Contributors -->|"safe equivalence"| Group
    Group -->|"private proposal"| Review
    Review -->|"fix and test references"| Retest
    Review -->|"exception proposed"| Owner
    Retest -->|"matched evidence"| ScopedResult
    ScopedResult -->|"recurrence or scope change"| Review
```

## Map a security observation {#flow-security}

A named tool can supply direct observations for a defined scenario. Only applicable cases enter the denominator.

```mermaid
flowchart TD
    accTitle: Map a security observation
    accDescr: A named tool can supply direct observations for a defined scenario. Only applicable cases enter the denominator.
    Registry -->|"defines"| Suite
    Suite -->|"requires"| Scenario
    Tool -->|"direct evidence"| Scenario
    Scenario -->|"matched definition"| Control
    Control -->|"manual evidence missing"| Partial
    Control -->|"failed observation"| Failure
    Control -->|"all required checks"| ScopedAssessment
```

## Explain a change {#flow-selection}

Combine both sides of renames and retain every applicable gate.

```mermaid
flowchart TD
    accTitle: Explain a change
    accDescr: Combine both sides of renames and retain every applicable gate.
    Commits -->|"local diff"| Advisor
    Advisor -->|"matching rules"| Union
    Advisor -->|"missing or broad"| Fallback
    Fallback -->|"retain full check"| Union
    Union -->|"close dependencies"| OrderedPlan
    OrderedPlan -->|"review only"| Developer
```

## Inspect and reconcile a remote run {#flow-session}

Separate authorization precedes any live step. Unknown ownership stops work and preserves the original evidence.

```mermaid
flowchart TD
    accTitle: Inspect and reconcile a remote run
    accDescr: Separate authorization precedes any live step. Unknown ownership stops work and preserves the original evidence.
    Doctor -->|"local facts"| Plan
    Plan -->|"separate request"| Owner
    Owner -->|"missing evidence"| Deferred
    Owner -->|"rechecks scope"| Admission
    Admission -->|"applicable claims"| Transport
    Transport -->|"registered work"| Terminal
    Terminal -->|"revoke and settle"| Cleanup
    Cleanup -->|"verified"| Report
    Cleanup -->|"uncertain"| Recovery
    Transport -->|"interrupted"| Recovery
```

## Attempt evidence {#trace-coverage}

Only typed references can join. A clock or successful cleanup cannot fill a gap. Only explicit fixture observations can cross the request and decision boundary.

| Stage | Owner | Safe reference inputs | Possible parent and basis |
| --- | --- | --- | --- |
| runner | fixture | case | none |
| browser | playwright | case step request_id | runner / case |
| api | fastapi | request_id operation_id command_id trace_id route status_code | browser / request_id |
| policy | opa | request_id decision_id revision reason_code | api / request_id |
| command | nats | command_id operation_id trace_id | api / command_id, api / operation_id |
| event | nats | event_id command_id trace_id generation | command / command_id, command / trace_id |
| worker | worker | command_id event_id delivery | command / command_id, event / event_id |
| agent | node-agent | command_id event_id delivery | command / command_id, event / event_id |
| supervisor | supervisor | operation_id | none |
| ack | jetstream | command_id event_id delivery | worker / event_id delivery, agent / event_id delivery |
| journal | sqlite | operation_id event_id generation | event / event_id, api / operation_id |
| projection | prepared-read | operation_id event_id generation | journal / operation_id generation, event / event_id |
| assertion | consumer | generation case step expected observed | projection / generation, browser / case step |
| recovery | owner | operation_id | journal / operation_id |
| cleanup | owner | case operation_id | runner / case |


## Report formats and failure signals {#adapters}

| Report | Scope and source |
| --- | --- |
| allure | Local validation command result / sourceCommit / UUID |
| controller | Coordinated v2 / private run / optional proposal binding |
| isolated | Isolated v1 / scenario outcomes / cleanup and resource observations |
| junit | Playwright JUnit / test case / no inferred retries |
| playwright | Playwright JSON / spec and project / retry plus one / private attachment kinds |
| pytest | pytest JUnit / test case / optional fixture evidence |
| security | Unified 1.0.0 / tool suites and phone runs / counts only |
| validation | Validation manifest v2 / original command exit |
| vitest | Vitest JSON / assertionResults / explicit local output only |


Incomplete scope, mixed pins, equal receipts and different sources without consent prevent a delta. A second attempt never removes a first failure. Unknown signals require investigation.

| Evidence code | Derived category |
| --- | --- |
| ADMISSION_UNPROVEN | RESOURCE |
| AssertionError | ASSERTION_SIGNAL |
| CONFLICT | RECOVERY |
| CONTRACT_MISMATCH | CONTRACT |
| FIXTURE_INVALID | FIXTURE |
| FileNotFoundError | ENVIRONMENT |
| INTERRUPTED | INTERRUPTION |
| ModuleNotFoundError | ENVIRONMENT |
| P4_RUN_PROCESS_OBSERVATION_UNCERTAIN | RESOURCE |
| P5_ACCOUNTING_COVERAGE_INCOMPLETE | RESOURCE |
| TOOL_MISSING | ENVIRONMENT |
| UNKNOWN | UNKNOWN |
| harness_session_expired | POLICY |
| harness_session_revoked | POLICY |
| owner_authorization_required | POLICY |
| qualification_interrupt_phase_invalid | FIXTURE |


## Contract fixtures {#invariants}

Fixed seeds 682, 683, 1701. The first failing prefix is retained.

| Rule | Invariant | Provider | Consumer |
| --- | --- | --- | --- |
| INV-01 | Denied requests create no successful session | [harness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/pocket-lab-final-structure/runtime/api_fastapi/routers/harness.py) | [test_lite_harness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_harness.py) |
| INV-02 | Duplicate delivery cannot multiply an acknowledged effect | [nats_bus.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/pocket-lab-final-structure/runtime/api_fastapi/services/nats_bus.py) | [test_lite_command_attention_audit_idempotency.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_command_attention_audit_idempotency.py) |
| INV-03 | Expired or revoked permission cannot open work | [lite_harness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/pocket-lab-final-structure/runtime/api_fastapi/services/lite_harness.py) | [test_lite_harness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_harness.py) |
| INV-04 | Unknown review eligibility cannot grant activation | [TrustedLifecyclePanel.jsx](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/src/lite/components/TrustedLifecyclePanel.jsx) | [TrustedLifecyclePanel.test.jsx](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/src/lite/components/TrustedLifecyclePanel.test.jsx) |
| INV-05 | Preserve writes newer than the promoted database | [backend_runtime_promotion.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/backend_runtime_promotion.py) | [test_lite_backend_runtime_promotion.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_backend_runtime_promotion.py) |
| INV-06 | A failed migration cannot publish a partial receipt | [migrations.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/pocket-lab-final-structure/runtime/api_fastapi/db/migrations.py) | [test_lite_sqlite_migrations.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_sqlite_migrations.py) |
| INV-07 | Diagnostics cannot replace reservation or coordination | [assurance_contract.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_contract.py) | [test_assurance_contract.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_contract.py) |
| INV-08 | Attempts and evidence identities remain distinct | [assurance_results.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_results.py) | [test_assurance_invariants.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_invariants.py) |
| INV-09 | Synthetic metadata grants no additional capability | [pocketlab.rego](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/security/policies/opa/pocketlab/pocketlab.rego) | [harness_test.rego](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/security/policies/opa/pocketlab/harness_test.rego) |
| INV-10 | Publish sanitized projections only | [assurance_reference.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/docs/assurance_reference.py) | [test_assurance_reference.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/docs/test_assurance_reference.py) |


## Disposable scenarios {#experiments}

All descriptions are read only. One fixture at a time, one action, 45 seconds per test. Existing isolated owner observations require independent evidence. Retain incomplete claims.

Prerequisites · fixed-disposable-owner, exact-source-run, private-root, independent-authorization, capacity-and-claim, known-process-identity, verified-steady-state

Stop conditions · identity-change, lost-authority, unknown-capacity, unrelated-effect, deadline, unexpected-result, uncertain-cleanup

| ID | Owner scenario | Rule | Steady state | Transition | Recovery | Fixture |
| --- | --- | --- | --- | --- | --- | --- |
| agent-restart | owned_agent_crash_recovery | INV-07 | Bound agent and supervisor | Interrupt the marked agent group | Observe replacement and heartbeat | [test_assurance_experiments.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_experiments.py) |
| api-restart | owned_api_crash_recovery | INV-09 | Owned API ready | Restart owned API once | Wait for API readiness | [test_assurance_experiments.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_experiments.py) |
| delayed-view | fixture only | INV-04 | Read only view | Delay current trust observation | Rerender with fresh evidence | [TrustedLifecyclePanel.test.jsx](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/src/lite/components/TrustedLifecyclePanel.test.jsx) |
| denial | destination_authorization_negative | INV-01 | Bound destination | Reject unknown destination | Require rejection and unchanged destination | [test_lite_harness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_harness.py) |
| migration-abort | fixture only | INV-06 | Empty private store | Fail a migration transaction | Verify rollback before valid migration | [test_lite_sqlite_migrations.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_sqlite_migrations.py) |
| nats-restart | nats_restart_reconnect | INV-02 | Isolated JetStream ready | Restart disposable broker | Require JetStream and agent reconnect | [test_lite_command_attention_audit_idempotency.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_command_attention_audit_idempotency.py) |
| newer-write | fixture only | INV-05 | Interrupted simulation | Commit after promoted image | Refuse restore and retain checkpoint | [test_lite_backend_runtime_promotion.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_backend_runtime_promotion.py) |
| webdav-503 | webdav_503_retry | INV-02 | Private destination ready | One unavailable PUT | Check bounded retry and original bytes | [test_assurance_experiments.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_experiments.py) |
| worker-restart | owned_worker_crash_recovery | INV-02 | Owned worker ready | Restart owned worker once | Check replacement and agent heartbeat | [test_assurance_experiments.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_experiments.py) |


[Debugging](../../../development/assurance/debugging.md) · [Resilience](../../../development/assurance/resilience.md) · [Qualification](../../../development/assurance/qualification-bc.md)

## Security evidence {#security-mapping}

Source definitions only. Use the [review guide](../../../development/assurance/security.md) and [edge guide](../../../development/assurance/edge.md) with a private receipt. No installation, observed coverage or certification is implied. [assurance_controls.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_controls.py) · [test_lite_security_assurance_scenario_contracts.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_scenario_contracts.py) · [ASVS edition](https://github.com/OWASP/ASVS/releases/tag/v5.0.0_release)

| Requirement | Control | Surface | Applicability | Required cases | Additional review |
| --- | --- | --- | --- | --- | --- |
| v5.0.0-3.3.2 | CTRL-HUMAN-SESSION-CSRF | browser | Browser session cookie isolation | cookie-security-posture | Review SameSite choices against each cookie purpose |
| v5.0.0-3.5.1 | CTRL-HUMAN-SESSION-CSRF | API | Origin checks on protected mutations | cross-origin-session-abuse, csrf-protected-mutation | Review authenticated mutations and preflight assumptions |
| v5.0.0-8.2.2 | CTRL-API-CONTROL | recovery | Foreign recovery object rejection for the selected synthetic identity | authorization-resource-boundary, recovery-object-authorization | Scoped observations |


| Suite | Owner | Existing profile | Maximum seconds | Explicit | Qualification only |
| --- | --- | --- | --- | --- | --- |
| adversarial | worker | none | 600 | True | True |
| deep | worker | full | 7200 | True | False |
| smoke | worker | quick | 1200 | False | False |
| standard | worker | quick | 1800 | False | False |


| Tool | Lane | Capability | Class | Timeout seconds | Suites |
| --- | --- | --- | --- | --- | --- |
| bandit | dev_pc_static | security.assurance.sast | medium | 300 | standard, deep |
| cosign | dev_pc_static | security.assurance.sca | small | 120 | standard, deep |
| ffuf | dev_pc_live_runtime | security.assurance.api | medium | 180 | deep, adversarial |
| gitleaks | dev_pc_static | security.assurance.sast | medium | 300 | smoke, standard, deep |
| grype | dev_pc_static | security.assurance.sca | heavy | 900 | deep |
| httpx | dev_pc_live_runtime | security.assurance.runtime | small | 180 | standard, deep, adversarial |
| hurl | dev_pc_live_runtime | security.assurance.api | medium | 180 | standard, deep, adversarial |
| k6 | dev_pc_live_runtime | security.assurance.runtime | heavy | 900 | deep, adversarial |
| katana | dev_pc_live_runtime | security.assurance.api | medium | 180 | deep, adversarial |
| lynis | server_phone_worker | security.assurance.passive | heavy | 7200 | smoke, standard, deep |
| mitmdump | dev_pc_live_runtime | security.assurance.api | medium | 180 | standard, deep, adversarial |
| nats-cli | dev_pc_live_runtime | security.assurance.runtime | small | 180 | deep, adversarial |
| nmap | dev_pc_live_runtime | security.assurance.passive | medium | 120 | standard, deep, adversarial |
| npm-audit | dev_pc_static | security.assurance.sca | medium | 180 | standard, deep |
| nuclei | dev_pc_live_runtime | security.assurance.api | heavy | 300 | standard, deep, adversarial |
| opa | server_phone_worker | security.assurance.runtime | small | 30 | smoke, standard, deep, adversarial |
| osv-scanner | dev_pc_static | security.assurance.sca | medium | 300 | standard, deep |
| owasp-zap | dev_pc_live_runtime | security.assurance.api | heavy | 900 | deep, adversarial |
| pip-audit | dev_pc_static | security.assurance.sca | small | 180 | standard, deep |
| playwright | dev_pc_live_runtime | security.assurance.api | heavy | 900 | standard, deep, adversarial |
| playwright-runtime | dev_pc_live_runtime | security.assurance.api | medium | 180 | standard, deep, adversarial |
| pocketlab-runtime-360 | dev_pc_live_runtime | security.assurance.runtime | medium | 120 | standard, deep, adversarial |
| pocketlab-security | server_phone_worker | security.assurance.sca | heavy | 7200 | smoke, standard, deep |
| schemathesis | dev_pc_live_runtime | security.assurance.api | heavy | 600 | standard, deep, adversarial |
| semgrep | dev_pc_static | security.assurance.sast | heavy | 600 | standard, deep |
| syft | dev_pc_static | security.assurance.sca | heavy | 900 | deep |
| testssl.sh | dev_pc_live_runtime | security.assurance.api | medium | 300 | standard, deep, adversarial |
| tlsx | dev_pc_live_runtime | security.assurance.api | small | 180 | standard, deep, adversarial |
| trivy | server_phone_worker | security.assurance.sca | heavy | 7200 | smoke, standard, deep |
| tshark | dev_pc_live_runtime | security.assurance.passive | medium | 180 | standard, deep, adversarial |
| websocat | dev_pc_live_runtime | security.assurance.api | small | 180 | standard, deep, adversarial |


| Scenario | Safety | Suites | Evidence tools | Controls | Attack paths |
| --- | --- | --- | --- | --- | --- |
| adversarial-negative-auth-probes | SAFE_ACTIVE | adversarial | owner | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-01, AP-02, AP-03, AP-04, AP-09, AP-10 |
| android-termux-host-hardening | PASSIVE | deep | pocketlab-runtime-360, lynis, trivy, nmap | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-02, AP-07 |
| app-install-authority-boundary | SAFE_ACTIVE | standard, deep, adversarial | pocketlab-runtime-360, opa | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-01, AP-04, AP-11 |
| app-package-provenance | PASSIVE | deep | pocketlab-runtime-360, cosign, syft, trivy | CTRL-SUPPLY-CHAIN, CTRL-EXPLICIT-PROMOTION | AP-05 |
| approval-continuation-replay | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360, opa, hurl | CTRL-WEBAUTHN-ASSURANCE, CTRL-INDEPENDENT-APPROVAL-CONTINUATION | AP-13 |
| attack-path-inventory | PASSIVE | standard, deep | owner | CTRL-EVIDENCE-SANITIZE | AP-01, AP-02, AP-03, AP-04, AP-05, AP-06, AP-07, AP-08, AP-09, AP-10, AP-11, AP-12, AP-13, AP-14 |
| audit-event-attribution | PASSIVE | standard, deep | pocketlab-runtime-360 | CTRL-EVIDENCE-SANITIZE, CTRL-API-CONTROL | AP-06, AP-10, AP-13 |
| authorization-resource-boundary | SAFE_ACTIVE | standard, deep, adversarial | pocketlab-runtime-360, schemathesis, opa, hurl | CTRL-API-CONTROL, CTRL-OPA-FAIL-CLOSED, CTRL-ENTERPRISE-ROLE-FINAL-OWNER | AP-10, AP-11, AP-13 |
| backup-confidentiality-integrity | PASSIVE | deep, adversarial | pocketlab-runtime-360, hurl | CTRL-EVIDENCE-SANITIZE, CTRL-EXPLICIT-PROMOTION, CTRL-API-CONTROL | AP-08 |
| browser-network-egress-contract | SAFE_ACTIVE | standard, deep, adversarial | playwright-runtime, nmap, playwright, tshark | CTRL-BROWSER-NATS, CTRL-API-CONTROL | AP-01, AP-07 |
| browser-origin-control-plane-bypass | SAFE_ACTIVE | standard, deep, adversarial | playwright-runtime, pocketlab-runtime-360, owasp-zap, playwright, mitmdump, tshark | CTRL-BROWSER-NATS, CTRL-API-CONTROL, CTRL-BROWSER-SHELL | AP-01, AP-02, AP-07 |
| caddy-proof-strip | SAFE_ACTIVE | smoke, standard, deep, adversarial | nuclei, owasp-zap, schemathesis, testssl.sh | CTRL-API-CONTROL | AP-01, AP-02, AP-07, AP-09 |
| control-plane-ownership | PASSIVE | smoke, standard, deep | owner | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-01, AP-02, AP-04, AP-06 |
| cookie-security-posture | PASSIVE | standard, deep | playwright | CTRL-HUMAN-SESSION-CSRF | AP-09 |
| cross-origin-session-abuse | SAFE_ACTIVE | standard, deep, adversarial | playwright-runtime, pocketlab-runtime-360, owasp-zap, playwright | CTRL-HUMAN-SESSION-CSRF, CTRL-API-CONTROL | AP-01, AP-09 |
| csrf-protected-mutation | SAFE_ACTIVE | standard, deep, adversarial | pocketlab-runtime-360, playwright-runtime, owasp-zap, playwright, hurl | CTRL-HUMAN-SESSION-CSRF, CTRL-API-CONTROL, CTRL-OPA-FAIL-CLOSED | AP-09, AP-11 |
| dependency-confusion-and-lock-integrity | PASSIVE | deep | pocketlab-runtime-360, osv-scanner, syft, grype, pip-audit, npm-audit | CTRL-SUPPLY-CHAIN | AP-05 |
| device-invite-replay-and-misbinding | SAFE_ACTIVE | standard, deep, adversarial | pocketlab-runtime-360, hurl | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-03, AP-09 |
| duplicate-operation-flood | SAFE_ACTIVE | deep, adversarial | k6, hurl | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS, CTRL-INDEPENDENT-APPROVAL-CONTINUATION | AP-04, AP-13 |
| evidence-redaction | PASSIVE | smoke, standard, deep, adversarial | owner | CTRL-EVIDENCE-SANITIZE | AP-05, AP-06, AP-08 |
| harness-auth-boundary | SAFE_ACTIVE | smoke, standard, deep, adversarial | owner | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-01, AP-02, AP-03, AP-04, AP-09, AP-10 |
| harness-default-off | PASSIVE | smoke, standard, deep | owner | CTRL-API-CONTROL, CTRL-EVIDENCE-SANITIZE | AP-01, AP-02, AP-03 |
| hidden-route-and-debug-surface | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360, nuclei, owasp-zap, katana, httpx, ffuf | CTRL-API-CONTROL | AP-01, AP-07 |
| malformed-api-state-machine | SAFE_ACTIVE | standard, deep, adversarial | pocketlab-runtime-360, schemathesis, owasp-zap, hurl | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS, CTRL-OPA-FAIL-CLOSED, CTRL-INDEPENDENT-APPROVAL-CONTINUATION | AP-04, AP-11, AP-08, AP-12, AP-13 |
| nats-command-replay-integrity | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360, nats-cli, hurl | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-04 |
| owner-session-lifecycle | SAFE_ACTIVE | standard, deep, adversarial | playwright-runtime, playwright | CTRL-HUMAN-SESSION-CSRF, CTRL-WEBAUTHN-ASSURANCE | AP-09, AP-10 |
| policy-known-good-recovery | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360, opa, hurl | CTRL-POLICY-REVISION-LIFECYCLE, CTRL-OPA-FAIL-CLOSED | AP-11, AP-12 |
| policy-readiness | PASSIVE | standard, deep | opa | CTRL-POLICY-REVISION-LIFECYCLE | AP-11, AP-12, AP-14 |
| proxy-header-trust-confusion | SAFE_ACTIVE | standard, deep, adversarial | pocketlab-runtime-360, owasp-zap, nuclei, hurl, mitmdump | CTRL-API-CONTROL, CTRL-HUMAN-SESSION-CSRF | AP-01, AP-07, AP-09 |
| pwa-offline-secret-retention | SAFE_ACTIVE | standard, deep, adversarial | playwright-runtime, playwright | CTRL-EVIDENCE-SANITIZE, CTRL-HUMAN-SESSION-CSRF | AP-06, AP-09 |
| rate-limit-and-admission-resilience | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360, owasp-zap, k6 | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS, CTRL-OPA-FAIL-CLOSED | AP-04, AP-07, AP-11 |
| recovery-object-authorization | SAFE_ACTIVE | standard, deep, adversarial | pocketlab-runtime-360, schemathesis | CTRL-API-CONTROL, CTRL-EXPLICIT-PROMOTION | AP-08, AP-11 |
| release-artifact-tamper | PASSIVE | deep, adversarial | pocketlab-runtime-360, cosign, syft, grype | CTRL-SUPPLY-CHAIN, CTRL-EXPLICIT-PROMOTION | AP-05 |
| remote-access-truthfulness | PASSIVE | standard, deep | pocketlab-runtime-360, nmap, playwright, httpx | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-07, AP-12 |
| restore-transaction-integrity | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360, hurl | CTRL-EXPLICIT-PROMOTION, CTRL-API-CONTROL | AP-08 |
| runtime-env-secret-boundary | PASSIVE | deep, standard | pocketlab-runtime-360, gitleaks, trivy, playwright | CTRL-EVIDENCE-SANITIZE, CTRL-API-CONTROL | AP-01, AP-05, AP-06 |
| runtime-readiness | PASSIVE | smoke, standard, deep, adversarial | nmap, testssl.sh | CTRL-API-CONTROL | AP-07, AP-11, AP-12 |
| security-evidence-poisoning | PASSIVE | deep, adversarial, standard | pocketlab-runtime-360, gitleaks, semgrep, hurl | CTRL-EVIDENCE-SANITIZE, CTRL-EXPLICIT-PROMOTION | AP-06 |
| security-projection | PASSIVE | smoke, standard, deep | pocketlab-security, lynis, trivy | CTRL-EVIDENCE-SANITIZE, CTRL-EXECUTION-OWNERS | AP-04, AP-05, AP-06, AP-08 |
| service-worker-version-integrity | SAFE_ACTIVE | standard, deep, adversarial | playwright-runtime, playwright | CTRL-SUPPLY-CHAIN, CTRL-API-CONTROL, CTRL-HUMAN-SESSION-CSRF | AP-05, AP-09 |
| slow-client-resource-exhaustion | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360, k6 | CTRL-API-CONTROL | AP-07, AP-11 |
| source-boundaries | PASSIVE | standard, deep, adversarial | bandit, semgrep, gitleaks | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS, CTRL-EVIDENCE-SANITIZE | AP-01, AP-02, AP-04, AP-05, AP-07 |
| tailnet-service-exposure | PASSIVE | standard, deep, adversarial | pocketlab-runtime-360, nmap, testssl.sh, httpx, tlsx | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | AP-07 |
| temporary-exception-scope-bypass | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360, opa, hurl | CTRL-TEMPORARY-EXCEPTION-SCOPE, CTRL-OPA-FAIL-CLOSED | AP-14 |
| threat-model-integrity | PASSIVE | smoke, standard, deep | owner | CTRL-EVIDENCE-SANITIZE | AP-01, AP-02, AP-03, AP-04, AP-05, AP-06, AP-07, AP-08, AP-09, AP-10, AP-11, AP-12, AP-13, AP-14 |
| tls-identity-drift | PASSIVE | standard, deep, adversarial | pocketlab-runtime-360, testssl.sh, tlsx, httpx | CTRL-API-CONTROL | AP-07, AP-09 |
| unicode-log-and-ui-injection | PASSIVE | deep, adversarial, standard | playwright-runtime, pocketlab-runtime-360, semgrep, playwright | CTRL-EVIDENCE-SANITIZE, CTRL-API-CONTROL, CTRL-HUMAN-SESSION-CSRF | AP-06, AP-09 |
| webauthn-challenge-boundary | SAFE_ACTIVE | deep, adversarial | playwright-runtime | CTRL-WEBAUTHN-ASSURANCE | AP-09, AP-10, AP-13 |
| webauthn-origin-rpid-mismatch | PASSIVE | deep, adversarial | playwright | CTRL-WEBAUTHN-ASSURANCE | AP-09, AP-10, AP-13 |
| websocket-auth-boundary | SAFE_ACTIVE | standard, deep, adversarial | playwright-runtime, pocketlab-runtime-360, playwright, websocat | CTRL-HUMAN-SESSION-CSRF, CTRL-API-CONTROL | AP-01, AP-09 |
| worker-reconnect-command-integrity | SAFE_ACTIVE | deep, adversarial | pocketlab-runtime-360 | CTRL-EXECUTION-OWNERS, CTRL-API-CONTROL | AP-04, AP-07 |


## Private review transitions {#review-transitions}

| From | Advisory successor |
| --- | --- |
| OPEN | UNDER_REVIEW |
| REOPENED | UNDER_REVIEW |
| UNDER_REVIEW | CONFIRMED, NOT_AFFECTED, DEFERRED |
| CONFIRMED | REMEDIATION_PLANNED, EXCEPTION_PROPOSED, DEFERRED |
| REMEDIATION_PLANNED | FIX_PROPOSED, DEFERRED |
| FIX_PROPOSED | REOPENED |
| DEFERRED | REOPENED |
| NOT_AFFECTED | REOPENED |
| EXCEPTION_PROPOSED | REOPENED |


Expiry and changed scope reopen review. VERIFIED_RESOLVED refers to an exact static retest and the referenced cases. REGRESSED requires an intermediate verified absence. Neither accepts risk.

Local SARIF 2.1.0 includes ruleId, level where known, a generic message, tracked location, partialFingerprints and omission count. Use only the explicit JSON route. No upload. [sarif.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/sarif.schema.json)

## Evidence classes {#edge-roles}

| Scope | Existing route | Role | Observation | Limit |
| --- | --- | --- | --- | --- |
| hosted-source | lite:check | collector | Hosted checkout and source fixtures | No device proof |
| hosted-mock | lite:test:e2e:mocked | renderer | Hosted mocked browser | No live latency |
| hosted-live | lite:ui:perf:qualified | renderer | Hosted browser report | No deployment inference |
| mock-browser | lite:test:e2e:mocked | renderer | Local mocked interaction | No backend timing |
| live-browser | lite:ui:perf:qualified | renderer | Qualified browser interaction | No physical equivalence |
| browser-tests | lite:test:e2e:mocked | renderer | Per-attempt browser result | No frame gate inference |
| controller | lite:lifecycle:runtime:controller | controller | Coordinated disposable run | Prepare cannot prove cutover |
| isolated | lite:photo-backup:candidate:full | server | Isolated service scenarios | No physical inference |
| wsl2 | lite:lifecycle:runtime:controller | controller | Guest workspace | Independent backing reserve required |
| linux | lite:test:backend | controller | Native local toolchain | No Android parity |
| windows | lite:test:backend | controller | Native tool subset | POSIX custody unavailable |
| macos | lite:test:backend | controller | Future platform | Unavailable in current qualification |
| android-browser | lite:ui:perf:android:baseline | renderer | Physical Chrome baseline | No Termux host proof |
| android-pair | lite:photo-backup:candidate:android:qualify | server | Disposable Android server | Exact artifact only |
| android-pair | lite:photo-backup:candidate:android:qualify | secondary | Disposable secondary | Selected route only |
| termux | lite:test:android | server | Android smoke | Independent Owner admission |


## Comparable measurements {#edge-metrics}

Methods and gates · [litePerformanceBudget.js](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/src/performance/litePerformanceBudget.js) · [liteAndroidBaselinePolicy.js](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/src/performance/liteAndroidBaselinePolicy.js) · [check-ui-performance-evidence.mjs](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/check-ui-performance-evidence.mjs)

| Metric | Unit | Provider | Direction |
| --- | --- | --- | --- |
| battery_level_percent | percent | Android state | context |
| destination_bytes | bytes | isolated destination | context |
| duration_ms | ms | Playwright attempt | lower |
| evidence_bytes | bytes | selected receipt length | context |
| free_bytes | bytes | Android filesystem | context |
| gate_severe_frame_ratio | ratio | frame sampler | lower |
| gate_smooth_frame_ratio | ratio | frame sampler | higher |
| load_1m | load | Android load average | context |
| max_event_duration_ms | ms | browser observer | lower |
| max_frame_ms | ms | frame sampler | lower |
| max_long_animation_frame_ms | ms | browser observer | lower |
| max_long_task_ms | ms | browser observer | lower |
| memory_available_bytes | bytes | Android MemAvailable | context |
| p50_frame_ms | ms | frame sampler | lower |
| p95_frame_ms | ms | frame sampler | lower |
| plugged | code | Android battery service | context |
| react_commit_p95_ms | ms | React profiler | lower |
| root_bytes | bytes | isolated tree | context |
| rss_kib | KiB | isolated sampled RSS | context |
| run_root_bytes | bytes | Android disposable tree | context |
| run_root_files | files | Android disposable tree | context |
| runtime_root_bytes | bytes | isolated runtime | context |
| target_severe_frame_ratio | ratio | frame sampler | lower |
| target_smooth_frame_ratio | ratio | frame sampler | higher |
| thermal_status | code | Android thermal service | context |


Pairing requires owner, lane, role, case, method, policy, platform, arch, runtime, browser, viewport, theme, fixture, topology, cache, load, clock, window, device, conditions, checkout_kind, sample_method. Each unknown or changed field produces an unmatched reason. A source change requires consent. No missing measurement becomes zero.

Native classifications · WITHIN_BASELINE, APP_INCREMENTAL_COST, PLATFORM_DOMINATED, MIXED, INCONCLUSIVE

Formats · ui, android, physical, playwright, controller, isolated. Fixed selectors only. No machine names, addresses, arbitrary paths, raw logs or credentials. [Independent evidence matrix](../../../development/assurance/qualification-d.md).

## Remote perspectives {#remote-lanes}

[Guide](../../../development/assurance/remote.md) · [Independent gates](../../../development/assurance/qualification-remote.md). Task links identify related owners. S4 has no live grant. S6 requires an isolated owner. A mixed suite cannot be selected as a browser-only route.

| ID | Target | Perspective | Related task | Tier | Role | Custody |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | checkout | source | lite:docs:supply-chain:capture | L1 | developer | toolchain |
| S2 | termux | caddy-tls | lite:ui:perf:qualified | L1 | ordinary-client | browser |
| S3 | termux | signed-loopback | lite:security:assurance:smoke | L1 | security-assurance-runner | worker |
| S4 | termux | ordinary-workflow | lite:ui:perf:qualified | L2 | scoped-non-owner | domain |
| S5 | termux | native-readback | lite:test:android | L1 | physical-owner | physical |
| S6 | disposable-devpc | isolated | lite:photo-backup:candidate:full | L3 | isolated-owner | controller |


| Profile | Worker | External | Maximum seconds |
| --- | --- | --- | --- |
| smoke | 8 | 0 | 1200 |
| standard | 11 | 22 | 1800 |
| deep | 11 | 39 | 7200 |
| adversarial | 6 | 32 | 600 |


## Remote control pairs {#remote-packs}

| Pack | Focus | Positive | Negative and readback |
| --- | --- | --- | --- |
| access | Identity and access | Read the owned object | Foreign role denied with unchanged object |
| fleet | Fleet and invitations | Accept a bound invitation once | Reject reuse without another enrollment |
| policy | Policy and approvals | Current scoped decision | Expired scope denied without a new grant |
| command | Command integrity | One acknowledged effect | Duplicate delivery leaves one receipt |
| browser | PWA and offline | Fresh same-origin view | Revoked context cannot reuse protected state |
| transport | Proxy and listeners | Expected route and identity | No proof forwarding or unintended exposure |
| supply | Source and artifacts | Known manifest matches | Mismatched bytes cannot authorize activation |
| recovery | Durable recovery | Current committed generation | Old restore cannot replace newer writes |
| resource | Resource admission | Within-budget observation | Refuse missing capacity without work |
| evidence | Evidence integrity | Current scoped receipt | Unbound evidence cannot establish a pass |


## Component coverage {#remote-cases}

51 distinct scenario definitions at registry version 1.1.0. Contributors are candidates for evidence. Each perspective needs its own scope and cleanup proof.

| Pack | Scenario | Components | Views | Adapter | Capability | Controls | Registered contributors | Additional proof |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| access | harness-default-off | FastAPI OPA | S3 | configuration_posture | security.assurance.passive | CTRL-API-CONTROL, CTRL-EVIDENCE-SANITIZE | worker receipt | owner evidence required |
| access | harness-auth-boundary | FastAPI OPA | S3 | authenticated_admission_posture | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | worker receipt | owner evidence required |
| access | adversarial-negative-auth-probes | FastAPI OPA | S3 | fixed_negative_auth_probes | security.assurance.api | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | worker receipt | owner evidence required |
| access | authorization-resource-boundary | FastAPI Access OPA | S2 S4 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-OPA-FAIL-CLOSED, CTRL-ENTERPRISE-ROLE-FINAL-OWNER | pocketlab-runtime-360, schemathesis, opa, hurl | fixture only / scoped-read / INV-01 |
| access | recovery-object-authorization | FastAPI Recovery SQLite | S2 S4 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXPLICIT-PROMOTION | pocketlab-runtime-360, schemathesis | domain owner required |
| access | app-install-authority-boundary | FastAPI Apps Worker | S3 S4 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | pocketlab-runtime-360, opa | domain owner required |
| access | webauthn-challenge-boundary | PWA Access | S2 S4 | dev_pc_browser_runtime_evidence | security.assurance.api | CTRL-WEBAUTHN-ASSURANCE | playwright-runtime | human review |
| access | webauthn-origin-rpid-mismatch | PWA Access | S2 S4 | dev_pc_live_runtime_evidence | security.assurance.threat_scenario | CTRL-WEBAUTHN-ASSURANCE | playwright | human review |
| fleet | device-invite-replay-and-misbinding | Fleet FastAPI SQLite | S3 S4 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | pocketlab-runtime-360, hurl | fixture only / one-use / INV-03 |
| fleet | remote-access-truthfulness | Fleet Agent Supervisor | S2 S5 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | pocketlab-runtime-360, nmap, playwright, httpx | physical proof required |
| policy | policy-readiness | OPA Rules | S3 | existing_opa_status | security.assurance.runtime | CTRL-POLICY-REVISION-LIFECYCLE | opa | owner evidence required |
| policy | approval-continuation-replay | OPA Rules SQLite | S3 S4 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-WEBAUTHN-ASSURANCE, CTRL-INDEPENDENT-APPROVAL-CONTINUATION | pocketlab-runtime-360, opa, hurl | domain owner required |
| policy | temporary-exception-scope-bypass | OPA Rules SQLite | S3 S4 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-TEMPORARY-EXCEPTION-SCOPE, CTRL-OPA-FAIL-CLOSED | pocketlab-runtime-360, opa, hurl | fixture only / expiry / INV-03 |
| policy | policy-known-good-recovery | OPA Rules Recovery | S3 S6 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-POLICY-REVISION-LIFECYCLE, CTRL-OPA-FAIL-CLOSED | pocketlab-runtime-360, opa, hurl | isolation required |
| command | control-plane-ownership | NATS JetStream Worker | S3 | worker_execution_receipt | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | worker receipt | owner evidence required |
| command | nats-command-replay-integrity | NATS JetStream Worker SQLite | S3 S6 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | pocketlab-runtime-360, nats-cli, hurl | fixture only / one-effect / INV-02 |
| command | worker-reconnect-command-integrity | NATS JetStream Worker SQLite | S3 S6 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-EXECUTION-OWNERS, CTRL-API-CONTROL | pocketlab-runtime-360 | isolation required |
| command | duplicate-operation-flood | NATS JetStream Worker SQLite | S3 S6 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS, CTRL-INDEPENDENT-APPROVAL-CONTINUATION | k6, hurl | isolation required |
| browser | browser-origin-control-plane-bypass | PWA Caddy FastAPI | S2 | dev_pc_browser_runtime_evidence | security.assurance.api | CTRL-BROWSER-NATS, CTRL-API-CONTROL, CTRL-BROWSER-SHELL | playwright-runtime, pocketlab-runtime-360, owasp-zap, playwright, mitmdump, tshark | owner evidence required |
| browser | browser-network-egress-contract | PWA Caddy FastAPI | S2 | dev_pc_browser_runtime_evidence | security.assurance.api | CTRL-BROWSER-NATS, CTRL-API-CONTROL | playwright-runtime, nmap, playwright, tshark | owner evidence required |
| browser | service-worker-version-integrity | PWA Caddy FastAPI | S2 | dev_pc_browser_runtime_evidence | security.assurance.api | CTRL-SUPPLY-CHAIN, CTRL-API-CONTROL, CTRL-HUMAN-SESSION-CSRF | playwright-runtime, playwright | owner evidence required |
| browser | cookie-security-posture | PWA Caddy FastAPI | S2 | dev_pc_live_runtime_evidence | security.assurance.api | CTRL-HUMAN-SESSION-CSRF | playwright | owner evidence required |
| browser | owner-session-lifecycle | PWA Access FastAPI | S2 S4 | dev_pc_browser_runtime_evidence | security.assurance.api | CTRL-HUMAN-SESSION-CSRF, CTRL-WEBAUTHN-ASSURANCE | playwright-runtime, playwright | domain owner required |
| browser | pwa-offline-secret-retention | PWA Access FastAPI | S2 S4 | dev_pc_browser_runtime_evidence | security.assurance.api | CTRL-EVIDENCE-SANITIZE, CTRL-HUMAN-SESSION-CSRF | playwright-runtime, playwright | domain owner required |
| browser | cross-origin-session-abuse | PWA Access FastAPI | S2 S4 | dev_pc_browser_runtime_evidence | security.assurance.api | CTRL-HUMAN-SESSION-CSRF, CTRL-API-CONTROL | playwright-runtime, pocketlab-runtime-360, owasp-zap, playwright | domain owner required |
| browser | csrf-protected-mutation | PWA Access FastAPI | S2 S4 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-HUMAN-SESSION-CSRF, CTRL-API-CONTROL, CTRL-OPA-FAIL-CLOSED | pocketlab-runtime-360, playwright-runtime, owasp-zap, playwright, hurl | domain owner required |
| browser | websocket-auth-boundary | PWA Access FastAPI | S2 S4 | dev_pc_browser_runtime_evidence | security.assurance.api | CTRL-HUMAN-SESSION-CSRF, CTRL-API-CONTROL | playwright-runtime, pocketlab-runtime-360, playwright, websocat | domain owner required |
| transport | caddy-proof-strip | Caddy FastAPI | S2 S3 | fixed_caddy_probe | security.assurance.api | CTRL-API-CONTROL | nuclei, owasp-zap, schemathesis, testssl.sh | owner evidence required |
| transport | proxy-header-trust-confusion | Caddy FastAPI | S2 S3 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-HUMAN-SESSION-CSRF | pocketlab-runtime-360, owasp-zap, nuclei, hurl, mitmdump | owner evidence required |
| transport | hidden-route-and-debug-surface | Caddy FastAPI | S2 S3 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL | pocketlab-runtime-360, nuclei, owasp-zap, katana, httpx, ffuf | owner evidence required |
| transport | tls-identity-drift | Caddy | S2 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL | pocketlab-runtime-360, testssl.sh, tlsx, httpx | owner evidence required |
| transport | tailnet-service-exposure | Caddy Termux | S2 S5 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | pocketlab-runtime-360, nmap, testssl.sh, httpx, tlsx | physical proof required |
| transport | android-termux-host-hardening | Android Termux PM2 Agent Supervisor | S5 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS | pocketlab-runtime-360, lynis, trivy, nmap | physical proof required |
| transport | runtime-env-secret-boundary | Termux FastAPI | S1 S5 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-EVIDENCE-SANITIZE, CTRL-API-CONTROL | pocketlab-runtime-360, gitleaks, trivy, playwright | physical proof required |
| supply | release-artifact-tamper | Release Apps | S1 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-SUPPLY-CHAIN, CTRL-EXPLICIT-PROMOTION | pocketlab-runtime-360, cosign, syft, grype | owner evidence required |
| supply | dependency-confusion-and-lock-integrity | Release Apps | S1 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-SUPPLY-CHAIN | pocketlab-runtime-360, osv-scanner, syft, grype, pip-audit, npm-audit | owner evidence required |
| supply | app-package-provenance | Release Apps | S1 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-SUPPLY-CHAIN, CTRL-EXPLICIT-PROMOTION | pocketlab-runtime-360, cosign, syft, trivy | owner evidence required |
| supply | source-boundaries | Release FastAPI | S1 S3 | bounded_source_assertions | security.assurance.sast | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS, CTRL-EVIDENCE-SANITIZE | bandit, semgrep, gitleaks | owner evidence required |
| supply | threat-model-integrity | Release FastAPI | S1 S3 | canonical_threat_model_check | security.assurance.threat_scenario | CTRL-EVIDENCE-SANITIZE | worker receipt | owner evidence required |
| supply | attack-path-inventory | Release FastAPI | S1 S3 | attack_path_inventory | security.assurance.threat_scenario | CTRL-EVIDENCE-SANITIZE | worker receipt | owner evidence required |
| recovery | restore-transaction-integrity | SQLite Recovery | S6 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-EXPLICIT-PROMOTION, CTRL-API-CONTROL | pocketlab-runtime-360, hurl | fixture only / newer-write / INV-05 |
| recovery | backup-confidentiality-integrity | SQLite Recovery | S6 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-EVIDENCE-SANITIZE, CTRL-EXPLICIT-PROMOTION, CTRL-API-CONTROL | pocketlab-runtime-360, hurl | isolation required |
| recovery | malformed-api-state-machine | FastAPI SQLite | S6 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS, CTRL-OPA-FAIL-CLOSED, CTRL-INDEPENDENT-APPROVAL-CONTINUATION | pocketlab-runtime-360, schemathesis, owasp-zap, hurl | isolation required |
| resource | runtime-readiness | FastAPI Worker NATS Agent Supervisor PM2 Termux | S3 S5 | fixed_local_health_probe | security.assurance.runtime | CTRL-API-CONTROL | nmap, testssl.sh | physical proof required |
| resource | rate-limit-and-admission-resilience | FastAPI Worker | S6 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL, CTRL-EXECUTION-OWNERS, CTRL-OPA-FAIL-CLOSED | pocketlab-runtime-360, owasp-zap, k6 | isolation required |
| resource | slow-client-resource-exhaustion | FastAPI Worker | S6 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-API-CONTROL | pocketlab-runtime-360, k6 | isolation required |
| evidence | evidence-redaction | Evidence Worker SQLite | S3 | redaction_contract | security.assurance.passive | CTRL-EVIDENCE-SANITIZE | worker receipt | owner evidence required |
| evidence | security-projection | Evidence Worker SQLite | S3 | existing_security_projection | security.assurance.sca | CTRL-EVIDENCE-SANITIZE, CTRL-EXECUTION-OWNERS | pocketlab-security, lynis, trivy | owner evidence required |
| evidence | audit-event-attribution | Evidence Worker SQLite | S3 | dev_pc_live_runtime_evidence | security.assurance.runtime | CTRL-EVIDENCE-SANITIZE, CTRL-API-CONTROL | pocketlab-runtime-360 | owner evidence required |
| evidence | security-evidence-poisoning | Evidence | S1 S6 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-EVIDENCE-SANITIZE, CTRL-EXPLICIT-PROMOTION | pocketlab-runtime-360, gitleaks, semgrep, hurl | isolation required |
| evidence | unicode-log-and-ui-injection | Evidence PWA | S1 S2 | dev_pc_deep_provenance_evidence | security.assurance.sca | CTRL-EVIDENCE-SANITIZE, CTRL-API-CONTROL, CTRL-HUMAN-SESSION-CSRF | playwright-runtime, pocketlab-runtime-360, semgrep, playwright | owner evidence required |


## Product evidence {#product-evidence}

51 source associations across 10 packs and 51 distinct definitions. 5 have a scoped pytest property. 5 have a separate memory model. 31 tools are registered. These counts overlap and convey no result or permission.

[How to read the evidence](../../../development/assurance/advanced.md) · [Signed observations](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/checkpoints.schema.json) · [Desktop offline fixture](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/e2e/lite-trusted-lifecycle.spec.ts) · [OPA controls](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/security/policies/opa/pocketlab/pocketlab_test.rego) · [Lifecycle component](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/src/lite/components/TrustedLifecyclePanel.test.jsx)

| View | Level | Evidence owner | Prerequisite or gap |
| --- | --- | --- | --- |
| S1 | L1 | toolchain | Pinned checkout, dependency and artifact provenance |
| S2 | L1 | browser | Approved ordinary Caddy origin, certificate and browser context |
| S3 | L1 | worker | Direct signed scope, runtime, revision and worker receipt |
| S4 | L2 | domain | No native disposable identity, resource and revocation owner |
| S5 | L1 | physical | Fresh physical role, approved device, artifact and bounded workload |
| S6 | L3 | controller | Private Dev-PC process, state root, claim and cleanup owner |


Each link identifies the narrow property under test. The related experiment may only test recovery. Retain every view in the component matrix, including human review and separate native evidence.

| Pack | Scenario | Level | Views | Test and limit | Fixture expectation | Related M07 | Still needed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| access | harness-default-off | L1 | S3 | [test_default_off_and_production_startup_are_fail_closed](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_harness.py) · Startup flags | — | — | owner evidence required |
| access | harness-auth-boundary | L1 | S3 | [test_profile_has_assurance_capabilities_without_generic_authority](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Profile boundary | — | — | owner evidence required |
| access | adversarial-negative-auth-probes | L1 | S3 | [test_negative_auth_probe_is_fixed_and_never_sends_authority_material](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_controls.py) · Fixed adapter only | — | — | owner evidence required |
| access | authorization-resource-boundary | L1 + L2 | S2 S4 | [test_advanced_operator_object_scope](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_policy_approvals_p3_1.py) · Own and foreign approval reads | approval_read_forbidden / unchanged | — | domain owner required |
| access | recovery-object-authorization | L1 + L2 | S2 S4 | [test_recovery_authorize_issues_and_consumes_one_use_receipt](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_harness.py) · Receipt only, human object access open | — | — | domain owner required |
| access | app-install-authority-boundary | L1 + L2 | S3 S4 | [test_catalog_policy_unavailable_fails_closed_before_nats](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_identity_rules_authorization.py) · No submission on policy outage | — | — | domain owner required |
| access | webauthn-challenge-boundary | L1 + L2 | S2 S4 | [test_passkey_login_replay_counter_and_step_up_are_server_recorded](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_identity_passkeys_rules_p1.py) · Fixture ceremony only | — | — | human review |
| access | webauthn-origin-rpid-mismatch | L1 + L2 | S2 S4 | [test_owner_claim_wrong_origin_and_existing_owner_fail_closed](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_identity_passkeys_rules_p1.py) · Origin fixture only | — | — | human review |
| fleet | device-invite-replay-and-misbinding | L1 + L2 | S3 S4 | [test_advanced_invite_transition](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_fleet_multi_role_invites_governance.py) · Sequential enrollment and audit | used / one_effect | — | domain owner required |
| fleet | remote-access-truthfulness | L1 | S2 S5 | [test_missing_live_snapshot_retains_enrollment_and_projects_offline](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_devices_durable_enrollment.py) · Device projection only | — | — | physical proof required |
| policy | policy-readiness | L1 | S3 | [test_wait_for_opa_revision_tolerates_transient_restart](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_policy_opa_readiness.py) · Revision readiness | — | — | owner evidence required |
| policy | approval-continuation-replay | L1 + L2 | S3 S4 | [test_app_remove_approval_is_exact_app_action_revision_and_single_use](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_policy_approvals_p3_1.py) · Action and revision fence | — | — | domain owner required |
| policy | temporary-exception-scope-bypass | L1 + L2 | S3 S4 | [test_advanced_exception_expiry](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_policy_approvals_p3_1.py) · Contract, actor and exact expiry | expired / unchanged | — | domain owner required |
| policy | policy-known-good-recovery | L1 + L3 | S3 S6 | [test_state_repair_restores_database_known_good](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_policy_opa_readiness.py) · Supervisor database repair | — | — | isolation required |
| command | control-plane-ownership | L1 | S3 | [test_worker_command_is_bound_to_durable_runtime_envelope](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Worker envelope | — | — | owner evidence required |
| command | nats-command-replay-integrity | L1 + L3 | S3 S6 | [test_advanced_terminal_redelivery](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Worker domain and SQLite terminal, broker separate | terminal_unchanged / one_effect | nats-restart | isolation required |
| command | worker-reconnect-command-integrity | L1 + L3 | S3 S6 | [test_run_lease_checkpoint_and_resume_keep_one_run_id](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Domain checkpoint only | — | worker-restart, nats-restart | isolation required |
| command | duplicate-operation-flood | L1 + L3 | S3 S6 | [test_advanced_admission_does_not_run_cancelled_queue_entry](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_workload_admission.py) · Single bounded queue only | — | — | isolation required |
| browser | browser-origin-control-plane-bypass | L1 | S2 | [test_browser_adapter_exposes_only_registered_suite_cli_and_fixed_targets](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Browser source restrictions only | — | — | owner evidence required |
| browser | browser-network-egress-contract | L1 | S2 | [test_browser_adapter_exposes_only_registered_suite_cli_and_fixed_targets](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Adapter scope only | — | — | owner evidence required |
| browser | service-worker-version-integrity | L1 | S2 | [test_browser_adapter_exposes_only_registered_suite_cli_and_fixed_targets](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Origin check source only, version proof pending | — | — | owner evidence required |
| browser | cookie-security-posture | L1 | S2 | [test_advanced_session_revocation](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_identity_rules_authorization.py) · Secure, strict session cookie | — | — | owner evidence required |
| browser | owner-session-lifecycle | L1 + L2 | S2 S4 | [test_advanced_session_revocation](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_identity_rules_authorization.py) · Logout and stale session read | signed_out / one_effect | — | domain owner required |
| browser | pwa-offline-secret-retention | L1 + L2 | S2 S4 | [test_browser_adapter_exposes_only_registered_suite_cli_and_fixed_targets](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Adapter scope only, see desktop offline fixture | — | — | domain owner required |
| browser | cross-origin-session-abuse | L1 + L2 | S2 S4 | [test_runtime_360_uses_only_fixed_runtime_targets](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Ordinary fixture response only | — | — | domain owner required |
| browser | csrf-protected-mutation | L1 + L2 | S2 S4 | [test_identity_http_session_requires_csrf_for_writes](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_identity_rules_authorization.py) · HTTP application boundary | — | — | domain owner required |
| browser | websocket-auth-boundary | L1 + L2 | S2 S4 | [test_runtime_360_reports_hostile_websocket_as_real_security_finding](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Finding classification with transport doubles | — | — | domain owner required |
| transport | caddy-proof-strip | L1 | S2 S3 | [test_caddy_probe_requires_harness_namespace_denial](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_controls.py) · Proxy decision with transport doubles | — | — | owner evidence required |
| transport | proxy-header-trust-confusion | L1 | S2 S3 | [test_bootstrap_rejects_wrong_key_and_forwarded_transport](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_harness.py) · Direct request guard | — | — | owner evidence required |
| transport | hidden-route-and-debug-surface | L1 | S2 S3 | [test_runtime_360_uses_only_fixed_runtime_targets](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Diagnostic response classification with doubles | — | — | owner evidence required |
| transport | tls-identity-drift | L1 | S2 | [test_advanced_transport_keeps_certificate_and_name_checks](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_remote_transport.py) · SNI and TLS failure with a transport double | — | — | owner evidence required |
| transport | tailnet-service-exposure | L1 | S2 S5 | [test_runtime_360_uses_only_fixed_runtime_targets](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Forwarded ports leave peer exposure partial | — | — | physical proof required |
| transport | android-termux-host-hardening | L1 | S5 | [test_advanced_signed_preflight_projects_only_current_source](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_runtime_identity.py) · Prepared process identity only | — | — | physical proof required |
| transport | runtime-env-secret-boundary | L1 | S1 S5 | [test_runtime_360_deep_provenance_stays_fixed_and_explicit](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Partial evidence classification only | — | — | physical proof required |
| supply | release-artifact-tamper | L1 | S1 | [test_advanced_provenance_is_bound_to_candidate](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_release_provenance.py) · Qualification provenance only | — | — | owner evidence required |
| supply | dependency-confusion-and-lock-integrity | L1 | S1 | [test_runtime_360_deep_provenance_stays_fixed_and_explicit](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Provenance result double only | — | — | owner evidence required |
| supply | app-package-provenance | L1 | S1 | [test_runtime_360_deep_provenance_stays_fixed_and_explicit](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Missing registered artifact remains unassessed | — | — | owner evidence required |
| supply | source-boundaries | L1 | S1 S3 | [test_redaction_source_boundaries_and_attack_path_mapping](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Source contract | — | — | owner evidence required |
| supply | threat-model-integrity | L1 | S1 S3 | [test_redaction_source_boundaries_and_attack_path_mapping](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Registered attack path coverage only | — | — | owner evidence required |
| supply | attack-path-inventory | L1 | S1 S3 | [test_redaction_source_boundaries_and_attack_path_mapping](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Path classification | — | — | owner evidence required |
| recovery | restore-transaction-integrity | L3 | S6 | [test_interrupted_cutover_requires_fresh_recovery_and_preserves_checkpoint](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_backend_runtime_promotion.py) · Private cutover simulation | — | newer-write, migration-abort | isolation required |
| recovery | backup-confidentiality-integrity | L3 | S6 | [test_restore_point_metadata_is_bounded_and_media_paths_fail_closed](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_recovery.py) · Metadata only | — | — | isolation required |
| recovery | malformed-api-state-machine | L3 | S6 | [test_request_size_limit_rejects_before_operation_or_nats_publish](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_workload_admission.py) · Size limit and no publish only | — | — | isolation required |
| resource | runtime-readiness | L1 | S3 S5 | [test_preflight_distinguishes_pm2_online_from_api_readiness](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Process versus service readiness | — | — | physical proof required |
| resource | rate-limit-and-admission-resilience | L3 | S6 | [test_reservation_overload_returns_503_without_run_or_publish](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_workload_admission.py) · Admission only | — | — | isolation required |
| resource | slow-client-resource-exhaustion | L3 | S6 | [test_runtime_360_reports_hostile_websocket_as_real_security_finding](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance_360.py) · Availability classification only, no load | — | — | isolation required |
| evidence | evidence-redaction | L1 | S3 | [test_redaction_source_boundaries_and_attack_path_mapping](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_assurance.py) · Redaction contract | — | — | owner evidence required |
| evidence | security-projection | L1 | S3 | [test_terminal_finalizer_fails_closed_when_sqlite_write_is_missing](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_worker_sqlite_commit.py) · Durable completion fence | — | — | owner evidence required |
| evidence | audit-event-attribution | L1 | S3 | [test_assurance_event_delivery_state](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_command_attention_audit_idempotency.py) · Projection and audit cardinality | — | — | owner evidence required |
| evidence | security-evidence-poisoning | L1 + L3 | S1 S6 | [test_advanced_product_xml_retains_initial_failure](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_remote.py) · Reader binding and first failure | — | — | isolation required |
| evidence | unicode-log-and-ui-injection | L1 | S1 S2 | [test_security_f11_sse_payload_is_bounded_and_sanitized](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/backend/test_lite_security_f11_events_contract.py) · Bounded event output only | — | — | owner evidence required |


## Remote decisions {#remote-decisions}

| Reason | Next safe step |
| --- | --- |
| CAPACITY_UNPROVEN | Check full peak, inodes, accounting and physical reserve with Storage Doctor. |
| CLAIM_UNPROVEN | Only the producer can acquire or settle a scoped reservation. |
| DEVICE_UNOBSERVED | Obtain an approved physical observation. Connectivity cannot identify a device. |
| EVIDENCE_INCOMPLETE | Preserve original attempts and obtain owner readback. |
| FIXTURE_UNAVAILABLE | Use the local fixture. Live preparation needs a scoped domain owner. |
| ISOLATION_REQUIRED | Use the existing disposable owner after separate admission. |
| OWNER_ONLY_DEFERRED | Review identity, expiry, scope and receipts with the existing owner. |
| RECOVERY_REQUIRED | Stop and retain evidence. Reconcile with the original owner before retrying. |
| SOURCE_UNPROVEN | Resolve the exact clean candidate and local base. |
| TOOL_UNOBSERVED | Review applicable pinned tool receipts with the Dev-PC owner. |


## Decisions {#decisions}

| Doctor reason family | Remedy |
| --- | --- |
| CAPACITY | Review current filesystem and backing reserves. Never assume reclamation. |
| EVIDENCE | Review retained manifests and incomplete claims before proceeding. |
| POSTURE | Use an isolated developer shell. Review default-off switches. |
| ROUTE | Reconcile the route with the flattened Taskfiles. |
| SOURCE | Use a clean checkout at the exact candidate and an available local base. |
| TARGET | Confirm target and profile with the existing execution owner. |
| TOOL | Review the lane toolchain and environment before using its task. |


Doctor reason codes join the family and status with an underscore. REPLAN means current inputs disagree. CONTRACT_REJECTED requires a fresh proposal and preflight. OBSERVATION_UNAVAILABLE means no trustworthy projection was available.

| Change reason | Additional lanes |
| --- | --- |
| PRODUCT | product-review |
| REMOTE | remote-review |
| EVIDENCE | security-review |
| EDGE | edge-review |
| MEASUREMENT | mocked edge-review android-browser |
| DEVICE | physical android-pair |
| DIAGNOSTICS | diagnostics |
| INVARIANTS | invariants |
| RESILIENCE | resilience |
| UI | stories visual accessibility mocked |
| API | api openapi breaking parity mocked events |
| EVENT | events event-schema consumer isolated |
| MIGRATION | migration sqlite parity isolated |
| SECURITY | negative trust security |
| DOCS | docs docs-browser |
| STORAGE | storage |
| ADMISSION | admission controller |
| FOUNDATION | full registry package assurance |


## Readiness reason codes {#readiness-reasons}

| Code | Meaning |
| --- | --- |
| ARTIFACT_BINDING_INVALID | The artifact is not bound to the exact source candidate and tree. |
| ARTIFACT_DIGEST_MISSING | Artifact identity is absent; a source digest cannot substitute for bytes. |
| CANDIDATE_CHECKOUT_MISMATCH | The requested candidate is not the current checkout. |
| CANDIDATE_DIRTY | The candidate checkout is dirty; this assessment cannot bind to a release candidate. |
| CANDIDATE_HISTORY_INCOMPLETE | The checkout is shallow or its source history is incomplete. |
| CANDIDATE_IDENTITY_UNKNOWN | A required source identity could not be resolved. |
| CI_API_MALFORMED | The authenticated CI response was malformed or exceeded the bounded contract. |
| CI_ARTIFACT_INVALID | The run lacks a verifiable, current job artifact or checkout binding. |
| CI_ATTEMPT_FAILED | A required CI attempt failed; later attempts do not erase that history. |
| CI_ATTEMPT_INCOMPLETE | The required CI attempt history is incomplete or ambiguous. |
| CI_CHECKOUT_MISMATCH | The hosted job receipt does not prove the exact candidate checkout. |
| CI_JOB_MISSING | A required CI job is absent from the selected run. |
| CI_LOOKUP_UNAVAILABLE | The explicit authenticated CI observation was unavailable; no copied status was accepted. |
| CI_RECEIPT_UNAVAILABLE | No supported hosted CI receipt is available for the exact candidate and checkout. |
| CI_REPOSITORY_MISMATCH | The CI run belongs to a different repository than the configured origin. |
| CI_RUN_BINDING_INVALID | The run does not match the selected PR and base or exact main candidate. |
| CI_RUN_NOT_FOUND | The selected CI run was not found through the authenticated repository owner. |
| CI_SCOPE_INCOMPLETE | The required CI job did not expose its declared terminal gate step. |
| CI_WORKFLOW_MISMATCH | The CI run is not the repository's current bounded quality workflow. |
| EVIDENCE_BINDING_INVALID | The receipt is not bound to the exact candidate, profile or timestamp. |
| EVIDENCE_DIGEST_INVALID | The receipt digest or reference is malformed. |
| EVIDENCE_EXPIRY_INVALID | The evidence expiry value is malformed or cannot be evaluated. |
| EVIDENCE_FAILED | The supported receipt records a confirmed failure. |
| EVIDENCE_FIELD_MISSING | A mandatory positive-proof field is absent from the receipt. |
| EVIDENCE_INCOMPLETE | The receipt is partial and cannot satisfy the obligation. |
| EVIDENCE_MALFORMED | The evidence object is not a supported bounded receipt. |
| EVIDENCE_REFERENCE_INVALID | The receipt reference is not a bounded digest. |
| EVIDENCE_REVIEW_REQUIRED | The observation is a review proposal and not a verified resolution. |
| EVIDENCE_SCHEMA_INCOMPATIBLE | The evidence schema is not the supported readiness receipt schema. |
| EVIDENCE_STALE | The receipt is expired or explicitly stale for this as-of time. |
| EVIDENCE_TARGET_MISMATCH | The receipt target does not match the obligation scope. |
| EVIDENCE_VERIFIED | The supported receipt is complete and compatible with the obligation. |
| HISTORY_INCOMPARABLE | The two reports do not share compatible candidate, profile or policy identity. |
| HISTORY_NOT_FOUND | The selected private readiness report was not found or failed custody checks. |
| LANE_EVIDENCE_MISSING | No supported receipt for this lane is bound to the exact candidate. |
| LANE_OWNER_DEFERRED | This lane requires a separate owner or environment and remains deferred. |
| LANE_ROUTE_UNREGISTERED | The catalog route is not currently registered by its Task owner. |
| NO_SUPPORTED_HISTORY | No digest-addressed M10 export was supplied for comparison. |
| OWNER_APPROVAL_MISSING | Independent Owner approval is not present; M10 cannot create it. |
| OWNER_CONFLICT | Selected owners disagree or have overlapping attempts. Inspect both original records. |
| OWNER_ONLY_DEFERRED | The requirement belongs to a separate Owner or physical/runtime authority. |
| OWNER_REPORT_UNAVAILABLE | The fixed owner report could not be read or adapted. |
| OWNER_SCOPE_INCOMPLETE | The retained owner report is partial and cannot satisfy its lane. |
| OWNER_SELECTOR_INVALID | The owner selector is not one of the fixed supported owner roots. |
| OWNER_SOURCE_MISMATCH | The retained owner report is not bound to the exact candidate and tree. |
| PLAN_FALLBACK | The existing planner retained a conservative fallback or unresolved input. |
| PLAN_UNAVAILABLE | The existing change-impact plan could not be constructed. |
| PR_INTEGRATION_VERIFIED | The actual merge checkout passed the integration checks only. |
| RELEASE_ARTIFACT_MISSING | No current admissible release artifact receipt is available. |
| SECURITY_COVERAGE_INCOMPLETE | Security contributors or applicable controls remain unassessed. |
| SECURITY_RECEIPT_UNAVAILABLE | Security coverage is not assessed by an exact supported receipt. |
| SECURITY_REVIEW_ONLY | A review proposal is advisory and is not a verified mitigation or acceptance. |
| SOURCE_IDENTITY_VERIFIED | Exact base, candidate, tree and clean checkout are observed. |
| STORAGE_ACCOUNTING_INCOMPLETE | Storage accounting is incomplete; capacity observations do not prove reclamation. |
| STORAGE_OBSERVATION_ONLY | The current capacity observation is not an admission or execution receipt. |


## Schemas and traceability {#contracts}

Each v1 object is closed. Exact comparison binds source and policy. Plan observations are separate. Proposal values never replace actual controller receipts.

### Doctor {#schema-doctor}

[doctor.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/doctor.schema.json) · [assurance_doctor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_doctor.py) · [test_assurance_doctor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_doctor.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-doctor/v1 |
| lane | string |
| source | candidate_commit, candidate_tree, base_commit, base_tree, checkout, workspace_state, untracked, ignored, shallow, repository |
| posture | environment, harness, owner, destructive, principal, server |
| readiness | enumeration |
| observed_at | string |
| checks | array |
| capacity | producer, status, boundaries, peak_bytes, peak_inodes, reasons, accounting, reservation, physical, execution_authorization |
| recent | enumeration |
| task | string |
| scope | string |
| guide | string |
| execution_authorization | False |


### Plan {#schema-plan}

[plan.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/plan.schema.json) · [assurance_plan.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_plan.py) · [test_assurance_plan.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_plan.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-plan/v1 |
| intent | enumeration |
| source | candidate_commit, candidate_tree, base_commit, base_tree, checkout, workspace_state, untracked, ignored, shallow, repository |
| inputs | impact, lanes, policy |
| comparison | base-to-candidate |
| change_fingerprint | string |
| changes | A, D, M, R, T |
| surfaces | array |
| lanes | array |
| ci_obligations | array |
| uncertainties | array |
| fallback | boolean |
| readiness | advisory |
| execution_authorization | False |
| plan_id | string |


### Contract {#schema-contract}

[contract.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/contract.schema.json) · [assurance_contract.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_contract.py) · [test_assurance_contract.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_contract.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-contract/v1 |
| contract_id | string |
| plan_id | string |
| source | candidate_commit, candidate_tree, base_commit, base_tree, checkout, workspace_state, untracked, ignored, shallow, repository |
| trust | LOCAL_COMMITTED_UNATTESTED |
| change_fingerprint | string |
| inputs | impact, lanes, policy |
| implementation | string |
| invocation | route, lane, task, operation, requires, ttl_minutes, election |
| environment | system, architecture, versions, binaries, python_packages, installed_lock, locks, browser_java_fonts, service_versions, locale_timezone |
| resources | producer, mode, peak_bytes, peak_inodes, reserve_bytes, inode_floor_percent, host_emergency_bytes, domains, custody, fence, reservation |
| fixtures | scripts/dev/lite/qualification_pm2.py, scripts/dev/lite/qualification_trust_bootstrap.py, scripts/dev/lite/run-coordinated-runtime-qualification.py |
| scenario | coordinated-runtime |
| seed | NOT_APPLICABLE |
| isolation | target, ports, process_owner, state, run_id |
| authority | environment, purpose, profile, approval, synthetic_owner, production |
| outputs | manifest, package, custody, redaction, cleanup, terminal |
| compatibility | EXACT_ONLY |
| execution_authorization | False |


### Trace {#schema-trace}

[trace.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/trace.schema.json) · [assurance_trace.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_trace.py) · [test_assurance_trace.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_trace.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-trace/v1 |
| execution_authorization | False |
| scope | run, case, attempt, owner, target, commit, tree, receipt, contract, plan |
| stages | array |
| nodes | array |
| missing | array |
| gaps | array |
| rejected | integer |
| truncated | boolean |
| interrupted | boolean |
| identity | string |
| completeness | enumeration |


### Results {#schema-results}

[results.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/results.schema.json) · [assurance_results.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_results.py) · [test_assurance_results.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_results.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-results/v1 |
| execution_authorization | False |
| command | enumeration |
| meta | enumeration |
| health | observed, attempts, retries, first_pass, eventual_pass, retry_signals, outcomes, slowest |
| rows | array |
| total | integer |
| page | integer |
| recipes | array |
| comparison | enumeration |


### Experiments {#schema-experiments}

[experiments.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/experiments.schema.json) · [assurance_experiments.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_experiments.py) · [test_assurance_experiments.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_experiments.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-experiments/v1 |
| execution_authorization | False |
| command | enumeration |
| experiments | array |


### Security {#schema-security}

[security.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/security.schema.json) · [assurance_security.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_security.py) · [test_assurance_security.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_security.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-security/v1 |
| execution_authorization | False |
| command | string |
| suite | enumeration |
| scope | enumeration |
| baseline | enumeration |
| inventory | tools, suites, scenarios |
| counts | enumeration |
| assessment | edition, mapping, source, test, applicable, assessed, certification, controls |
| page | integer |
| selected | integer |
| more | boolean |
| findings | array |
| changes | array |
| tools | array |
| observations | array |
| review | enumeration |
| missing | array |
| health | enumeration |
| guidance | string |


### Review {#schema-review}

[review.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/review.schema.json) · [assurance_review.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_review.py) · [test_assurance_security.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_security.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-review/v1 |
| execution_authorization | False |
| group | string |
| scope | string |
| events | array |


### Performance {#schema-performance}

[performance.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/performance.schema.json) · [assurance_performance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_performance.py) · [test_assurance_performance.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_performance.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-performance/v1 |
| execution_authorization | False |
| context | owner, lane, role, case, method, policy, platform, arch, runtime, browser, viewport, theme, fixture, topology, cache, load, clock, window, device, conditions, checkout_kind, sample_method |
| declared | enumeration |
| commit | enumeration |
| tree | enumeration |
| artifact | enumeration |
| run | string |
| receipt | string |
| observed | enumeration |
| status | string |
| cleanup | enumeration |
| gate | enumeration |
| target | enumeration |
| react_gate | enumeration |
| gate_source | enumeration |
| classification | enumeration |
| paired | enumeration |
| attempts | array |
| metrics | array |
| missing | array |
| pins | enumeration |
| variability | enumeration |
| summary | enumeration |


### Edge {#schema-edge}

[edge.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/edge.schema.json) · [assurance_edge.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_edge.py) · [test_assurance_edge.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_edge.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-edge/v1 |
| execution_authorization | False |
| command | string |
| host | string |
| architecture | string |
| matrix | array |
| limits | array |
| concerns | array |
| sample | enumeration |
| baseline | enumeration |
| comparison | enumeration |
| preflight | enumeration |
| guidance | string |
| reproduction | lane, registered, owner, prerequisites, dispatch, next_task |


### Remote {#schema-remote}

[remote.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/remote.schema.json) · [assurance_remote.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_remote.py) · [test_assurance_remote.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_remote.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-remote/v1 |
| intent_id | enumeration |
| commit | enumeration |
| tree | enumeration |
| plan | enumeration |
| policy_source | enumeration |
| registry | enumeration |
| mapping | enumeration |
| controller | enumeration |
| suite | enumeration |
| perspective | id, version, target, route, owner, tier, identity, custody |
| scenarios | array |
| purpose | security.assurance |
| approval | NOT_ISSUED |
| execution_authorization | False |
| concurrency | 1 |
| seconds | integer |
| stop | ['identity-change', 'lost-authority', 'unknown-capacity', 'unrelated-effect', 'deadline', 'unexpected-result', 'uncertain-cleanup'] |
| evidence | ['baseline', 'positive', 'invariant', 'after', 'correlation', 'terminal', 'quiescence', 'cleanup'] |
| retention | original-owner |


### Readiness {#schema-readiness}

[readiness.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/assurance/readiness.schema.json) · [assurance_readiness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_readiness.py) · [test_assurance_readiness.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tests/dev/test_assurance_readiness.py)

| Required field | Shape |
| --- | --- |
| schema_version | assurance-readiness/v1 |
| command | enumeration |
| report_id | string |
| execution_authorization | False |
| assessed_at | string |
| intent | enumeration |
| scope | string |
| source | enumeration |
| identity | enumeration |
| aggregate | enumeration |
| obligations | array |
| blockers | array |
| checklist | array |
| next_safe_action | string |
| history | state, records |
| comparison | enumeration |
| baseline | enumeration |
| collection | enumeration |
| guidance | string |
| plan_id | ['string', 'null'] |
| plan_uncertainties | array |
