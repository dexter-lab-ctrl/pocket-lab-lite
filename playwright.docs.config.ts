import { fileURLToPath } from 'node:url';
import { randomUUID } from 'node:crypto';
import { defineConfig, devices } from '@playwright/test';
import { resolveLiteBrowser } from './scripts/dev/lite/resolve-browser.mjs';
import { mkdirSync } from 'node:fs';
import { resolve, dirname } from 'node:path';

const browser = resolveLiteBrowser();
const launchOptions = browser.executable_path ? { executablePath: browser.executable_path } : undefined;
const baseURL = process.env.LITE_DOCS_URL || 'http://127.0.0.1:8001/pocket-lab-lite/';
const python = process.env.POCKETLAB_DEV_PYTHON || process.env.PYTHON || '.venv/bin/python';

const repoRoot = dirname(fileURLToPath(import.meta.url));
const configuredScratch = process.env.POCKETLAB_DEV_TMPDIR
  || process.env.TMPDIR
  || process.env.TMP
  || process.env.TEMP
  || '.pocketlab-dev/tmp';
const pocketLabDevScratchRoot = resolve(repoRoot, configuredScratch);
const pocketLabDocsNamespace = resolve(pocketLabDevScratchRoot, 'playwright');
const docsRunId = process.env.POCKETLAB_DOCS_RUN_ID
  || `direct-${process.pid}-${Date.now()}-${randomUUID().slice(0, 12)}`;
const pocketLabDocsTempDir = resolve(
  process.env.POCKETLAB_DOCS_RUN_SCRATCH || `${pocketLabDocsNamespace}/${docsRunId}`,
);
const pocketLabDocsProcessTempDir = resolve(
  process.env.POCKETLAB_DOCS_RUN_TMPDIR || pocketLabDocsTempDir,
);
const pocketLabDocsEvidenceRoot = resolve(
  process.env.POCKETLAB_DOCS_RUN_EVIDENCE
    || `${repoRoot}/.pocketlab-dev/validation/docs-scratch/unmanaged/${docsRunId}`,
);
const pocketLabDocsReportRoot = resolve(
  process.env.POCKETLAB_DOCS_RUN_REPORTS || `${pocketLabDocsEvidenceRoot}/reports`,
);
const pocketLabDocsDiagnosticsRoot = resolve(
  process.env.POCKETLAB_DOCS_RUN_DIAGNOSTICS || `${pocketLabDocsEvidenceRoot}/diagnostics`,
);

mkdirSync(pocketLabDocsTempDir, { recursive: true });
mkdirSync(pocketLabDocsProcessTempDir, { recursive: true });
mkdirSync(pocketLabDocsEvidenceRoot, { recursive: true });
mkdirSync(pocketLabDocsReportRoot, { recursive: true });
mkdirSync(pocketLabDocsDiagnosticsRoot, { recursive: true });

process.env.POCKETLAB_DEV_TMPDIR = pocketLabDevScratchRoot;
process.env.TMPDIR = pocketLabDocsProcessTempDir;
process.env.TMP = pocketLabDocsProcessTempDir;
process.env.TEMP = pocketLabDocsProcessTempDir;

export default defineConfig({
  testDir: './tests/docs',
  timeout: 45_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  outputDir: resolve(pocketLabDocsReportRoot, 'test-results'),
  reporter: process.env.POCKETLAB_DOCS_RUN_MANIFEST && /^[a-f0-9]{32}$/.test(docsRunId) ? [
    ['list'],
    ['html', { outputFolder: resolve(pocketLabDocsReportRoot, 'html'), open: 'never' }],
    ['junit', { outputFile: resolve(pocketLabDocsReportRoot, 'junit.xml') }],
    ['./scripts/dev/lite/p4-playwright-report.ts', { outputFile: resolve(pocketLabDocsReportRoot, 'p4-projection.json'),
      producer: 'pocketlab-lite.docs-playwright', runId: docsRunId, projects: ['docs-desktop', 'docs-mobile'] }],
  ] : [
    ['list'],
    ['html', { outputFolder: resolve(pocketLabDocsReportRoot, 'html'), open: 'never' }],
    ['junit', { outputFile: resolve(pocketLabDocsReportRoot, 'junit.xml') }],
  ],
  use: {
    baseURL,
    launchOptions,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'off',
  },
  projects: [
    { name: 'docs-desktop', use: { ...devices['Desktop Chrome'], launchOptions } },
    { name: 'docs-mobile', use: { ...devices['Pixel 7'], launchOptions } },
  ],
  webServer: process.env.POCKETLAB_SKIP_DOCS_WEB_SERVER ? undefined : {
    command: `${python} scripts/dev/lite/docs_mkdocs_server.py`,
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: {
      ...process.env,
      POCKETLAB_DOCS_RUN_MANIFEST: process.env.POCKETLAB_DOCS_RUN_MANIFEST || '',
      POCKETLAB_DOCS_RUN_SCRATCH: pocketLabDocsTempDir,
      POCKETLAB_DOCS_RUN_TMPDIR: pocketLabDocsProcessTempDir,
      POCKETLAB_DOCS_RUN_EVIDENCE: pocketLabDocsEvidenceRoot,
      POCKETLAB_DOCS_RUN_REPORTS: pocketLabDocsReportRoot,
      POCKETLAB_DOCS_RUN_DIAGNOSTICS: pocketLabDocsDiagnosticsRoot,
      POCKETLAB_DOCS_PYTHON: python,
      TMPDIR: pocketLabDocsProcessTempDir,
      TMP: pocketLabDocsProcessTempDir,
      TEMP: pocketLabDocsProcessTempDir,
    },
  },
});
