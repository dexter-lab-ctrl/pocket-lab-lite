---
title: Qualification and assurance reference
description: Local routes, prerequisites and evidence.
audience: development
page_type: reference
confidence: source-derived
generated: true
generator: scripts/docs/assurance_reference.py
schema_revision: 1
source_fingerprint: 8af623cedbb0c7ba3a1eab671b68565d4d7241113e4b3246fae4af225bfa362f
validation_status: generated
---

# Qualification and assurance reference

[Start here](../../../development/assurance/index.md) · [Plan](../../../development/assurance/planning.md) · [Controller](../../../development/assurance/contracts.md) · [Troubleshooting](../../../development/assurance/troubleshooting.md)

## Commands {#commands}

Use Task and the project venv. Append options after `--`. Read routes support `--details` and `--format text|rich|json`. No console entry dispatches another task. Plan and contract describe support `--export` for canonical stdout. Exit 0 denotes an observation or matching comparison, 1 denotes blocked or partial Doctor prerequisites, 2 denotes rejected input or unavailable observation. Regression retains pytest exits.

| Command | Purpose | Options or input | Effect | Owner |
| --- | --- | --- | --- | --- |
| `task lite:dev:assurance` | Discover assurance routes without executing them | Select a number or Q on a TTY. Pipes return help. | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:completion` | Print Bash or Zsh task completion without installing it | --shell bash or zsh, stdout only | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:contract:check` | Compare an exported proposal from stdin with current requirements | Matching refs and controller proposal on stdin | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:contract:describe` | Describe an explicit controller proposal or another lane boundary | --base REF --candidate REF --lane controller. Optional --export | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:diagnostics:regression` | Run bounded diagnostics fixtures without live service access | Pytest trace and report contracts | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:doctor` | Observe local prerequisites for one qualification lane | --lane ID --base REF --candidate REF | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:experiments` | List reviewed disposable scenarios without dispatch | Optional --experiment ID | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:experiments:describe` | Describe a fixed scenario and optionally inspect its existing receipt | --experiment ID [--run ID --candidate REF] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:failures` | Show failures without retrying | Results selectors plus optional --case DIGEST | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:help` | List registered lanes, requirements, effects and evidence | List all registered routes | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:history` | Summarize a bounded window of existing controller manifests | --candidate REF | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:invariants:regression` | Run bounded invariants fixtures without live service access | Pytest fixed seeds and disposable database | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:plan` | Explain a local base-to-candidate change without executing tests | --base REF --candidate REF --intent development, qualification or release. Optional --export | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:plan:check` | Check a canonical exported plan from stdin against the selected refs | Matching plan options and canonical plan on stdin | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:regression` | Run bounded offline console, planner, proposal and documentation fixtures | Bounded synthetic fixtures only | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:reproduce` | Explain fixed investigation routes without dispatch | Failures selectors. Fresh admission required for effects | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:resilience:regression` | Run bounded resilience fixtures without live service access | Pytest fixed doubles and recovery simulation | Fixture tests and disposable scratch | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:results` | Inspect existing local evidence and retry health | --report FORMAT [--run ID] [--page N] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
| `task lite:dev:assurance:results:compare` | Compare compatible pinned reports | --report FORMAT --run ID --baseline-run ID [--compare-source] | Read-only | [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) |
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
| storage | [lite:dev:storage:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) | unit | git, task, python, venv, pytest | — | impact | local-tests | test-summary | — |
| admission | [lite:dev:storage:p5:regression](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/Taskfile.yml) | storage | git, task, python, venv, pytest | storage | impact | local-tests | test-summary | — |
| isolated | [lite:photo-backup:candidate:full](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | isolated | git, task, python, venv, nats-server, opa | events | qualification, release | disposable-runtime | qualification-manifest | — |
| controller | [lite:lifecycle:runtime:controller](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | isolated | git, task, python, venv, node, npm, nats-server, caddy, opa | trust | impact | managed-prepare | qualification-run/v2 | qualification-controller |
| physical | [lite:test:android](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml) | physical | git, task, python, venv, ssh, authority | — | impact | approved-device | android-smoke | — |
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
| terminal | requests | planner |
| advisor | maps | planner |
| planner | identifies | policy |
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


### Change Impact Advisor {#component-advisor}

Owns path rules. [change_advisor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/docs/enterprise/change_advisor.py)

### Storage admission {#component-allocation}

Reserves full demand under existing locks. [dev_storage_reservation.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_reservation.py)

### Coordinated controller {#component-controller}

Owns isolated execution. [qualification_controller.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/qualification_controller.py)

### Developer {#component-developer}

Selects a change and reviews obligations. [Taskfile.lite.yml](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/tasks/Taskfile.lite.yml)

### Doctor {#component-doctor}

Reads local prerequisites. [assurance_doctor.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_doctor.py)

### Experiment catalog {#component-experiments}

Describes fixed disposable scenarios. [assurance_experiments.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_experiments.py)

### Run evidence {#component-history}

Binds controller ownership and cleanup. [dev_storage_controller_recovery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_controller_recovery.py)

### Invariant fixtures {#component-invariants}

Exercise bounded transitions. [assurance_invariants.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_invariants.py)

### Planner {#component-planner}

Combines prerequisites and mandatory gates. [assurance_plan.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_plan.py)

### Run contract {#component-policy}

Compares exact expectations. [assurance_contract.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_contract.py)

### Evidence adapters {#component-reports}

Preserve outcomes and compare compatible reports. [assurance_results.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/assurance_results.py)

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
