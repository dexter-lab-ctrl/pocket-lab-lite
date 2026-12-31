# Increment E: release readiness and continuous qualification

Increment E adds a read-only readiness projection to the existing assurance
harness. It joins the current candidate identity, change-impact plan, lane and
hosted-CI obligations, supported evidence receipts, security/lifecycle gaps,
and storage observations into one bounded report. It does not replace any
producer, release, signing, approval, recovery, device, or deployment owner.

## First five minutes

Use a clean checkout and the project-managed Task entry points:

```bash
task lite:dev:assurance:readiness -- --base main --candidate HEAD --intent qualification
task lite:dev:assurance:readiness:explain -- --base main --candidate HEAD --intent qualification --details
task lite:dev:assurance:readiness:checklist -- --base main --candidate HEAD --intent release
```

For machine-readable output:

```bash
task lite:dev:assurance:readiness -- --base main --candidate HEAD --intent release --format json
```

To consume one real authenticated GitHub Actions observation, select the run
explicitly. This is the only readiness path that requests network access:

```bash
task lite:dev:assurance:readiness -- \
  --base main --candidate HEAD --intent qualification \
  --ci-run RUN_ID --format json
```

The adapter derives the repository from the fixed `origin` remote, reads only
the repository Actions run and jobs through authenticated `gh api`, and binds
the run to the exact pull-request head, base, workflow path, required job names,
terminal gate steps, candidate tree and current workflow checkout contract.
Missing authentication, wrong repository, wrong PR/base, malformed responses,
missing jobs and incomplete attempts remain explicit collection errors. The
current workflow's `isolated-devpc-qualification` job uses an explicit
candidate ref and can satisfy its exact hosted obligation. `quick-and-docs`
and `ui-performance-qualification` currently use the pull-request synthetic
merge checkout; they remain `INCOMPATIBLE` until the workflow contract proves
an exact candidate checkout. A green PR head badge alone is not accepted.

The narrow retained-owner selector reuses existing fixed report readers and
does not accept arbitrary paths:

```bash
task lite:dev:assurance:readiness -- \
  --base main --candidate HEAD --intent qualification \
  --owner isolated:RUN_ID --format json
```

Only the fixed `controller` and `isolated` owner roots are supported. The
report must be custody-valid, complete, successful and bound to the exact
candidate/tree before it can enter the corresponding lane. Old, partial,
fixture, physical or production reports remain missing or incompatible.

The report binds its decision to exact base and candidate commits and trees,
the current clean-checkout state, plan/catalog/policy/schema fingerprints and
the declared intent. `READY FOR SCOPED OWNER REVIEW` means only that the named
scope has the required evidence. It never means that a release is published,
signed, promoted, activated, deployed, or authorized.

## Status and evidence semantics

Each obligation retains its applicability, owner, target, profile, original
outcome, attempt history, freshness, compatibility, cleanup disposition and
next safe action. Collection records the selected source, owner, authentication
mode, exact source identity and bounded lookup errors. Missing, stale, incompatible, partial, environment-partial,
deferred and review-only observations remain distinct. A retry can establish
its own scope but cannot erase an earlier failed attempt. A fixture receipt is
labelled `fixture`; it is not native, hosted, physical, production or signed
evidence.

The `development` intent is a source-only Dev/Test review. `qualification`
requires the current dynamic lane and hosted-job set for the bounded Dev-PC
scope. `release` additionally keeps artifact, SBOM, provenance, trusted
lifecycle, security, native/performance and independent Owner obligations
blocking until their owning contracts provide compatible evidence.

## Bounded comparison and export

`--export` writes one new, digest-addressed convenience report below the
existing private Codex report root. It does not overwrite authoritative
evidence or create policy/state. Compare two exported IDs with:

```bash
task lite:dev:assurance:readiness:compare -- \
  --baseline-run REPORT_ID --run REPORT_ID --format json
```

Comparison is accepted only for compatible intent, scope, base, tree, catalog,
policy, schema and CI identities. Results are limited to newly blocking,
still blocking, resolved with evidence, now stale and applicability-changed
obligations. There is no automatic carry-forward, retry, gate waiver or task
dispatch.

## Qualification boundary

The focused regression route is:

```bash
task lite:dev:assurance:readiness:regression
```

It uses deterministic synthetic receipts to prove identity binding, mandatory
obligation closure, attempt preservation, artifact separation, security
fail-closed behavior, native/lifecycle deferral, comparison and no-authority
semantics. The fixtures are explicit test evidence only. They do not prove a
real artifact, hosted CI run, Android/ARM64 observation, physical performance
pair, trusted lifecycle completion or product release readiness.

The focused continuation tests also exercise the public collection path with
deterministic API doubles: exact candidate CI is accepted, synthetic merge
checkouts are rejected, missing positive-proof fields fail closed and final
artifact normalization drives the aggregate, blocker and checklist views from
one obligation set. A real `--ci-run` observation is optional and remains
read-only; lookup failure never accepts copied status JSON.

When a report is incomplete, follow its ordered checklist and the linked
existing owner route. Do not paste report text into a shell, treat a badge as a
receipt, read an arbitrary path, contact a device, refresh a scanner, run a
release, or clear a storage reservation to make the report green.
