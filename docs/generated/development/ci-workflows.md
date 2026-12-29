---
title: "CI workflow to task mapping"
description: "CI uses the Lite task surface rather than reintroducing full-product workflows."
status: verified
generated: true
audience: development
source_commit: uncommitted
generated_at: uncommitted
generator: scripts/docs/lite/generate_docs.py
source_fingerprint: 607e67fb2f56acd6a3699eedae69aa683bfc91eb5fa980f4b2b4dd9087285aa6
schema_revision: 1
validation_status: generated
---

# CI workflow to task mapping

<div class="pl-page-meta" markdown>
<span class="pl-status pl-status--verified">Verified</span>
<span class="pl-status pl-status--patch-provided">Development guidance</span>
</div>

CI uses the Lite task surface rather than reintroducing full-product workflows.

- `lite-quality.yml: task lite:check:quick`
- `lite-quality.yml: task lite:dev:assurance:regression`
- `lite-quality.yml: task lite:dev:storage:p2:regression`
- `lite-quality.yml: task lite:dev:storage:p3:regression`
- `lite-quality.yml: task lite:dev:storage:p4:regression`
- `lite-quality.yml: task lite:dev:storage:p5:regression`
- `lite-quality.yml: task lite:dev:storage:productivity:regression`
- `lite-quality.yml: task lite:dev:storage:regression`
- `lite-quality.yml: task lite:dev:storage:terminal:regression`
- `lite-quality.yml: task lite:dev:storage:watch:regression`
- `lite-quality.yml: task lite:docs:assurance:check`
- `lite-quality.yml: task lite:docs:check`
- `lite-quality.yml: task lite:docs:generate`
- `lite-quality.yml: task lite:docs:storage:check`
- `lite-quality.yml: task lite:evidence:parity:check`
- `lite-quality.yml: task lite:evidence:parity:generate`
- `lite-quality.yml: task lite:parity:api`
- `lite-quality.yml: task lite:parity:backend`
- `lite-quality.yml: task lite:parity:contracts:check`
- `lite-quality.yml: task lite:parity:selectors`
- `lite-quality.yml: task lite:photo-backup:candidate:full`
- `lite-quality.yml: task lite:test:docs`
- `lite-quality.yml: task lite:test:storybook`
