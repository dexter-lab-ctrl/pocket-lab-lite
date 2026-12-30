# Remote security qualification

Start on the Dev-PC. Select the behavior you need to prove, identify the owner of the evidence and read an existing report if one exists. Planning and reading never start a device connection. Each live action stays with its established owner.

**Source only · unvalidated.** Read the [independent qualification gates](qualification-remote.md) before considering a device. Ordinary Security Quick and Full retain their existing semantics.

## First look

Use Task and the project virtual environment at the repository root. These reads need a local checkout, canonical registries and the existing storage observation providers.

```bash
task lite:dev:assurance:remote:doctor
task lite:dev:assurance:remote:plan -- --base main --candidate HEAD --suite standard --perspective S4 --scenario authorization-resource-boundary --details
task lite:dev:assurance:remote:status -- --format json
task lite:dev:assurance:remote:report -- --run RUN --suite standard
```

The example asks whether a synthetic member can read its own object while another member cannot. Look for S4 and its companion S2. The D6 regression describes the memory model. The separate [product fixture](advanced.md) calls the approval service and reads the SQLite rows before and after denial. On a real deployment the domain owner must supply an approved object, the right member sessions, an authorized baseline read, a denial, unchanged state and cleanup. Missing proof leaves the live case open.

| View | What to look for |
|---|---|
| Doctor | Host, local prerequisites, full-peak planning reference, unknown availability and outstanding claims. The controller allowance applies only to the controller. |
| Plan | Choose a registered suite and optionally one perspective or scenario. The change planner retains mandatory gates. A clean matching checkout and resolved local comparison are needed for the bound intents. An absent intent requires replanning. |
| Status | Without a selector this describes local scope and gaps. With a run it reads the original retained outcome and cleanup. It cannot poll a running phone. |
| Report | Use the unified qualification ID for a suite or one of the selectors below. A missing selector gives guidance. Tool versions in the plan are requirements. Only the evidence section can show a retained observation. |

The suite defaults to `standard`. Other choices are `smoke`, `deep` and `adversarial`. A choice here changes the inventory only. Use `--format text`, `rich` or `json`. Add `--details` for providers and controls. Exit 0 means a view was available, including blocked or failed observations. Exit 2 means the input or evidence could not be interpreted. The standalone [Doctor](index.md) keeps its own exit codes. JSON is bounded to 256 KiB. The console, completion scripts and editor process tasks use these same routes.

### Choose one evidence owner

Replace RUN with the original private identifier. The optional comparison uses another identifier from the same owner. No arbitrary paths are accepted. Leave suite and scenario selectors off device reports.

```bash
task lite:dev:assurance:remote:report -- --report pytest --run DIGEST
task lite:dev:assurance:remote:report -- --report physical --run RUN
task lite:dev:assurance:remote:report -- --report android --run RUN
task lite:dev:assurance:remote:report -- --report isolated --run RUN --baseline-run PRIOR
task lite:dev:assurance:remote:status -- --report controller --run RUN
```

- The pytest adapter accepts only the SHA-256 digest of the original pytest XML in the fixed validation directory. Compare each product property with its test owner and source. Only a private [independent run](qualification-remote.md) may supply that file. Comparison and live applicability are unavailable.
- The [security adapter](security.md) checks the unified parent, child identity, member checksums, source tree and registry hashes. Smoke has no Dev-PC child. A missing child cannot prove a tool ran. A standalone external child cannot replace the parent. A historical discovery receipt without a lease remains unbound.
- The [edge adapter](edge.md) distinguishes the physical Android pair, Android browser controls, isolated Dev-PC observations and controller preparation. It retains measured units and roles. A missing thermal or battery sample stays unknown. Review attempts, absolute gates, device, method, workload, cache, fixture and artifact pins before comparison. An isolated result cannot confirm phone behavior.
- See [attempt tracing](debugging.md) for the original timeline, failures and retry signals. A summary lacking first-attempt detail cannot infer it. Review scoped findings and manual obligations under M08. A control decision, suppression, authorization or release verdict cannot be derived from the remote view.

## What each path can prove

The [source-derived inventory](../../generated/development/assurance/reference.md#remote-lanes) joins the registry to the [component matrix](../../generated/development/assurance/reference.md#remote-cases) and [control pairs](../../generated/development/assurance/reference.md#remote-packs). Coverage counts distinct definitions. Contributors can span several perspectives. A related task in the inventory identifies an owner. Review the exact scope before considering a mixed suite.

| Path | Owner and boundary |
|---|---|
| S1 · Source | Dev-PC checks tracked inputs and artifact provenance. No device transport. |
| S2 · Application | Browser and verified Caddy TLS with ordinary application semantics. The explicit UI HTTP candidate cannot establish TLS or external reachability. |
| S3 · Internal | The separately signed client reaches direct FastAPI management. OPA, NATS and worker receipts keep their own authority. A forwarded listener does not establish public, LAN or Tailnet exposure. |
| S4 · Workflow | Only approved disposable member objects. The direct harness role cannot become a browser user or human Owner. Live fixture preparation is unavailable in this extension. |
| S5 · Native | The physical owner selects the approved server and optional secondary. PM2 ownership, agent heartbeats, Termux resources and browser timing need separate observations. |
| S6 · Isolated | M06 doubles and [M07 isolated owners](resilience.md) retain containment and stop conditions. No experiment on the shared server. |

The Dev-PC hosts heavy tooling and analysis. Windows users can use managed WSL2 with guest and backing storage measured separately. Native Windows supports only the established local tool subset. Linux transport requires private ownership and readable child listener metadata. Hosted jobs exercise local fixtures only. Android Chrome observations require an approved physical selector. A Termux API response alone cannot establish Android hardware identity. Native macOS validation remains deferred.

### Read the diagrams

Each arrow shows a responsibility or evidence relationship. No arrow conveys permission. Use the [system context](../../generated/development/assurance/reference.md#flow-remote), [component path](../../generated/development/assurance/reference.md#flow-components), [perspective boundaries](../../generated/development/assurance/reference.md#flow-perspectives), [session sequence](../../generated/development/assurance/reference.md#flow-session), [fixture recovery](../../generated/development/assurance/reference.md#flow-fixture) and [evidence flow](../../generated/development/assurance/reference.md#flow-receipts). The accessible flow descriptions are generated from the same metadata.

## Before any separately approved work

1. Review the exact source, approved role, device, artifact, purpose, allowed scenario, identity, lease, expiry, fixture and expected effects. Confirm that the existing [runtime playbook](../../validation/security-assurance/README.md) supports that scope. A plan cannot narrow a full mixed suite at execution time. Defer if the available route would exceed approval.
2. Keep L1 within the current PASSIVE and SAFE_ACTIVE registrations. L2 needs a distinct domain grant and L3 needs qualified isolation. Neither is enabled by default. Existing harness authority is short lived, key bound and restricted to the server. Never put management proof through the PWA or Caddy.
3. Check storage accounting, full peak, free inodes, physical backing, R04 coordination, actual workload claim and phone health. A tool may consume phone resources even with its CPU work on the Dev-PC. Preserve one heavy operation and stricter applicable provider budgets. Unknown capacity, missing pins or an unidentified producer block the stronger claim. No future reclamation counts.
4. The existing owner rechecks the candidate and application permissions. The managed transport rejects foreign ports and stale state. The full signed workflow compares the runtime, source revision, registry and readiness before and after each external suite. An interruption leaves the original child outcome and incomplete scope visible. The external adapter checks remaining lease time before each tool and readiness around it. Existing tools enforce their own deadlines. Those checks cannot continuously attest a phone. Retain registered preflight, API, OPA and worker evidence separately.
5. Stop on a lost lease, changed identity, unavailable route, unexpected effect, cancellation, budget breach or uncertain cleanup. Use the existing continuity and [controller recovery](contracts.md) paths to reconcile the original operation. Revalidate before observing again. Never replay a write simply because a connection failed.

## Recovery and privacy

`CLOSED` applies to the particular transport marker and child. Review domain disposal, terminal worker state, quiescence, session revocation, reservation settlement and retained evidence separately. With `RECOVERY_REQUIRED`, preserve the claim and original evidence for R03 and the original owner. Never kill a PID from a marker, borrow a manual hold, clear foreign state, change Tailnet policy or delete evidence to make room. The [decision table](../../generated/development/assurance/reference.md#remote-decisions) lists the next safe steps.

Keep receipts under their existing private owners. Share only opaque references and sanitized status. The private binding can correlate a runtime with a checkout. A digest cannot authenticate a reviewer, grant access or verify the installed artifact. No new evidence database, remote daemon, hosted secrets, third-party upload or production UI change is needed.

## Extend one scenario

Use the [contributor workflow](contribute.md). Register the existing capability and reviewed fixed adapter first. Associate its ID exactly once in `assurance_remote_cases.py`. Include all required perspectives, controls and a bounded positive and negative pair. Add explicit outcomes for unavailable tools or human review. A fixture needs exact ownership, expiry, cancellation, verified readback and foreign-state refusal. Keep unknown roles closed in the schema, update the planner inputs and add synthetic cases before requesting independent qualification. Generate only through the portal owner.

## Design references

These links explain design choices. They add no service dependencies, scanner recipes or certification claims.

| Official reference | Local application |
|---|---|
| [Burp DAST hosting](https://portswigger.net/burp/dast/hosting-options) and [site scope](https://portswigger.net/burp/documentation/dast/user-guide/scanning-web-apps/setting-site-scope) | Separate compute from the target and restrict the reviewed scope. |
| [BrowserStack Local](https://www.browserstack.com/docs/local-testing/overview) and [Tailscale grants](https://tailscale.com/docs/features/access-control/grants) | Keep private connectivity limited to approved destinations. |
| [Azure Pipelines agents](https://learn.microsoft.com/azure/devops/pipelines/agents/agents) and [infrastructure security](https://learn.microsoft.com/azure/devops/pipelines/security/infrastructure) | Put private execution on the authorized host. Keep hosted CI synthetic. |
| [Android Debug Bridge](https://developer.android.com/tools/adb) and [OWASP MASTG](https://mas.owasp.org/MASTG/tests/index.html) | Distinguish real device evidence and applicable mobile observations. |
| [Atomic Red Team case structure](https://github.com/redcanaryco/atomic-red-team/wiki/_About-Atomic-Red-Team) | Keep each case small with a prerequisite, expected result, evidence and cleanup. No commands are imported. |
| [AWS FIS templates](https://docs.aws.amazon.com/fis/latest/userguide/experiment-templates.html) | Explicit targets, approved actions and stop conditions inform the inert experiment catalog. |
| [OWASP ASVS](https://asvs.owasp.org/), [WSTG](https://wstg.owasp.org/) and [ZAP modes](https://www.zaproxy.org/docs/desktop/start/features/modes/) | Preserve scoped verification, existing edition-specific controls and safe provider limits. |
| [OpenTelemetry context](https://opentelemetry.io/docs/concepts/context-propagation/) and [NIST SP 800-115](https://csrc.nist.gov/pubs/sp/800/115/final) | Correlate bounded observations within explicit rules of engagement and retain limitations. |
