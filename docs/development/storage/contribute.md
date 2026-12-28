# Maintain the living handbook

Change the source that owns the behavior first. Keep explanatory pages small enough to answer one question. A generated page is a projection of reviewed source, never a second authority.

## Choose the right source

| Change | Author it once | Review before publishing |
| --- | --- | --- |
| New Task or alias | Root or reachable Taskfile and handler parser | Inspect dependencies, forwarding, allowed choices, side effects and failure exits. Extend the relevant route in `scripts/docs/storage/commands.py`. Include a refusal fixture. |
| Producer | Canonical producer registry, profiles, admission and owner contracts | Bind namespaces, references, cleanup, terminal recovery, peak and coordination scope. A derived observation belongs in the separate derived registry. |
| Policy or profile | `contracts/dev-storage` and the runtime owner | Check required protections, units, version, migration and historical compatibility. An example must never override policy. |
| Reason or schema | Owning enum or explanation map and schema | Add a plain-language explanation and a read-only next step. Register new reason families in the projection and add a negative case. |
| Map or flow | [Reviewed relationships](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/architecture/metadata/development-storage.yml) | Keep stable IDs, bind real sources, explain each edge in words, test both themes and preserve existing anchors. |
| Evidence | Sanitized milestone in the same model | Cite the PR, merge date, exact source and available tree. Record the bounded decision and limitation. Keep private proof outside the site. |

### Examples of changes

For a new advisory producer, add the canonical mapping and real preflight route, then verify that the parser choices, reference and IDE prompt agree. A preflight example must prove no reservation is created. For a new Observe step, add its symbol to the view's `refs` and connect both success and refusal paths. Keep conceptual labels separate from literal states.

For a later Windows banner confirmation, add a dated evidence row with the actual tested revision, channel, session type and exact observed presentation. Preserve the earlier Notification Center result. If a claim becomes stale, downgrade the current interpretation, explain the narrower scope and link the correction on the same PR. Never replace an unknown tree with a nearby merge.

## Tutorial template

```markdown
# How to answer one developer question

Describe the outcome and who owns it.

## Before you start

List the platform, current evidence, safe prerequisites and stop condition.

## Inspect and decide

Give a read-only example. Label any fixture and explain its limits.

## If it stops

Preserve the original evidence. Identify the owner and the next safe command.

## Related reference

Link to the canonical command, component, contract and assurance boundary.
```

## Regeneration order

1. Add new inputs to Git's inventory. Keep the original historical page and anchors. Register each new page once in Build & Test.
2. For reviewed input changes, inspect the actual delta before updating the Git blob identities under `review`. Use the staged file's object ID from `git ls-files --stage`. A changed root Taskfile requires effect review even when its count stays constant.
3. Run `task lite:docs:storage:generate`. Make new owned outputs Git-visible. Follow with `task lite:docs:storage:check`. Review machine contracts and any unclassified entries. Correct the authority or projection, never the rendered bytes.
4. Run `task lite:docs:generate`, incorporate new tracked outputs and refresh the Codebase Map last. Then use `task lite:docs:check` and `task lite:test:docs`. Keep producer-owned scratch bounded.
5. Inspect mobile and desktop navigation, offline diagrams, accessibility, search, print and both themes. Run the existing broad gate and collect CI evidence for the published commit. Record any unavailable environment separately.

For release of this documentation change follow the [independent handover](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/feat/dev-storage-living-architecture-docs/engineering/chatgpt/development-storage-phase-e.md). Neither portal work nor a green build grants authority to run storage qualification or mutate a host.
