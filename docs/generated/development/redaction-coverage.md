---
title: "Redaction coverage"
description: "Consolidated source-owned redaction and generated-artifact secret-safety coverage."
status: verified
generated: true
audience: development
source_commit: uncommitted
generated_at: uncommitted
generator: scripts/docs/lite/generate_platform_catalogs.py
generator_version: 1
source_fingerprint: 07f0342c1c046c14bc6d8cf111a5fbc8328851505800032c1d4523c39abc52f2
schema_revision: 1
validation_status: generated
---

<div class="pl-page-meta" markdown>
<span class="pl-status pl-status--verified">Verified</span>
<span class="pl-status pl-status--patch-provided">Source generated</span>
</div>

# Redaction coverage

| Area | Coverage |
| --- | --- |
| Coverage Sources | scripts/dev/lite/redaction_check.py, scripts/dev/lite/har_tool.py, tests/backend/test_lite_api.py, tests/backend/test_lite_security.py |
| Sensitive Key Patterns | password, token, secret, credential, authorization, cookie, private_key, api_key, nats_url, restic |
| Sensitive Value Patterns | Bearer <token>, private key PEM, credentialed NATS URL, Tailscale auth key, absolute Android private path |
| Verified Third Party Source Handling | The redaction checker may normalize one expression only when the file bytes match the locked Playwright 1.60.0 trace-viewer bundle; changed, unknown, or adjacent evidence remains scanned. |
| Structured Evidence Patterns | JSON and HAR header objects plus browser-storage cookie values remain redaction-scanned; [REDACTED] is the only accepted marker. |
| Redacted Api Fields | derived from response sanitizers and tests |
| Redacted Event Fields | event catalog redacted_fields metadata |
| Log Redaction Tests | tests/backend/test_lite_api.py, tests/backend/test_lite_security.py |
| Har Redaction Tests | scripts/dev/lite/har_tool.py |
| Schema Spy No Data Check | temporary database row count is zero before SchemaSpy |
| Generated Document Secret Scan | platform check scans generated Markdown, JSON, HTML, DOT and SVG |
| Unresolved Coverage Gaps | runtime-only third-party output remains subject to the existing redaction gate |
