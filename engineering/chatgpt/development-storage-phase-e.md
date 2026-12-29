# Development Storage handbook · Independent Phase E

**Source handover · 29 December 2026 · Q0 through Q6 pending · Unvalidated**

Continue [draft PR #681](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/681) on `feat/dev-storage-living-architecture-docs` in `dexter-lab-ctrl/pocket-lab-lite`. Use one primary Codex agent on the Dev-PC. Preserve every previous checkpoint. The scope is the documentation and its qualification infrastructure. Correct demonstrated problems in that scope in forward commits on this branch. Stop for Owner review after reporting. Do not merge, tag, deploy, activate anything or start a wider P5 qualification.

## Publication and custody

| Stage | Published commit | Git tree | Scope |
| --- | --- | --- | --- |
| Main | [265c09b83a834f5886aea8bbd65422b56acda2fe](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/265c09b83a834f5886aea8bbd65422b56acda2fe) | `089fe5b4690eef311c6f44010f0d682c23e34459` | Remote baseline after #680 |
| A | [48edcda3d3ac333a2159512f2dbaa4e1c86822f3](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/48edcda3d3ac333a2159512f2dbaa4e1c86822f3) | `5df5a0e5660cd487838b9c36b34c5da04d544d2c` | Reconcile storage authorities, census and Build & Test navigation |
| B | [dd449581813eff9301acb1e6aa5321cf4ecd3d9c](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/dd449581813eff9301acb1e6aa5321cf4ecd3d9c) | `01f925ab2bb6713a4a65d7641c38bb05ca1e9609` | Describe relationships, bind evidence, parse Task and CLI sources and project references |
| C | [3239aacc582a6b23847b60bb234f97677bbafdb9](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/3239aacc582a6b23847b60bb234f97677bbafdb9) | `047520f960c62f8380053d0d8fee5180af000602` | Write the learning path, practical guides, troubleshooting and contributor procedure |
| D | [33adca49fd5aeb98e7fdccd87ce6a04a623a972a](https://github.com/dexter-lab-ctrl/pocket-lab-lite/commit/33adca49fd5aeb98e7fdccd87ce6a04a623a972a) | `b799a7608a5feb2890c95cfb836d96d62629f4d1` | Integrate the portal, owned output contract, static tests, browser cases and workflow |

The D commit is the exact published A–D implementation head. The **initial Phase E candidate** is its direct child adding only `engineering/chatgpt/development-storage-phase-e.md`. Its exact commit and tree are recorded in the **Phase E candidate** row in [PR #681](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/681). A Git file cannot contain its own commit or enclosing tree ID. Resolve the immutable introduction of this file as follows and compare all three fields to that PR row and the D parent before proceeding.

```bash
git log --diff-filter=A --format='%H %T %P' -- engineering/chatgpt/development-storage-phase-e.md
```

Use the recorded candidate even if main has moved. If the feature branch advanced, reconcile all subsequent commits and their authority with the PR before testing. Keep the initial binding and log a separate superseding candidate. Never force-update, discard changes, switch the owner's working directory or overwrite a concurrent edit. If the PR lacks the exact candidate, the parent chain differs or more than this file changed between D and the initial candidate, resolve provenance before relying on it.

## Rules for the independent session

- Work from a clean, private, isolated Linux checkout on the supported development filesystem. No inherited host credentials, shared operational directory, production environment, job, state database or notification configuration. Do not collect live runtime data. Use only the existing promoted sanitized baseline. No SSH, owner enrollment, signer, scheduled Observe, notification test, data migration, NAS mount or historical cleanup.
- Establish independent free bytes and inodes on the guest filesystem and free bytes on the actual physical volume backing it before creating large outputs. For WSL2, get the host volume mapping from the owning Dev-PC environment. A specific drive letter is never assumed. Use `df -PB1 .` and `df -Pi .` on Linux. Compare with the backing volume's `SizeRemaining` from Windows `Get-Volume` in a separate trusted local session. Keep only sanitized totals, measurement source and UTC time in the private ledger. Sparse virtual capacity is insufficient on its own. Do not compact the VHDX. An unknown destination stays unknown.
- Recheck before and after Q2, Q3, Q5 and any repeat. Respect current tracked floors, peak allowances and applicable stricter host constraints. Defer a heavy gate if capacity cannot be established or producer admission blocks it. Keep disposable reports, caches and temp space bounded. Use the existing approved docs scratch owner for browser work. Leave its reservation, manifests, failure traces and terminal evidence intact. Never point a test at an older run or manually clear a lock or ledger. Do not duplicate large outputs merely to compare them.
- Keep a private UTC ledger, checkpoint notes for Q0–Q6, a redacted session transcript and a final report outside the checkout. Record a row **before and after** each gate. Include start/end UTC, Q ID, source SHA/tree, index or candidate tree, clean/dirty scope, exact command, tool versions, evidence source and digest, duration, exit code, observed result, unknowns, first failure, classification, correction commit and rerun disposition. Preserve original failures. Keep sensitive details out of commands and public logs. Append a sanitized checkpoint to the same PR after each stage. Never replace the A–D description.
- Use **verified**, **bounded**, **partial**, **deferred**, **unavailable**, **historical**, **failed** and **unvalidated** precisely. Distinguish static source, fixture, rendered site, exact-head CI and physical host evidence. A pass belongs to one candidate and scope. No independent host, production support or live platform claim follows from a documentation check.

## Q0 · Bind the candidate and source authorities

Run only in the isolated checkout. Obtain the branch with the normal authenticated Git transport. Use the approved GitHub connector for the PR identity or the read-only CLI equivalent below. Do not infer a branch head from a workflow's synthetic merge.

```bash
git fetch origin main feat/dev-storage-living-architecture-docs
git status --porcelain=v1 --untracked-files=all
git branch --show-current
git rev-parse HEAD 'HEAD^{tree}' 'HEAD^'
git rev-parse origin/feat/dev-storage-living-architecture-docs
git merge-base origin/main HEAD
git log --diff-filter=A --format='%H %T %P' -- engineering/chatgpt/development-storage-phase-e.md
git diff --name-status 33adca49fd5aeb98e7fdccd87ce6a04a623a972a HEAD
gh pr view 681 --repo dexter-lab-ctrl/pocket-lab-lite --json number,state,isDraft,baseRefName,headRefName,headRefOid
```

Require the intended branch, clean status, an open draft against main, matching local, remote and PR SHA and exact tree. Record base drift and any explicitly reconciled successor separately. Read applicable repository guidance. Inspect `Taskfile.yml`, its reachable includes, `tasks/Taskfile.docs.yml`, `.github/workflows/lite-quality.yml`, `scripts/dev/lite/run-gate.sh`, docs producer and browser configuration before invoking each task. Check for unrelated writes, dependency downloads or live requirements. Stop only the affected gate if it would escape the isolated environment.

**Tool readiness is unknown.** Reconcile with CI and tracked lockfiles first. The baseline uses Python 3.14.4, Task 3.50.0 and Node 24.16.0. Use the existing repository virtual environment and pinned dev/runtime constraints, `requirements-docs.txt` (MkDocs 1.6.1, Material 9.7.7, PyMdown 11.0.1, PyYAML 6.0.3 and jsonschema 4.26.0), lockfile browser dependencies, approved Chromium and existing Java, Graphviz, SchemaSpy and parity tooling. Use local icons and bundled Mermaid. Check `task --version`, `.venv/bin/python --version`, `node --version`, `dot -V` and `task lite:docs:tools:check`. Record missing dependencies or incompatible native rendering versions. Use only normal approved setup in an isolated environment. No implicit network access from a generator, ad hoc package upgrades, privilege escalation or public renderers.

Reconcile the [census](development-storage-census.md) against Git and Task source. The inspected baseline has 138 public root definitions including the exact namespace, zero direct internal or alias definitions and zero additional direct entries across seven flattened includes. Recount sets and edges, including aliased names and adjacent qualification, scratch, browser and release dependencies. Do not freeze the baseline count as the gate. Check historic Git blob `df53f2f64af8739e1dd8dab5012078e18f354721` at `docs/development/developer-storage-lifecycle.md` and preserve its dated content and original anchor route.

## Q1 · Focused static qualification

```bash
task lite:docs:storage:tests
```

Run before creating projections. This invokes the authored pytest suite with bytecode, plugin autoload and pytest cache disabled. It uses synthetic inputs, an isolated temporary output root and a substituted diagram renderer. It must not require any live developer storage. Inspect failures for a real parser, model, test or environment problem. Never loosen the reference or policy to force a pass.

1. Compare the independent Task set with the adapter. Exercise duplicates, include metadata, aliases, internal inheritance, missing dependencies, unknown commands, inert templates and stale reviewed blob identities.
2. Check quoted and direct forwarding, required fields, types, choices, mutually exclusive output selectors, IDE choices, explicit effect classification, unsupported flags and every executable example.
3. Challenge missing source symbols, disconnected edges, stale claims, broken anchors, schema drift, unsafe strings and unowned paths. Inspect policy, profiles, DDL, reason maps and the fixture envelopes. Reject active HTML, secrets, raw evidence and external assets.
4. Require equal fixture bytes for different discovery orders, complete fingerprints, a valid manifest, exact historical preservation, drift/orphan failure, no subprocess or live DB during projection and lossless map defaults. Real SVG rendering is a Q2 dependency.

## Q2 · Generate, compare and own every output

The source-only candidate deliberately lacks tool-owned files. A pre-generation storage check, strict build or hosted job may report missing pages, assets, stale manifests or stale downstream indexes. No such result was examined by the implementation author.

| Output | Owner and intended extent |
| --- | --- |
| `docs/development/storage/` | Fifteen authored pages. Keep separate from regenerated reference. |
| `docs/generated/development/storage/` | Storage adapter. Six architecture pages, seven grouped command pages, configuration, reasons and assurance. |
| `docs/assets/development-storage/` | Storage adapter through the existing Graphviz renderer. Five view directories, each with light and dark SVG and DOT. Eleven behavior and two ER Mermaid blocks are embedded in Markdown. |
| `contracts/generated/development-storage/manifest.json` | Schema-bound input hashes, review status, dependency/anchor/effect map and digests of all other owned outputs. |
| Existing knowledge, architecture, development and enterprise pages and contracts, IA, quality, intelligence, repository and browser maps | Existing canonical generators only. Inspect ownership and stage the exact authorized paths. Never edit a generated file by hand. |

Use a private, empty `EVIDENCE_DIR` outside the checkout, already assigned by the operator to this session. No shell tracing. Capture failure status for each command even if the transcript is piped.

```bash
set -euo pipefail
: "${EVIDENCE_DIR:?provide the private qualification evidence directory}"
task lite:docs:storage:generate
git add -N -- docs/generated/development/storage docs/assets/development-storage contracts/generated/development-storage/manifest.json
task lite:docs:storage:check
storage_digest() {
  find docs/generated/development/storage docs/assets/development-storage contracts/generated/development-storage -type f -print0 |
    LC_ALL=C sort -z | xargs -0 sha256sum
}
storage_digest > "$EVIDENCE_DIR/storage-first.sha256"
task lite:docs:storage:generate
task lite:docs:storage:check
storage_digest > "$EVIDENCE_DIR/storage-second.sha256"
cmp "$EVIDENCE_DIR/storage-first.sha256" "$EVIDENCE_DIR/storage-second.sha256"
git status --short --untracked-files=all
```

Expect identical paths and bytes including real Graphviz output, a stable source fingerprint, no orphan, no pending review and exactly one anchor per command. The focused generator owns only three output roots, has its own byte budget and refuses stale files, aliases and symlinks. Inspect stale paths individually. Do not remove unrelated files or use blanket Git staging. A strict check failure requires a recorded source correction or a blocked disposition.

Run the canonical pipeline with the new outputs visible to Git. Stage only reviewed outputs in the isolated index. Verify newly created secondary outputs are visible to Git before the final map pass. When subsequent tracked paths first appear, rerun dependent generators in order.

```bash
task lite:docs:generate
git status --short --untracked-files=all
```

Canonical order starts with tools, contracts, platform, promoted runtime, parity, health and architecture. Storage precedes knowledge, intelligence, development, production and enterprise pages, SchemaSpy and diagrams. Codebase Map runs last. After explicit staging of newly owned paths, close the inventory and compare the complete generated set twice in the same environment.

```bash
task lite:docs:codebase-map:generate
task lite:docs:codebase-map:check
portal_digest() {
  git ls-files -z -- docs/generated docs/assets contracts/generated mkdocs.yml |
    LC_ALL=C sort -z | xargs -0 sha256sum
}
portal_digest > "$EVIDENCE_DIR/portal-first.sha256"
task lite:docs:generate
task lite:docs:codebase-map:generate
task lite:docs:codebase-map:check
portal_digest > "$EVIDENCE_DIR/portal-second.sha256"
cmp "$EVIDENCE_DIR/portal-first.sha256" "$EVIDENCE_DIR/portal-second.sha256"
git status --short --untracked-files=all
```

Compare new file lists, unexpected tracked changes and any additional generator-owned roots too. Resolve drift at source. Do not accept unstable order, clock-dependent bytes, local paths, implicit remote data, an invisible input or stale self-reference. `task lite:docs:sync` wraps generation and strict checking for an already reconciled inventory. Avoid redundant full reruns when the same evidence is already established.

## Q3 · Render and use the portal

```bash
task lite:docs:check
task lite:test:docs
```

The combined check owns strict MkDocs, existing schema and backend coverage, diagram checks and the runtime network fence. Use the standard documentation producer for Playwright only when its isolated scratch, browser dependencies, current admission and capacity permit. It may create temporary state and managed test evidence **in the isolated checkout**. Do not bypass admission or change Watch, scheduling, live storage or production state. Distinguish the browser harness's own effects from the static docs adapter. Check reservations, terminal disposition and retained failures through authorized producer evidence without opening private stores.

- Inspect Build & Test and all four journeys using desktop and mobile projects. Follow keyboard focus, a copied inspection example, content tabs, local search for Storage Watch, global Task links and preserved historical links. Review focus order, accessibility findings, contrast and narrow viewport overflow.
- Inspect each map in both palettes with no remote requests. Follow component links from the standalone SVG. Confirm local icon pins, legible labels, text alternatives, reader-facing legends, long identifiers and the print view. Review all Mermaid blocks including the ER views and the state machine, reduced motion, search index entries, instant navigation and theme changes. Check broken anchors in built HTML even when a Markdown source link is valid.
- Keep screenshots, if required, sanitized and private. Do not infer current platform status from example text. Exercise original portal regression suites too.

## Q4 · Inspect all authority boundaries

Use one audit row per exact task and per diagram. Compare its source, wrapper, parser, dependency closure, defaults, option exclusions, output, error exits, authority, platform, next action, fixture and links. Mark unclear branches unknown. In particular, inspect the display gate versus direct parsers, environment names without values, terminal selection, P4 real-producer cases, QTC privileges, R03 proposal versus execution, R04 enrollment, Observe's derived writes, acknowledgement versus delivery, and platform-specific notification requirements. Never run a protected or mutating command for documentation proof.

Trace P0/P0.5 and P1B as history. Check P1A scratch, P2 vetoes, P3 plan/approval versus effect/receipt, P4 profiles, leases and activation, P5 defaults and R01–R05. Compare SQLite tables and explicit foreign keys with source strings. Keep Insights JSON separate from the accounting and alert stores. Reconcile the actual producer registry and derived registry with component IDs, policy thresholds, disabled settings and schema versions. Review the reason catalog against its named sources. Extend genuinely missing coverage through source and negative fixtures.

Review every #664–#680 record against its final public disposition. Never upgrade #669 retroactively. Preserve the narrower later R03 settlement, incomplete R01 managed totals, conservative R02 fallback, R04 participant limits, Observe-only timer, P4 Standard scope, synthetic Watch transitions and #680 Notification Center result. Transient banner, genuine future scheduled delivery, independent hosts, real seven-day histories, native macOS, NAS, compaction, P6/P7 and production coverage require their own evidence. Missing individual source trees, private reports and original transcripts are unavailable here. For a proposed correction, have the evidence owner review the original privately, supply a sanitized summary with source/tree, date, claim, scope, limitations and stable citation, then amend the model with a new reviewed disposition. Keep previous history and all unknowns intact.

## Q5 · Final gate and exact candidate

- Inspect the complete tracked inventory, output ownership, staged diff and preservation of historical anchors. Bind any documentation fixes and regenerated projections to coherent forward commits. If a correction changes input identities, update reviewed Git blob pins only after inspecting the actual handler, options and effects. Rebuild affected outputs, refresh the map last and repeat impacted checks against the final bytes.
- Use a clean checkout of the published candidate for the final evidence. A previously generated dirty tree is insufficient. Confirm all source files, including new docs, tests, metadata and handover, have map nodes. Compare identities, symbol and relationship navigation, search prefixes and restoration of absent fields. Baseline browser size was 9,989,657 bytes. Preserve the **strictly below 10,000,000 bytes** contract and the original search bound. No omitted tracked files, limit increases, hand edits or further arbitrary truncation.
- Inspect the full gate's prerequisites and disposable environment first. Use the existing isolated, non-release path. No live stack, real device, notification, protected qualification or production work is authorized.

```bash
task lite:docs:codebase-map:check
wc -c < docs/generated/assets/knowledge/repository-codebase-map.json
task lite:docs:storage:check
task lite:check
git status --porcelain=v1 --untracked-files=all
git log -1 --format='%H %T %P'
```

Record hosted workflow name, run URL, job conclusions, exact checked-out candidate SHA and corresponding tree. The hosted quick gate and mocked browser jobs do not replace an unavailable comprehensive local gate. If pinned dependencies, admission, backing capacity or platform support block a local check, name the specific limitation and mark the affected evidence environment-partial. Use exact-head hosted results only for the matching scope. Avoid blind retries or changes to skips, timeouts, approval boundaries or thresholds. A new commit needs new evidence.

## Q6 · Report and stop

Append an executive checkpoint to [PR #681](https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/681). Include base, published head/tree, checkpoint table, commands and counts, artifact ownership, reproducibility digests, browser matrix, map bytes and headroom, historical continuity, source gaps, CI links, environmental limits and any corrective commits. Preserve the local ledger, transcript, checkpoint documents and final report. Link only sanitized public evidence. Use **qualified for the documented scope** only when all required evidence is present. Otherwise state **partial**, **blocked** or **failed** with the next concrete gate. Leave the PR open for Owner review. No automatic merge or release.

## Source inventory by checkpoint

### A · Reconcile storage authorities, census and Build & Test navigation

- [mkdocs.yml](../../mkdocs.yml)
- [scripts/docs/enterprise/documentation_ia_core.py](../../scripts/docs/enterprise/documentation_ia_core.py)
- [docs/development/storage/index.md](../../docs/development/storage/index.md)
- [engineering/chatgpt/development-storage-census.md](../../engineering/chatgpt/development-storage-census.md)

### B · Describe relationships, bind evidence, parse Task and CLI sources and project references

- [architecture/metadata/development-storage.yml](../../architecture/metadata/development-storage.yml)
- [contracts/metadata/development-storage.schema.json](../../contracts/metadata/development-storage.schema.json)
- [scripts/docs/storage/source.py](../../scripts/docs/storage/source.py)
- [scripts/docs/storage/commands.py](../../scripts/docs/storage/commands.py)
- [scripts/docs/graphviz/graphviz_renderer.py](../../scripts/docs/graphviz/graphviz_renderer.py)
- [scripts/docs/storage/views.py](../../scripts/docs/storage/views.py)
- [scripts/docs/storage/generate.py](../../scripts/docs/storage/generate.py)
- [scripts/docs/enterprise/enterprise_completion.py](../../scripts/docs/enterprise/enterprise_completion.py)

### C · Write the learning path, practical guides, troubleshooting and contributor procedure

- [docs/development/storage/first.md](../../docs/development/storage/first.md)
- [docs/development/storage/platforms.md](../../docs/development/storage/platforms.md)
- [docs/development/storage/everyday.md](../../docs/development/storage/everyday.md)
- [docs/development/storage/terminal.md](../../docs/development/storage/terminal.md)
- [docs/development/storage/insights.md](../../docs/development/storage/insights.md)
- [docs/development/storage/tools.md](../../docs/development/storage/tools.md)
- [docs/development/storage/watch.md](../../docs/development/storage/watch.md)
- [docs/development/storage/capacity.md](../../docs/development/storage/capacity.md)
- [docs/development/storage/produce.md](../../docs/development/storage/produce.md)
- [docs/development/storage/recover.md](../../docs/development/storage/recover.md)
- [docs/development/storage/preserve.md](../../docs/development/storage/preserve.md)
- [docs/development/storage/notifications.md](../../docs/development/storage/notifications.md)
- [docs/development/storage/troubleshooting.md](../../docs/development/storage/troubleshooting.md)
- [docs/development/storage/contribute.md](../../docs/development/storage/contribute.md)

### D · Integrate the portal, owned output contract, static tests, browser cases and workflow

- [tasks/Taskfile.docs.yml](../../tasks/Taskfile.docs.yml)
- [.github/workflows/lite-quality.yml](../../.github/workflows/lite-quality.yml)
- [scripts/docs/enterprise/documentation_ia_core.py](../../scripts/docs/enterprise/documentation_ia_core.py)
- [scripts/docs/knowledge/generate_codebase_map.py](../../scripts/docs/knowledge/generate_codebase_map.py)
- [docs/javascripts/codebase-map.js](../../docs/javascripts/codebase-map.js)
- [scripts/docs/lite/generate_docs.py](../../scripts/docs/lite/generate_docs.py)
- [scripts/docs/lite/generate_platform_catalogs.py](../../scripts/docs/lite/generate_platform_catalogs.py)
- [scripts/docs/intelligence/generate_documentation_intelligence.py](../../scripts/docs/intelligence/generate_documentation_intelligence.py)
- [scripts/docs/graphviz/architecture_pages.py](../../scripts/docs/graphviz/architecture_pages.py)
- [scripts/docs/knowledge/generate_knowledge.py](../../scripts/docs/knowledge/generate_knowledge.py)
- [scripts/docs/enterprise/enterprise_completion.py](../../scripts/docs/enterprise/enterprise_completion.py)
- [scripts/docs/storage/__init__.py](../../scripts/docs/storage/__init__.py)
- [architecture/metadata/development-storage.yml](../../architecture/metadata/development-storage.yml)
- [docs/stylesheets/components.css](../../docs/stylesheets/components.css)
- [scripts/docs/storage/views.py](../../scripts/docs/storage/views.py)
- [scripts/docs/storage/generate.py](../../scripts/docs/storage/generate.py)
- [scripts/docs/storage/source.py](../../scripts/docs/storage/source.py)
- [scripts/docs/storage/commands.py](../../scripts/docs/storage/commands.py)
- [contracts/metadata/development-storage-output.schema.json](../../contracts/metadata/development-storage-output.schema.json)
- [docs/development/storage/contribute.md](../../docs/development/storage/contribute.md)
- [tests/fixtures/docs/development-storage.json](../../tests/fixtures/docs/development-storage.json)
- [tests/docs/test_storage_handbook.py](../../tests/docs/test_storage_handbook.py)
- [tests/docs/storage-handbook.spec.ts](../../tests/docs/storage-handbook.spec.ts)

The handover commit adds this file only. The source-only implementation session executed none of Q0–Q6.
