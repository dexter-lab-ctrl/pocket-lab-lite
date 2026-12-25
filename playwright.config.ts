import { defineConfig, devices } from '@playwright/test';
import { resolveLiteBrowser } from './scripts/dev/lite/resolve-browser.mjs';

const mode = process.env.LITE_E2E_MODE || 'mocked';
const live = mode === 'live';
const browserBridge = String(process.env.POCKETLAB_HARNESS_BROWSER_BRIDGE || '').trim();
const browserBridgeEnabled = process.env.LITE_QUALIFICATION_BROWSER_BRIDGE === '1';
if (browserBridgeEnabled !== Boolean(browserBridge) || (browserBridge && !live)) {
  throw new Error('Synthetic browser bridge requires LITE_E2E_MODE=live and an explicit LITE_QUALIFICATION_BROWSER_BRIDGE=1.');
}
const browser = resolveLiteBrowser();
const performanceLane = process.env.VITE_POCKETLAB_PERF_TEST === '1';
// Headless/WSL Chromium can otherwise clamp requestAnimationFrame to a
// background or 30 Hz cadence. These flags keep the qualification sample
// focused on application work rather than host display scheduling.
const performanceLaunchArgs = performanceLane
  ? [
      '--disable-background-timer-throttling',
      '--disable-renderer-backgrounding',
      '--disable-backgrounding-occluded-windows',
      '--disable-frame-rate-limit',
      '--disable-gpu-vsync',
    ]
  : [];
const launchOptions = browser.executable_path || performanceLaunchArgs.length
  ? {
      ...(browser.executable_path ? { executablePath: browser.executable_path } : {}),
      ...(performanceLaunchArgs.length ? { args: performanceLaunchArgs } : {}),
    }
  : undefined;
const baseURL = live
  ? (process.env.LITE_BASE_URL || 'http://127.0.0.1:8443')
  : (process.env.LITE_FRONTEND_URL || 'http://127.0.0.1:5173');

const commonUse = {
  baseURL,
  launchOptions,
  trace: 'retain-on-failure' as const,
  screenshot: 'only-on-failure' as const,
  // Video encoding competes with Chromium's renderer and can create false
  // frame/long-animation failures in the performance qualification lane.
  // Traces and failure screenshots remain enabled for diagnostics.
  video: performanceLane || (browser.wsl && process.env.POCKETLAB_PLAYWRIGHT_VIDEO !== '1')
    ? ('off' as const)
    : ('retain-on-failure' as const),
  serviceWorkers: live ? ('allow' as const) : ('allow' as const),
  ...(browserBridge ? { extraHTTPHeaders: { 'X-Pocket-Lab-Qualification-Bridge': browserBridge } } : {}),
};

const mockedHar = (project: string) => ({
  path: `.pocketlab-dev/raw-har/${project}.har`,
  content: 'omit' as const,
  mode: 'minimal' as const,
  urlFilter: '**/api/lite/**',
});

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 45_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 2 : 0,
  // Frame and Long Animation Frame samples are renderer measurements. Keep
  // the performance lane single-worker even on CI so another browser worker
  // cannot contend for the same runner and create false target misses.
  workers: process.env.VITE_POCKETLAB_PERF_TEST === '1' ? 1 : process.env.CI ? 2 : 1,
  outputDir: '.pocketlab-dev/test-results',
  globalSetup: './tests/e2e/global-setup.ts',
  reporter: [
    ['list'],
    ['html', { outputFolder: '.pocketlab-dev/playwright-report', open: 'never' }],
    ['json', { outputFile: '.pocketlab-dev/validation/playwright-results.json' }],
    ['junit', { outputFile: '.pocketlab-dev/validation/playwright-junit.xml' }],
  ],
  // Keep exact commit provenance in reports, but do not embed the full PR diff
  // in generated evidence. The diff can contain benign source identifiers that
  // look like secret-bearing headers to the repository redaction gate.
  captureGitInfo: { commit: true, diff: false },
  metadata: {
    pocketlab_lite_mode: mode,
    browser_name: browser.browser,
    browser_executable: browser.executable_path || 'playwright-managed',
    browser_version: browser.version,
    browser_launch_mode: browser.launch_mode,
  },
  use: commonUse,
  projects: [
    {
      name: 'mocked-desktop',
      testMatch: /lite-(mocked|trusted-lifecycle|system-health(?:-visual)?|devices-(?:manage-hardening|theme-density-hardening|native-workspace-qualification)|azure-horizon(?:-(?:devices(?:-(?:operations|visual|performance))?|rules(?:-(?:visual|performance))?|identity(?:-(?:visual|performance))?|recovery(?:-(?:visual|performance))?|safety(?:-(?:unification|visual|performance))?|visual|performance|apps(?:-(?:visual|performance))?))?|safety-native-geometry|safety-azure-visual-hardening|native-dock-and-haptics|access-native(?:-(?:visual|performance))?|access-azure-hardening|home-command(?:-(?:visual|performance))?|home-premium-refinement|home-panel-(?:premium(?:-(?:visual|performance))?|snap)|home-panel-flow-(?:scroll|visual-candidates)|ux-maturity|accessibility(?:-states)?|content-stress|p4-regression|p4-visual-contract|phase9-qualification|rules-native-center-qualification|rules-activation-progress|rules-premium-(?:refinement|visual|performance)|recovery-native-center|recovery-premium-(?:refinement|visual|performance)|photo-backup|apps-premium-refinement|apps-native-library|apps-azure-premium-polish(?:-(?:visual|performance))?|apps-azure-final-polish(?:-(?:visual|performance))?|apps-theme-density-(?:parity|visual)|identity-premium(?:-(?:refinement|visual))?|visual(?:-(?:devices|states|overlays))?|parity|performance)\.spec\.ts/,
      use: {
        ...devices['Desktop Chrome'],
        ...commonUse,
        ...(performanceLane ? {} : { recordHar: mockedHar('mocked-desktop') }),
      },
    },
    {
      name: 'mocked-mobile',
      testMatch: /lite-(mocked|trusted-lifecycle|system-health(?:-visual)?|devices-(?:manage-hardening|theme-density-hardening|native-workspace-qualification)|azure-horizon(?:-(?:devices(?:-(?:operations|visual|performance))?|rules(?:-(?:visual|performance))?|identity(?:-(?:visual|performance))?|recovery(?:-(?:visual|performance))?|safety(?:-(?:unification|visual|performance))?|visual|performance|apps(?:-(?:visual|performance))?))?|safety-native-geometry|safety-azure-visual-hardening|native-dock-and-haptics|access-native(?:-(?:visual|performance))?|access-azure-hardening|home-command(?:-(?:visual|performance))?|home-premium-refinement|home-panel-(?:premium(?:-(?:visual|performance))?|snap)|home-panel-flow-(?:scroll|visual-candidates)|ux-maturity|accessibility(?:-states)?|content-stress|p4-regression|p4-visual-contract|phase9-qualification|rules-native-center-qualification|rules-activation-progress|rules-premium-(?:refinement|visual|performance)|recovery-native-center|recovery-premium-(?:refinement|visual|performance)|photo-backup|apps-premium-refinement|apps-native-library|apps-azure-premium-polish(?:-(?:visual|performance))?|apps-azure-final-polish(?:-(?:visual|performance))?|apps-theme-density-(?:parity|visual)|identity-premium(?:-(?:refinement|visual))?|visual(?:-(?:devices|states|overlays))?|parity|performance)\.spec\.ts/,
      use: {
        ...devices['Pixel 7'],
        ...commonUse,
        ...(performanceLane ? {} : { recordHar: mockedHar('mocked-mobile') }),
      },
    },
    {
      name: 'live-desktop',
      testMatch: /lite-(?:live|performance-live)\.spec\.ts/,
      use: { ...devices['Desktop Chrome'], ...commonUse },
    },
    {
      name: 'live-mobile',
      testMatch: /lite-(?:live|performance-live)\.spec\.ts/,
      use: { ...devices['Pixel 7'], ...commonUse },
    },
  ],
  webServer: live || process.env.POCKETLAB_SKIP_WEB_SERVER
    ? undefined
    : {
        command: 'npm run dev:mock -- --host 127.0.0.1',
        url: baseURL,
        reuseExistingServer: !process.env.CI,
        timeout: 120_000,
        env: { ...process.env, VITE_POCKETLAB_MOCKS: '1' },
      },
});
