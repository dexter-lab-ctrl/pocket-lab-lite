import { defineConfig } from '@playwright/test';
import { existsSync, lstatSync, readFileSync, realpathSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import base from './playwright.config';

const run = process.env.POCKETLAB_MANAGED_BROWSER_RUN_ID || '';
const repo = dirname(fileURLToPath(import.meta.url));
if (!/^[a-f0-9]{32}$/.test(run) || process.env.LITE_E2E_MODE !== 'mocked'
    || process.env.LITE_FRONTEND_URL !== 'http://127.0.0.1:5173'
    || process.env.POCKETLAB_HARNESS_BROWSER_BRIDGE
    || process.env.LITE_QUALIFICATION_BROWSER_BRIDGE) {
  throw new Error('Managed browser run requires the dedicated mocked launcher.');
}
const owned = resolve(repo, '.pocketlab-dev/browser-runs', run);
const marker = resolve(owned, 'owner.json');
const info = lstatSync(marker);
if (realpathSync(owned) !== owned || !info.isFile() || info.size > 16384
    || (lstatSync(owned).mode & 0o077) !== 0 || existsSync(resolve(owned, 'terminal.json'))) {
  throw new Error('Managed browser ownership is unavailable.');
}
const owner = JSON.parse(readFileSync(marker, 'utf8'));
if (owner.schema_version !== 'pocketlab-lite.managed-browser-run/v1'
    || owner.record_type !== 'owner' || owner.run_id !== run
    || owner.producer_id !== 'browser-tests' || owner.execution_authorization !== false) {
  throw new Error('Managed browser ownership is invalid.');
}

// The marker is producer provenance only, not lifecycle execution authority.
// Direct Playwright and its existing report consumers are unchanged.
export default defineConfig({
  ...base,
  projects: (base.projects || []).filter(project => project.name?.startsWith('mocked-'))
    .map(project => ({ ...project, use: { ...project.use, recordHar: undefined } })),
  outputDir: resolve(owned, 'reports/test-results'),
  globalSetup: './tests/e2e/managed-global-setup.ts',
  reporter: [
    ['list'],
    // The managed P4 contract consumes only the bounded sanitized projection.
    // Keep the full HTML/JSON/JUnit reporter set in the ordinary Playwright
    // configuration; writing those duplicate reports here needlessly consumes
    // the reviewed completion-summary budget and is not qualification evidence.
    ['./scripts/dev/lite/p4-playwright-report.ts', { outputFile: resolve(owned, 'reports/p4-projection.json'),
      producer: 'browser-tests', runId: run, projects: ['mocked-desktop', 'mocked-mobile'] }],
  ],
  webServer: {
    command: 'npm run dev:mock -- --host 127.0.0.1',
    url: 'http://127.0.0.1:5173',
    reuseExistingServer: false,
    timeout: 120_000,
    env: { ...process.env, VITE_POCKETLAB_MOCKS: '1' },
  },
});
