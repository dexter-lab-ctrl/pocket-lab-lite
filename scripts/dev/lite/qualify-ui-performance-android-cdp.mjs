import { chromium } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { mkdir, rm, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import {
  LITE_PERFORMANCE_INTERACTIONS,
  LITE_PERFORMANCE_SCHEMA_VERSION,
  sanitizeLitePerformanceName,
  summarizeLiteFrames,
} from '../../../src/performance/litePerformanceBudget.js';
import {
  LITE_SYSTEM_HEALTH_PERFORMANCE_MATRIX,
  LITE_UI_PERFORMANCE_MATRIX,
} from '../../../src/performance/litePerformanceMatrix.js';

const cdpUrl = String(process.env.LITE_ANDROID_CDP_URL || '').trim();
const baseUrl = String(process.env.LITE_BASE_URL || '').trim();
const browserBridge = String(process.env.POCKETLAB_HARNESS_BROWSER_BRIDGE || '').trim();
const browserBridgeEnabled = process.env.LITE_QUALIFICATION_BROWSER_BRIDGE === '1';
const qualificationScope = String(process.env.LITE_ANDROID_QUALIFICATION_SCOPE || 'all').trim().toLowerCase();
const outputDir = resolve('.pocketlab-dev/performance');
const homeOnly = qualificationScope === 'home';
const recoveryOnly = qualificationScope === 'recovery';
const systemHealthOnly = qualificationScope === 'system-health';
const screens = recoveryOnly ? ['recovery'] : homeOnly ? ['home'] : ['home', 'catalog', 'devices', 'security', 'identity', 'rules', 'recovery'];
const MINIMUM_FRAME_COUNT = 20;
const MINIMUM_SAMPLER_INTERVAL_COUNT = MINIMUM_FRAME_COUNT + 3;
const MAX_MINIMUM_FRAME_EXTENSION_MS = 2_000;
const MAX_SURFACE_RELOAD_ATTEMPTS = 5;

function fail(message) {
  console.error(`[ui-performance-android] ${message}`);
  process.exit(1);
}

if (browserBridgeEnabled !== Boolean(browserBridge)) {
  fail('Synthetic Android browser qualification requires an explicit browser bridge and LITE_QUALIFICATION_BROWSER_BRIDGE=1.');
}
if (!['all', 'home', 'recovery', 'system-health'].includes(qualificationScope)) {
  fail('LITE_ANDROID_QUALIFICATION_SCOPE must be all, home, recovery or system-health.');
}

function sourceCommit() {
  const configured = String(process.env.LITE_PERF_SOURCE_COMMIT || process.env.GITHUB_SHA || '').trim();
  if (/^[0-9a-f]{40}$/.test(configured)) return configured;
  try {
    const value = execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
    if (/^[0-9a-f]{40}$/.test(value) && !/^0+$/.test(value)) return value;
  } catch {
    // Fall through to fail closed.
  }
  fail('UI performance evidence requires an exact 40-character source commit.');
}

function validateEndpoint(value, label) {
  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    fail(`${label} must be a valid URL`);
  }
  if (!['http:', 'https:'].includes(parsed.protocol)) fail(`${label} must use http:// or https://`);
  if (parsed.username || parsed.password) fail(`${label} must not include credentials`);
  return parsed;
}

function matrixEvidence(screen, interaction, nestedSurface) {
  const matrix = screen === 'system-health'
    ? LITE_SYSTEM_HEALTH_PERFORMANCE_MATRIX
    : LITE_UI_PERFORMANCE_MATRIX;
  const entry = matrix.find((item) => (
    item.screen === screen
    && item.interaction === interaction
    && item.nestedSurface === nestedSurface
  ));
  if (!entry) fail(`No source-owned UI performance matrix entry for ${screen} / ${nestedSurface} / ${interaction}.`);
  return entry.evidenceId;
}

validateEndpoint(cdpUrl, 'LITE_ANDROID_CDP_URL');
const base = validateEndpoint(baseUrl, 'LITE_BASE_URL');
const commit = sourceCommit();

await rm(outputDir, { recursive: true, force: true });
await mkdir(outputDir, { recursive: true });
const homeScreenshotDir = resolve(outputDir, 'physical-home-screenshots-' + commit);
const homeScreenshotFiles = [];
if (homeOnly) await mkdir(homeScreenshotDir, { recursive: true });

const browser = await chromium.connectOverCDP(cdpUrl);
const androidChromeVersion = String(browser.version() || '').trim();
if (!androidChromeVersion) fail('Android Chrome did not expose a browser version over CDP.');
const contexts = browser.contexts();
if (!contexts.length) fail('Android Chrome did not expose a browser context over CDP.');
const context = contexts[0];
if (browserBridge) {
  await context.setExtraHTTPHeaders({
    'X-Pocket-Lab-Qualification-Bridge': browserBridge,
  });
}

// Android Chrome can expose several CDP targets while only one is the
// foreground renderer.  A target created with context.newPage() may report
// visible/focused DOM state while receiving no requestAnimationFrame ticks.
// Prefer an already-rendering target and use a bounded RAF probe so physical
// evidence is collected from the actual Android renderer rather than a
// background CDP target.
async function receivesAnimationFrames(candidatePage) {
  const frames = await candidatePage.evaluate(() => new Promise((resolve) => {
    let count = 0;
    const timeout = setTimeout(() => resolve(count), 350);
    const tick = () => {
      count += 1;
      if (count >= 2) {
        clearTimeout(timeout);
        resolve(count);
        return;
      }
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  })).catch(() => 0);
  return Number(frames) >= 2;
}

const candidateOrigin = new URL(base.origin);
// Chrome can retain many old candidate tabs across qualification runs.  A
// background target may still answer DOM/CDP requests while delivering no
// requestAnimationFrame callbacks after navigation.  Android Chrome is more
// reliable when the tab opened through the ADB reverse is reused: a new
// Target.createTarget page can remain backgrounded even after bringToFront().
// Keep the most recently exposed candidate tab as the foreground candidate,
// close only older candidate duplicates, and create a tab only when the
// browser exposes no candidate target at all.  Unrelated browser tabs remain
// untouched.
const existingCandidatePages = context.pages().filter((candidatePage) => candidatePage.url().startsWith(candidateOrigin.origin));
let page = existingCandidatePages[existingCandidatePages.length - 1] || await context.newPage();
const candidatePages = [...new Set([...existingCandidatePages, page])];

async function activateCandidatePage(candidatePage = page) {
  // Playwright's bringToFront can resolve while Android Chrome keeps the
  // target backgrounded after a cross-document navigation.  The CDP command
  // is the renderer-level activation request; keep the Playwright call too
  // for browsers that do not expose Page.bringToFront on the Android target.
  await candidatePage.bringToFront().catch(() => {});
  try {
    const session = await context.newCDPSession(candidatePage);
    await session.send('Page.bringToFront');
    await session.detach().catch(() => {});
  } catch {
    // The Playwright activation above remains the portable fallback.
  }
}

await activateCandidatePage();

// A previous candidate service worker can surface the normal app-update
// notice while the qualifier is clearing that worker and its caches. It is
// unrelated to the UI interaction under measurement and can intercept a
// navigation click. Hide only this incidental notice in the qualification
// browser context; production rendering and update behavior are unchanged.
await page.addInitScript(() => {
  const style = document.createElement('style');
  style.textContent = '[data-lite-sw-update-ready="true"] { display: none !important; }';
  (document.head || document.documentElement)?.appendChild(style);
});

// Physical qualification must prove that Android loaded a fresh candidate
// built from this exact checkout.  The manifest is served by the loopback
// candidate server, never by the installed Server Phone PWA, and contains no
// authority or credential material.
//
// Android Chrome may already have a service worker for this loopback origin
// from an earlier candidate run.  Clear that origin before reading the
// manifest; otherwise a service worker can return an app-shell fallback for
// the manifest URL and make response-header evidence appear truthful while
// the rendered document is stale.
await page.goto(new URL('/?pocketlab_qualification_bootstrap=1', candidateOrigin).toString(), {
  waitUntil: 'domcontentloaded',
  timeout: 30_000,
});
await page.waitForTimeout(250);

// A navigation replaces the document and releases its screen wake lock. The
// candidate manifest/page proof below intentionally performs several
// cross-document navigations, so reacquire the bounded lock after every
// navigation that can precede frame collection.
async function acquireScreenWakeLock() {
  return page.evaluate(async () => {
    const existing = window.__POCKETLAB_ANDROID_WAKE_LOCK__;
    if (existing && !existing.released) return { supported: true, acquired: true };
    if (!navigator.wakeLock?.request) return { supported: false, acquired: false };
    try {
      const lock = await navigator.wakeLock.request('screen');
      window.__POCKETLAB_ANDROID_WAKE_LOCK__ = lock;
      // A disconnected qualifier must not leave the consumer phone awake
      // forever. Normal completion also releases this when the page closes.
      window.setTimeout(() => lock.release().catch(() => {}), 300_000);
      return { supported: true, acquired: !lock.released };
    } catch {
      return { supported: true, acquired: false };
    }
  });
}

async function requireScreenWakeLock() {
  const wakeLock = await acquireScreenWakeLock();
  if (!wakeLock.acquired) {
    fail('Android screen wake lock could not be acquired; physical frame evidence would be throttled.');
  }
}

// Acquire the renderer wake lock immediately after the first candidate
// navigation. It is reacquired after the manifest/page proof and each bounded
// retry below because those navigations replace the document.
await requireScreenWakeLock();

await page.evaluate(async () => {
  const registrations = await navigator.serviceWorker?.getRegistrations?.() || [];
  await Promise.all(registrations.map((registration) => registration.unregister()));
  if ('caches' in window) {
    const cacheNames = await caches.keys();
    await Promise.all(cacheNames.map((cacheName) => caches.delete(cacheName)));
  }
});
const candidateManifestUrl = new URL('/__pocketlab_qualification__/candidate.json', base).toString();
const candidateManifestResponse = await page.goto(candidateManifestUrl, { waitUntil: 'domcontentloaded' });
if (!candidateManifestResponse || !candidateManifestResponse.ok()) {
  fail('The Android base URL did not expose the required exact-SHA candidate manifest.');
}
let candidateManifest;
try {
  candidateManifest = JSON.parse(await page.locator('body').innerText());
} catch {
  fail('The Android candidate manifest was not valid JSON.');
}
const candidateManifestVerified = candidateManifest?.source_commit === commit && candidateManifest?.sanitized === true;
if (!candidateManifestVerified) {
  fail('The Android candidate manifest source SHA does not match the requested exact commit.');
}
const candidateManifestResponseHeaderVerified = candidateManifestResponse.headers()['x-pocket-lab-candidate-sha'] === commit;
if (!candidateManifestResponseHeaderVerified) {
  fail('The Android candidate response header did not prove the requested exact commit.');
}
const identityScreen = recoveryOnly ? 'recovery' : 'home';
const candidatePageResponse = await page.goto(new URL(`/?screen=${identityScreen}`, base).toString(), { waitUntil: 'domcontentloaded' });
if (!candidatePageResponse || !candidatePageResponse.ok()) {
  fail('The Android candidate page did not load.');
}
let candidatePageResponseHeaderVerified = candidatePageResponse.headers()['x-pocket-lab-candidate-sha'] === commit;
if (!candidatePageResponseHeaderVerified) {
  fail('The Android rendered page response header did not prove the requested exact commit.');
}
const candidateMeta = await page.locator('meta[name="pocketlab-candidate-sha"]').getAttribute('content').catch(() => null);
let candidatePageMetaVerified = candidateMeta === commit;
if (!candidatePageMetaVerified) {
  fail('The Android rendered page did not expose the requested exact candidate SHA.');
}

async function proveCandidatePage(candidatePage) {
  const proof = await candidatePage.evaluate(async (screen) => {
    const response = await fetch(`/?screen=${screen}&pocketlab_qualification_sha_probe=1`, {
      cache: 'no-store',
      credentials: 'same-origin',
    });
    return {
      ok: response.ok,
      responseHeader: response.headers.get('x-pocket-lab-candidate-sha'),
      meta: document.querySelector('meta[name="pocketlab-candidate-sha"]')?.getAttribute('content') || null,
    };
  }, identityScreen).catch(() => null);
  if (!proof?.ok) {
    fail('The Android foreground candidate page did not expose a readable candidate response.');
  }
  candidatePageResponseHeaderVerified = proof.responseHeader === commit;
  if (!candidatePageResponseHeaderVerified) {
    fail('The Android foreground candidate page response header did not prove the requested exact commit.');
  }
  candidatePageMetaVerified = proof.meta === commit;
  if (!candidatePageMetaVerified) {
    fail('The Android foreground candidate page did not expose the requested exact candidate SHA.');
  }
  await requireScreenWakeLock();
}

let foregroundFramesReady = false;
const foregroundCandidates = [page, ...candidatePages.filter((candidatePage) => candidatePage !== page)];
for (const candidatePage of foregroundCandidates) {
  page = candidatePage;
  await activateCandidatePage(candidatePage);
  await proveCandidatePage(candidatePage);
  foregroundFramesReady = await receivesAnimationFrames(candidatePage);
  for (let attempt = 0; !foregroundFramesReady && attempt < 2; attempt += 1) {
    await activateCandidatePage(candidatePage);
    await candidatePage.reload({ waitUntil: 'domcontentloaded', timeout: 30_000 }).catch(() => {});
    await requireScreenWakeLock();
    await activateCandidatePage(candidatePage);
    foregroundFramesReady = await receivesAnimationFrames(candidatePage);
  }
  if (foregroundFramesReady) break;
}
if (!foregroundFramesReady) {
  fail('Android candidate target did not deliver foreground animation frames after bounded retries.');
}

await Promise.all(candidatePages.filter((candidatePage) => candidatePage !== page).map((candidatePage) => candidatePage.close().catch(() => {})));

await page.addInitScript(() => {
  let active = null;
  window.__POCKETLAB_ANDROID_FRAME_SAMPLER__ = {
    start(name) {
      if (active?.raf) cancelAnimationFrame(active.raf);
      active?.observers?.forEach((observer) => observer.disconnect());
      const sample = {
        name: String(name || 'interaction').slice(0, 96),
        previous: null,
        intervals: [],
        longTasks: [],
        longAnimationFrames: [],
        eventDurations: [],
        observers: [],
        raf: null,
      };
      active = sample;
      const frame = (timestamp) => {
        if (active !== sample) return;
        if (sample.previous !== null) sample.intervals.push(timestamp - sample.previous);
        sample.previous = timestamp;
        sample.raf = requestAnimationFrame(frame);
      };
      sample.raf = requestAnimationFrame(frame);

      if ('PerformanceObserver' in window) {
        try {
          const longTaskObserver = new PerformanceObserver((list) => {
            list.getEntries().forEach((entry) => sample.longTasks.push(Number(entry.duration) || 0));
          });
          longTaskObserver.observe({ entryTypes: ['longtask'] });
          sample.observers.push(longTaskObserver);
        } catch {}
        try {
          const loafObserver = new PerformanceObserver((list) => {
            list.getEntries().forEach((entry) => sample.longAnimationFrames.push(Number(entry.duration) || 0));
          });
          loafObserver.observe({ type: 'long-animation-frame', buffered: false });
          sample.observers.push(loafObserver);
        } catch {}
        try {
          const eventObserver = new PerformanceObserver((list) => {
            list.getEntries().forEach((entry) => sample.eventDurations.push(Number(entry.duration) || 0));
          });
          eventObserver.observe({ type: 'event', buffered: false, durationThreshold: 16 });
          sample.observers.push(eventObserver);
        } catch {}
      }
    },
    stop() {
      if (!active) return null;
      const sample = active;
      active = null;
      if (sample.raf) cancelAnimationFrame(sample.raf);
      sample.observers.forEach((observer) => observer.disconnect());
      return {
        interaction: sample.name,
        intervals: sample.intervals.slice(0, 600),
        longTasks: sample.longTasks.slice(0, 120),
        longAnimationFrames: sample.longAnimationFrames.slice(0, 120),
        eventDurations: sample.eventDurations.slice(0, 120),
      };
    },
    count() {
      return active?.intervals?.length || 0;
    },
  };
});

let failures = 0;
let targetMisses = 0;
let evidenceCount = 0;
const exercisedInteractions = new Set();
const unavailableSurfaces = [];
const recoveryInteractionResults = [];
const recoveryMutationRequests = [];

page.on('request', (request) => {
  const method = request.method();
  let pathname = '';
  try { pathname = new URL(request.url()).pathname; } catch {}
  if (method !== 'GET' && pathname.startsWith('/api/lite/recovery/')) {
    recoveryMutationRequests.push({ method, pathname });
  }
});

function recoveryReason(error, fallback = 'surface_not_available') {
  const value = String(error?.message || error || fallback)
    .replace(/\s+/g, ' ')
    .replace(/https?:\/\/[^ ]+/gi, '[redacted-url]')
    .slice(0, 180)
    .trim();
  return value || fallback;
}

function markRecoveryInteraction(id, surface, status = 'COMPLETED', reason = '') {
  if (!recoveryOnly) return;
  recoveryInteractionResults.push({
    id,
    surface,
    status,
    ...(reason ? { reason: recoveryReason(reason) } : {}),
  });
}

async function recordRecoveryInteraction(id, surface, action) {
  if (!recoveryOnly) return;
  try {
    const result = await action();
    if (result && typeof result === 'object' && result.status) {
      markRecoveryInteraction(id, surface, result.status, result.reason);
      return;
    }
    markRecoveryInteraction(id, surface);
  } catch (error) {
    markRecoveryInteraction(id, surface, 'NOT_EXERCISED', error);
  }
}

async function firstVisible(locator, label) {
  const count = await locator.count();
  for (let index = 0; index < count; index += 1) {
    const candidate = locator.nth(index);
    if (await candidate.isVisible().catch(() => false)) return candidate;
  }
  fail(`Could not find visible ${label}.`);
}

async function firstVisibleOrNull(locator) {
  const count = await locator.count().catch(() => 0);
  for (let index = 0; index < count; index += 1) {
    const candidate = locator.nth(index);
    if (await candidate.isVisible().catch(() => false)) return candidate;
  }
  return null;
}

async function waitForVisibleWithReload(locator, label, screenId) {
  let lastError = null;
  for (let attempt = 0; attempt < MAX_SURFACE_RELOAD_ATTEMPTS; attempt += 1) {
    try {
      await locator.first().waitFor({ state: 'visible', timeout: 8_000 });
      return;
    } catch (error) {
      lastError = error;
      if (attempt === MAX_SURFACE_RELOAD_ATTEMPTS - 1) break;
      const retryUrl = new URL(base.href);
      retryUrl.searchParams.set('screen', screenId);
      retryUrl.searchParams.set('pocketlab_qualification_retry', String(attempt + 1));
      await page.goto(retryUrl.href, { waitUntil: 'domcontentloaded', timeout: 30_000 });
      await requireScreenWakeLock();
      await page.locator(`[data-lite-screen-id="${screenId}"]`).waitFor({ state: 'visible', timeout: 20_000 });
      await page.waitForTimeout(1_200);
      await removeQualificationUpdateNotice();
    }
  }
  fail(`Could not find visible ${label} after bounded screen reload retries: ${lastError?.message || 'unknown error'}`);
}

async function settleOrResetRefreshIndicator() {
  const indicator = page.locator('.lite-refresh-progress-ring');
  try {
    await indicator.waitFor({ state: 'hidden', timeout: 7_000 });
    return;
  } catch {
    // The read-only refresh request may outlive its visual progress indicator on a
    // slow qualification runtime. The interaction sample is already closed;
    // reset the page only between measurements so the next interaction starts
    // from a truthful clean Home state rather than failing the whole matrix.
    console.warn('[ui-performance-android] refresh progress indicator did not settle within 7s; resetting Home between measurements.');
  }
  await page.goto(new URL('?screen=home&pocketlab_qualification_refresh_reset=1', base).toString(), {
    waitUntil: 'domcontentloaded',
    timeout: 30_000,
  });
  await requireScreenWakeLock();
  await page.locator('[data-lite-screen-id="home"]').waitFor({ state: 'visible', timeout: 20_000 });
  await page.waitForTimeout(800);
  await removeQualificationUpdateNotice();
}

async function removeQualificationUpdateNotice() {
  await page.locator('[data-lite-sw-update-ready="true"]').evaluateAll((nodes) => {
    nodes.forEach((node) => node.remove());
  }).catch(() => {});
}

async function captureRecoveryScreenshot(name, target = page) {
  const safeName = sanitizeLitePerformanceName(name);
  const filePath = resolve(outputDir, `android-recovery-${safeName}.png`);
  await target.screenshot({ path: filePath, animations: 'disabled' });
  console.log(`[ui-performance-android] screenshot ${safeName}: ${filePath}`);
}

async function captureHomeScreenshot(name, target = page) {
  if (!homeOnly) return;
  const safeName = sanitizeLitePerformanceName(name);
  const filePath = resolve(homeScreenshotDir, safeName + '.png');
  await target.screenshot({ path: filePath, animations: 'disabled' });
  homeScreenshotFiles.push({ name: safeName, path: filePath });
  console.log('[ui-performance-android] Home screenshot ' + safeName + ': ' + filePath);
}

async function gotoScreen(screenId) {
  const target = new URL(base.href);
  target.searchParams.set('screen', screenId);
  await page.goto(target.href, { waitUntil: 'domcontentloaded', timeout: 30_000 });
  await requireScreenWakeLock();
  await page.locator(`[data-lite-screen-id="${screenId}"]`).waitFor({ state: 'visible', timeout: 20_000 });
  await page.evaluate(async () => {
    if ('fonts' in document) await document.fonts.ready;
  });
  await page.waitForTimeout(500);
  await removeQualificationUpdateNotice();
}

async function exerciseScroll(duration = 900) {
  await page.evaluate(async (scrollDuration) => {
    const root = document.scrollingElement || document.documentElement;
    const startTop = root.scrollTop;
    const maxScroll = Math.max(0, root.scrollHeight - window.innerHeight);
    const distance = Math.min(maxScroll, Math.max(220, Math.round(window.innerHeight * 0.55)));
    await new Promise((resolve) => {
      const startedAt = performance.now();
      const step = (now) => {
        const phase = Math.min(1, (now - startedAt) / scrollDuration);
        const wave = (1 - Math.cos(phase * Math.PI * 2)) / 2;
        if (distance > 0) root.scrollTop = Math.min(maxScroll, startTop + (distance * wave));
        if (phase < 1) requestAnimationFrame(step);
        else {
          root.scrollTop = startTop;
          resolve();
        }
      };
      requestAnimationFrame(step);
    });
  }, duration);
}

const HOME_MOBILE_SNAP_RATIOS = Object.freeze({ compact: 0.35, medium: 0.72, expanded: 0.94 });

async function assertHomeMobileSnap(dialog, panel, state) {
  const actualState = await dialog.getAttribute('data-lite-sheet-snap');
  if (actualState !== state) {
    fail(`Android Home ${panel} snap state was ${actualState || 'missing'}, expected ${state}.`);
  }
  const geometry = await dialog.evaluate((node, ratio) => {
    const viewport = Math.max(128, window.visualViewport?.height || window.innerHeight);
    const expected = Math.min(Math.max(128, viewport * ratio), Math.max(128, viewport - 20));
    return { actual: node.getBoundingClientRect().height, expected, viewport };
  }, HOME_MOBILE_SNAP_RATIOS[state]);
  if (Math.abs(geometry.actual - geometry.expected) > 4) {
    fail(`Android Home ${panel} ${state} snap height was ${Math.round(geometry.actual)}px; expected about ${Math.round(geometry.expected)}px at ${Math.round(geometry.viewport)}px viewport.`);
  }
}

async function exerciseHomeMobileSnap(dialog, panel) {
  const mobileViewport = await page.evaluate(() => window.matchMedia('(max-width: 700px)').matches);
  if (!mobileViewport) {
    fail(`Android Home ${panel} snap qualification requires the physical browser in a portrait mobile viewport.`);
  }
  const screenshotPrefix = 'home-' + sanitizeLitePerformanceName(panel);
  await assertHomeMobileSnap(dialog, panel, 'medium');
  await captureHomeScreenshot(screenshotPrefix + '-medium', dialog);
  await dialog.getByRole('button', { name: 'Compact', exact: true }).click();
  await assertHomeMobileSnap(dialog, panel, 'compact');
  await captureHomeScreenshot(screenshotPrefix + '-compact', dialog);
  await dialog.getByRole('button', { name: 'Expand', exact: true }).click();
  await assertHomeMobileSnap(dialog, panel, 'medium');
  await dialog.getByRole('button', { name: 'Expand', exact: true }).click();
  await assertHomeMobileSnap(dialog, panel, 'expanded');
  await captureHomeScreenshot(screenshotPrefix + '-expanded', dialog);

  const grip = dialog.getByRole('button', { name: /Resize sheet, currently/ });
  await grip.focus();
  await page.keyboard.press('Home');
  await assertHomeMobileSnap(dialog, panel, 'compact');
  await page.keyboard.press('End');
  await assertHomeMobileSnap(dialog, panel, 'expanded');
  await page.keyboard.press('PageDown');
  await assertHomeMobileSnap(dialog, panel, 'medium');
  console.log(`[ui-performance-android] Home ${panel} three-point snap states and keyboard resizing verified`);
}

async function measurePhase4Interaction({
  interaction,
  scope,
  surface,
  action,
  evidenceId = null,
  qualificationInteractionId = null,
  settleMs = 180,
}) {
  if (!LITE_PERFORMANCE_INTERACTIONS.includes(interaction)) {
    fail(`Unknown Phase 4 interaction id: ${interaction}`);
  }

  const evidenceInteraction = sanitizeLitePerformanceName(`android-cdp:${scope}:${interaction}`);
  await removeQualificationUpdateNotice();
  await page.evaluate((name) => window.__POCKETLAB_ANDROID_FRAME_SAMPLER__?.start(name), evidenceInteraction);
  await action();
  if (settleMs > 0) await page.waitForTimeout(settleMs);

  // Keep collection truthful on a slower physical renderer without changing
  // any frame target or hard-gate threshold. The renderer may deliver fewer
  // than 20 RAF intervals during a short interaction window even though it is
  // still producing measurable frames; extend collection for at most two
  // seconds before the existing fail-closed minimum-frame check.
  const extensionDeadline = Date.now() + MAX_MINIMUM_FRAME_EXTENSION_MS;
  while (Date.now() < extensionDeadline) {
    const frameCount = await page.evaluate(
      () => window.__POCKETLAB_ANDROID_FRAME_SAMPLER__?.count?.() || 0,
    ).catch(() => 0);
    if (frameCount >= MINIMUM_SAMPLER_INTERVAL_COUNT) break;
    await page.waitForTimeout(50);
  }

  const raw = await page.evaluate(() => window.__POCKETLAB_ANDROID_FRAME_SAMPLER__?.stop?.() || null);
  if (!raw) fail(`frame sampler returned no evidence for ${interaction} (${scope})`);

  const summary = summarizeLiteFrames(raw.intervals || [], {
    longTasks: raw.longTasks || [],
    longAnimationFrames: raw.longAnimationFrames || [],
    eventDurations: raw.eventDurations || [],
    warmupFrames: 3,
  });

  if (summary.frame_count < MINIMUM_FRAME_COUNT) {
    fail(`${interaction} (${scope}) produced only ${summary.frame_count} measured frames; at least ${MINIMUM_FRAME_COUNT} are required.`);
  }

  // CDP may attach to an existing tab without Playwright viewport emulation.
  // Observe only after sampling. Missing dimensions leave attribution inconclusive.
  const viewport = page.viewportSize() || await page.evaluate(() => ({
    width: window.innerWidth, height: window.innerHeight,
  })).catch(() => null);
  const report = {
    schema_version: LITE_PERFORMANCE_SCHEMA_VERSION,
    interaction: evidenceInteraction,
    performance_evidence_id: evidenceId ? sanitizeLitePerformanceName(evidenceId) : null,
    phase4_interaction: interaction,
    interaction_scope: scope,
    interaction_surface: surface,
    qualification_interaction_id: qualificationInteractionId,
    mode: 'live',
    qualification_surface: 'android-cdp',
    browser_project: 'android-cdp',
    rendering_surface: 'physical-android-chrome',
    qualification_scope: qualificationScope,
    android_chrome_version: androidChromeVersion,
    android_package: 'com.android.chrome',
    source_commit: commit,
    candidate_manifest_verified: true,
    candidate_manifest_source_commit: candidateManifest.source_commit,
    candidate_manifest_schema_version: candidateManifest.schema_version,
    candidate_manifest_response_header_verified: candidateManifestResponseHeaderVerified,
    candidate_page_response_header_verified: candidatePageResponseHeaderVerified,
    candidate_page_meta_verified: candidatePageMetaVerified,
    sanitized: true,
    viewport: viewport ? { width: viewport.width, height: viewport.height } : null,
    ...summary,
  };

  const fileName = [
    systemHealthOnly
      ? 'ui-performance-android-system-health'
      : recoveryOnly ? 'ui-performance-android-recovery' : 'ui-performance-android-cdp',
    sanitizeLitePerformanceName(scope),
    sanitizeLitePerformanceName(interaction),
  ].join('-') + '.json';
  await writeFile(resolve(outputDir, fileName), JSON.stringify(report, null, 2) + '\n', 'utf8');

  exercisedInteractions.add(interaction);
  evidenceCount += 1;
  const status = report.target_met ? 'TARGET-PASS' : report.gate_passed ? 'TARGET-MISS' : 'FAIL';
  console.log(
    `[ui-performance-android] ${status} ${interaction} (${scope}): p95=${report.p95_frame_ms}ms smooth=${report.target_smooth_frame_ratio} surface=${surface}`,
  );
  if (!report.gate_passed) failures += 1;
  if (!report.target_met) targetMisses += 1;

  return report;
}

async function measureNestedInteraction({
  screen,
  nestedSurface,
  interaction,
  scope,
  surface,
  action,
  settleMs = 440,
  qualificationInteractionId = null,
}) {
  return measurePhase4Interaction({
    interaction,
    scope,
    surface,
    action,
    settleMs,
    qualificationInteractionId,
    evidenceId: matrixEvidence(screen, interaction, nestedSurface),
  });
}

async function exerciseSystemHealthPanelScroll(panel, duration = 900) {
  const scrollSurface = panel.locator('.lite-overlay-scroll').first();
  await scrollSurface.evaluate(async (element, scrollDuration) => {
    await new Promise((resolve) => {
      const startedAt = performance.now();
      const startTop = element.scrollTop;
      const maxScroll = Math.max(0, element.scrollHeight - element.clientHeight);
      const distance = Math.min(maxScroll, Math.max(220, Math.round(element.clientHeight * 0.65)));
      const step = (now) => {
        const phase = Math.min(1, (now - startedAt) / scrollDuration);
        const wave = (1 - Math.cos(phase * Math.PI * 2)) / 2;
        element.scrollTop = Math.min(maxScroll, startTop + (distance * wave));
        if (phase < 1) requestAnimationFrame(step);
        else {
          element.scrollTop = startTop;
          resolve();
        }
      };
      requestAnimationFrame(step);
    });
  }, duration);
}

if (systemHealthOnly) {
  /*
   * P4 owns a physical System Health-only matrix. It deliberately exercises
   * only prepared reads and the in-control read-only refresh indicator; the
   * governed recovery lifecycle is qualified by the separate System Health
   * Android controller against the isolated candidate runtime.
   */
  await page.addInitScript(() => {
    const nativeFetch = window.fetch.bind(window);
    window.fetch = async (input, init) => {
      const rawUrl = typeof input === 'string' ? input : input?.url || '';
      let pathname = '';
      try { pathname = new URL(rawUrl, window.location.origin).pathname; } catch {}
      if (pathname === '/api/lite/system-health/summary'
        && window.sessionStorage.getItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_SYSTEM_HEALTH') === '1') {
        window.sessionStorage.removeItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_SYSTEM_HEALTH');
        await new Promise((resolve) => window.setTimeout(resolve, 250));
      }
      return nativeFetch(input, init);
    };
  });

  await gotoScreen('system-health');
  const systemHealthPage = page.locator('[data-system-health-page="true"]');
  await systemHealthPage.locator('[data-health-incident]').first().waitFor({ state: 'visible', timeout: 20_000 });
  await measurePhase4Interaction({
    interaction: 'screen-steady',
    scope: 'system-health',
    surface: '[data-system-health-page="true"]',
    action: async () => { await page.waitForTimeout(720); },
    settleMs: 0,
    evidenceId: matrixEvidence('system-health', 'screen-steady', 'System Health / overview'),
  });

  const manageButton = await firstVisible(
    systemHealthPage.getByRole('button', { name: 'Manage System Health', exact: true }),
    'System Health Manage button',
  );
  await measurePhase4Interaction({
    interaction: 'manage-open',
    scope: 'system-health-manage',
    surface: 'System Health Manage sheet',
    action: async () => {
      await manageButton.click();
      await page.getByRole('dialog', { name: /System Health Manage/i }).waitFor({ state: 'visible', timeout: 10_000 });
    },
    settleMs: 420,
    evidenceId: matrixEvidence('system-health', 'manage-open', 'System Health Manage / opening'),
  });
  const manage = await firstVisible(page.getByRole('dialog', { name: /System Health Manage/i }), 'System Health Manage sheet');

  await measureNestedInteraction({
    screen: 'system-health',
    nestedSurface: 'System Health Manage / Problems & Diagnosis',
    interaction: 'section-switch',
    scope: 'system-health-problems-section',
    surface: 'System Health Manage / Problems & Diagnosis',
    action: async () => {
      await manage.getByRole('button', { name: 'Problems & Diagnosis', exact: true }).first().click();
      await manage.getByRole('heading', { name: 'Current confirmed concerns', exact: true }).waitFor({ state: 'visible' });
    },
    settleMs: 480,
  });

  const reviewIssue = await firstVisible(
    manage.getByRole('button', { name: 'Review issue', exact: true }),
    'System Health Review issue action',
  );
  await measureNestedInteraction({
    screen: 'system-health',
    nestedSurface: 'System Health Manage / Advanced technical details',
    interaction: 'nested-detail-open',
    scope: 'system-health-technical-details',
    surface: 'System Health incident technical details',
    action: async () => {
      await reviewIssue.click();
      await manage.getByRole('heading', { name: 'What happened', exact: true }).waitFor({ state: 'visible' });
      await manage.getByText('Advanced technical details', { exact: true }).click();
      await manage.getByText('Incident ID', { exact: true }).waitFor({ state: 'visible' });
    },
  });
  const technicalDetails = manage.getByText('Advanced technical details', { exact: true });
  await measureNestedInteraction({
    screen: 'system-health',
    nestedSurface: 'System Health Manage / Advanced technical details',
    interaction: 'nested-detail-close',
    scope: 'system-health-technical-details',
    surface: 'System Health incident technical details',
    action: async () => { await technicalDetails.click(); },
  });

  await measureNestedInteraction({
    screen: 'system-health',
    nestedSurface: 'System Health Manage / long inner scroll',
    interaction: 'list-scroll',
    scope: 'system-health-manage-scroll',
    surface: 'System Health Manage inner scroll',
    action: async () => { await exerciseSystemHealthPanelScroll(manage); },
    settleMs: 120,
  });

  await page.keyboard.press('Escape');
  await manage.waitFor({ state: 'hidden', timeout: 10_000 }).catch(() => {});

  async function systemHealthRefreshButton() {
    await page.waitForFunction(
      () => document.querySelector('button.lite-refresh-button')?.getAttribute('data-lite-refresh-state') === 'idle',
      undefined,
      { timeout: 20_000 },
    );
    return firstVisible(
      systemHealthPage.locator('.lite-refresh-control').getByRole('button'),
      'System Health Refresh button',
    );
  }

  async function settleSystemHealthRefresh() {
    const indicator = systemHealthPage.locator('.lite-refresh-progress-ring');
    try {
      await indicator.waitFor({ state: 'hidden', timeout: 7_000 });
    } catch {
      console.warn('[ui-performance-android] System Health refresh indicator did not settle within 7s; resetting the read-only page.');
      await gotoScreen('system-health');
    }
  }

  let refreshButton = await systemHealthRefreshButton();
  await measurePhase4Interaction({
    interaction: 'progress-update',
    scope: 'system-health-refresh',
    surface: 'System Health read-only refresh status lifecycle',
    action: async () => {
      await page.evaluate(() => window.sessionStorage.setItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_SYSTEM_HEALTH', '1'));
      await refreshButton.click();
      await refreshButton.locator('.lite-refresh-progress-ring').waitFor({ state: 'visible', timeout: 10_000 });
      await page.waitForTimeout(760);
    },
    settleMs: 120,
    evidenceId: matrixEvidence('system-health', 'progress-update', 'System Health / read-only refresh progress'),
  });
  await settleSystemHealthRefresh();

  refreshButton = await systemHealthRefreshButton();
  await measurePhase4Interaction({
    interaction: 'toast-settle',
    scope: 'system-health-refresh',
    surface: 'System Health read-only refresh indicator settle',
    action: async () => {
      await page.evaluate(() => window.sessionStorage.setItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_SYSTEM_HEALTH', '1'));
      await refreshButton.click();
      const indicator = refreshButton.locator('.lite-refresh-progress-ring');
      await indicator.waitFor({ state: 'visible', timeout: 10_000 });
      try { await indicator.waitFor({ state: 'hidden', timeout: 7_000 }); }
      catch { console.warn('[ui-performance-android] System Health refresh indicator did not settle during toast-settle; recording the bounded sample.'); }
    },
    settleMs: 0,
    evidenceId: matrixEvidence('system-health', 'toast-settle', 'System Health / read-only refresh settle'),
  });
  await settleSystemHealthRefresh();

  refreshButton = await systemHealthRefreshButton();
  await measurePhase4Interaction({
    interaction: 'refresh-feedback',
    scope: 'system-health-refresh',
    surface: 'System Health read-only refresh feedback',
    action: async () => {
      await page.evaluate(() => window.sessionStorage.setItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_SYSTEM_HEALTH', '1'));
      await refreshButton.click();
      await refreshButton.locator('.lite-refresh-progress-ring').waitFor({ state: 'visible', timeout: 10_000 });
    },
    settleMs: 420,
    evidenceId: matrixEvidence('system-health', 'refresh-feedback', 'System Health / read-only refresh feedback'),
  });
} else {
// Phase 4: screen-steady on all seven Lite screens.
for (const screenId of screens) {
  await gotoScreen(screenId);
  await measurePhase4Interaction({
    interaction: 'screen-steady',
    scope: screenId,
    surface: `[data-lite-screen-id="${screenId}"]`,
    qualificationInteractionId: recoveryOnly && screenId === 'recovery' ? 'R01' : null,
    action: async () => {
      await page.waitForTimeout(720);
    },
    settleMs: 0,
  });
  if (recoveryOnly && screenId === 'recovery') {
    markRecoveryInteraction('R01', 'Recovery page initial rendering', 'COMPLETED');
  }
}

// Phase 4: real destination navigation through the rendered Home cards. The
// Home-only selector proves all four destination controls without entering the
// unrelated screen-specific matrices below.
if (!recoveryOnly) {
  await gotoScreen('home');
  await captureHomeScreenshot('landing', page.locator('[data-lite-screen-id="home"]'));
  if (homeOnly) {
  for (const [label, screenId] of [
    ['Apps', 'catalog'],
    ['Devices', 'devices'],
    ['Safety', 'security'],
    ['Backups', 'recovery'],
  ]) {
    await gotoScreen('home');
    await measurePhase4Interaction({
      interaction: 'screen-navigation',
      scope: `home-destination-${sanitizeLitePerformanceName(label)}`,
      surface: `Home ${label} destination card`,
      action: async () => {
        const destinationButton = await firstVisible(
          page.getByRole('button', { name: `Open ${label}`, exact: true }),
          `Home ${label} destination card`,
        );
        await destinationButton.click();
        await page.locator(`[data-lite-screen-id="${screenId}"]`).waitFor({ state: 'visible', timeout: 20_000 });
      },
      settleMs: 700,
    });
  }
  } else {
  await measurePhase4Interaction({
    interaction: 'screen-navigation',
    scope: 'home-to-devices',
    surface: 'Pocket Lab Lite navigation',
    action: async () => {
      const devicesButton = await firstVisible(page.getByRole('button', { name: /^Devices$/ }), 'Devices navigation button');
      await devicesButton.click();
      await page.locator('[data-lite-screen-id="devices"]').waitFor({ state: 'visible', timeout: 20_000 });
    },
    settleMs: 700,
  });
  }
}

// Phase 4: representative Manage open/close using the always-read-only Home workspace details surface.
if (!recoveryOnly) {
await gotoScreen('home');
const workspaceDetailsButton = await firstVisible(
  page.getByRole('button', { name: /Workspace details/i }),
  'Workspace details button',
);
await measurePhase4Interaction({
  interaction: 'manage-open',
  scope: 'home-workspace',
  surface: 'Home Workspace details',
  action: async () => {
    await workspaceDetailsButton.click();
    await page.locator('[role="dialog"]:visible').first().waitFor({ state: 'visible', timeout: 10_000 });
  },
  settleMs: 420,
});
const workspaceDialog = await firstVisible(page.getByRole('dialog', { name: /Workspace details/i }), 'Home Workspace details dialog');
if (homeOnly) {
  await exerciseHomeMobileSnap(workspaceDialog, 'Workspace details');
  await measureNestedInteraction({
    screen: 'home',
    nestedSurface: 'Workspace details / grouped sections',
    interaction: 'section-switch',
    scope: 'home-workspace-sections',
    surface: 'Home Workspace details / grouped sections',
    action: async () => {
      await workspaceDialog.getByRole('button', { name: 'Service health', exact: true }).click();
      await workspaceDialog.locator('[data-home-settings-view="section"]').waitFor({ state: 'visible' });
    },
    settleMs: 480,
  });
  await captureHomeScreenshot('workspace-service-health', workspaceDialog);
  // The mobile grouped-settings presentation replaces the section index with
  // the selected detail. Return to the index before selecting Diagnostics so
  // the same Home-only sequence works on both mobile sheets and desktop rails.
  await workspaceDialog.getByRole('button', { name: /All workspace details sections/i }).click();
  await workspaceDialog.locator('[data-home-settings-view="index"]').waitFor({ state: 'visible' });
}
await workspaceDialog.getByRole('button', { name: 'Diagnostics', exact: true }).click();
const workspaceTechnicalDetails = workspaceDialog.locator('details').filter({ hasText: 'Technical details' }).first();
await measureNestedInteraction({
  screen: 'home',
  nestedSurface: 'Workspace details / Technical details',
  interaction: 'nested-detail-open',
  scope: 'home-workspace-technical-details',
  surface: 'Home Workspace details / Technical details',
  action: async () => {
    await workspaceTechnicalDetails.locator('summary').click();
    await workspaceTechnicalDetails.waitFor({ state: 'visible' });
  },
});
await captureHomeScreenshot('workspace-diagnostics', workspaceDialog);
await measureNestedInteraction({
  screen: 'home',
  nestedSurface: 'Workspace details / Technical details',
  interaction: 'nested-detail-close',
  scope: 'home-workspace-technical-details',
  surface: 'Home Workspace details / Technical details',
  action: async () => {
    await workspaceTechnicalDetails.locator('summary').click();
  },
});
if (homeOnly) {
  await measureNestedInteraction({
    screen: 'home',
    nestedSurface: 'Workspace details / grouped sections',
    interaction: 'nested-detail-close',
    scope: 'home-workspace-back',
    surface: 'Home Workspace details / grouped section Back',
    action: async () => {
      await workspaceDialog.getByRole('button', { name: /All workspace details sections/i }).click();
      await workspaceDialog.locator('[data-home-settings-view="index"]').waitFor({ state: 'visible' });
    },
    settleMs: 360,
  });
}
await measurePhase4Interaction({
  interaction: 'manage-close',
  scope: 'home-workspace',
  surface: 'Home Workspace details',
  action: async () => {
    await page.keyboard.press('Escape');
    await page.locator('[role="dialog"]:visible').first().waitFor({ state: 'hidden', timeout: 10_000 }).catch(() => null);
    if (await page.locator('[role="dialog"]:visible').count()) fail('Home Workspace details did not close after Escape.');
  },
  // Keep the sample window above the 20-frame minimum on the physical
  // renderer even when Android drops a few vsync callbacks.  This changes
  // collection completeness only; frame targets and hard gates remain fixed.
  settleMs: 700,
});
}

if (homeOnly) {
  await gotoScreen('home');
  const activityButton = await firstVisible(
    page.getByRole('button', { name: 'View all activity', exact: true }),
    'Home Recent activity button',
  );
  await measurePhase4Interaction({
    interaction: 'manage-open',
    scope: 'home-activity',
    surface: 'Home Recent activity',
    action: async () => {
      await activityButton.click();
      await page.getByRole('dialog', { name: 'Recent activity' }).waitFor({ state: 'visible', timeout: 10_000 });
    },
    settleMs: 420,
  });
  const activityDialog = await firstVisible(page.getByRole('dialog', { name: 'Recent activity' }), 'Home Recent activity dialog');
  await captureHomeScreenshot('activity-index', activityDialog);
  await exerciseHomeMobileSnap(activityDialog, 'Recent activity');
  await measureNestedInteraction({
    screen: 'home',
    nestedSurface: 'Recent activity / grouped sections',
    interaction: 'section-switch',
    scope: 'home-activity-sections',
    surface: 'Home Recent activity / grouped sections',
    action: async () => {
      await activityDialog.getByRole('button', { name: 'History', exact: true }).click();
      await activityDialog.locator('[data-home-settings-view="section"]').waitFor({ state: 'visible' });
    },
    settleMs: 480,
  });
  await captureHomeScreenshot('activity-history', activityDialog);
  await measureNestedInteraction({
    screen: 'home',
    nestedSurface: 'Recent activity / grouped sections',
    interaction: 'nested-detail-close',
    scope: 'home-activity-back',
    surface: 'Home Recent activity / grouped section Back',
    action: async () => {
      await activityDialog.getByRole('button', { name: /All activity sections/i }).click();
      await activityDialog.locator('[data-home-settings-view="index"]').waitFor({ state: 'visible' });
    },
    settleMs: 360,
  });
  await measurePhase4Interaction({
    interaction: 'manage-close',
    scope: 'home-activity',
    surface: 'Home Recent activity',
    action: async () => {
      await page.keyboard.press('Escape');
      await activityDialog.waitFor({ state: 'hidden', timeout: 10_000 }).catch(() => null);
      if (await page.getByRole('dialog', { name: 'Recent activity' }).count()) fail('Home Recent activity did not close after Escape.');
    },
    settleMs: 520,
  });
}

if (!homeOnly && !recoveryOnly) {
// Deep Apps coverage stays in the prepared PhotoPrism Manage projection. The
// section switch and Details panel do not submit an app operation.
await gotoScreen('catalog');
const catalogManageButtonLocator = page.getByRole('button', { name: /^Manage$/i });
await waitForVisibleWithReload(catalogManageButtonLocator, 'Apps Manage button', 'catalog');
const catalogManageButton = await firstVisible(catalogManageButtonLocator, 'Apps Manage button');
await catalogManageButton.click();
const catalogManage = await firstVisible(page.getByRole('dialog', { name: /Manage PhotoPrism/i }), 'PhotoPrism Manage dialog');
const catalogRecoveryTab = catalogManage.getByRole('tab', { name: 'Recovery', exact: true });
await measureNestedInteraction({
  screen: 'catalog',
  nestedSurface: 'PhotoPrism Manage / action sections',
  interaction: 'section-switch',
  scope: 'catalog-photoprism-manage',
  surface: 'PhotoPrism Manage / action sections',
  action: async () => {
    await catalogRecoveryTab.click();
    await catalogRecoveryTab.waitFor({ state: 'visible' });
  },
  settleMs: 480,
});
const catalogDetailsButton = catalogManage.locator('.lite-app-action-details-button').first();
await measureNestedInteraction({
  screen: 'catalog',
  nestedSurface: 'PhotoPrism Manage / action details',
  interaction: 'nested-detail-open',
  scope: 'catalog-photoprism-action-details',
  surface: 'PhotoPrism Manage / action details',
  action: async () => {
    await catalogDetailsButton.click();
    await page.locator('.lite-details-panel:visible .lite-app-action-details-panel').first().waitFor({ state: 'visible' });
  },
  settleMs: 480,
});

// Deep Devices coverage opens the prepared server-host detail projection only.
// Diagnostics, health history, and the detail scroll are all read-only.
await gotoScreen('devices');
const deviceManageButtonLocator = page.getByRole('button', { name: /^Manage(?:\s|$)/i });
await waitForVisibleWithReload(deviceManageButtonLocator, 'device Manage button', 'devices');
const deviceManageButton = await firstVisible(deviceManageButtonLocator, 'device Manage button');
await deviceManageButton.click();
const deviceDetailsPanelLocator = page.getByRole('region', { name: /details/i });
await deviceDetailsPanelLocator.first().waitFor({ state: 'visible', timeout: 20_000 });
const deviceDetailsPanel = await firstVisible(deviceDetailsPanelLocator, 'device details panel');
const deviceDiagnostics = deviceDetailsPanel.locator('details.lite-device-advanced-details');
await measureNestedInteraction({
  screen: 'devices',
  nestedSurface: 'Device details / Diagnostics and history',
  interaction: 'nested-detail-open',
  scope: 'devices-diagnostics-history',
  surface: 'Device details / Diagnostics and history',
  action: async () => {
    await deviceDiagnostics.locator('summary').click();
  },
});
const deviceHealthHistory = deviceDetailsPanel.getByRole('button', { name: 'Show health history' });
await measureNestedInteraction({
  screen: 'devices',
  nestedSurface: 'Device details / health history',
  interaction: 'history-open',
  scope: 'devices-health-history',
  surface: 'Device details / health history',
  action: async () => {
    await deviceHealthHistory.click();
    await deviceDetailsPanel.getByRole('region', { name: 'Device health history' }).waitFor({ state: 'visible' });
  },
});
await measureNestedInteraction({
  screen: 'devices',
  nestedSurface: 'Device details / long detail surface',
  interaction: 'nested-scroll',
  scope: 'devices-details-panel',
  surface: 'Device details / long detail surface',
  action: async () => {
    await deviceDetailsPanel.evaluate(async (element) => {
      const started = performance.now();
      const startTop = element.scrollTop;
      await new Promise((resolve) => {
        const step = (now) => {
          const progress = Math.min(1, (now - started) / 420);
          element.scrollTop = startTop + (element.scrollHeight - element.clientHeight - startTop) * progress;
          if (progress < 1) requestAnimationFrame(step);
          else resolve();
        };
        requestAnimationFrame(step);
      });
      element.scrollTop = startTop;
    });
  },
});

// Phase 4: representative overlay open/close using the Security details sheet.
// This remains UI-only and does not start a Security scan.
await gotoScreen('security');
const securityManageButton = await firstVisible(
  page.getByRole('button', { name: /Manage Security details/i }),
  'Manage Security details button',
);
await measurePhase4Interaction({
  interaction: 'overlay-open',
  scope: 'security-manage',
  surface: 'Security Manage overlay',
  action: async () => {
    await securityManageButton.click();
    await page.locator('[data-lite-sheet-variant="security"]:visible').first().waitFor({ state: 'visible', timeout: 10_000 });
  },
  settleMs: 420,
});
await measurePhase4Interaction({
  interaction: 'overlay-close',
  scope: 'security-manage',
  surface: 'Security Manage overlay',
  action: async () => {
    await page.keyboard.press('Escape');
    await page.locator('[data-lite-sheet-variant="security"]:visible').first().waitFor({ state: 'hidden', timeout: 10_000 }).catch(() => null);
    if (await page.locator('[data-lite-sheet-variant="security"]:visible').count()) fail('Security Manage overlay did not close after Escape.');
  },
  settleMs: 320,
});

// Deep Security coverage uses prepared history and finding projections. It
// never starts a scan or submits a remediation action.
await gotoScreen('security');
const securityManageForHistory = await firstVisible(
  page.getByRole('button', { name: /Manage Security details/i }),
  'Security Manage button',
);
await securityManageForHistory.click();
const securityManageHistory = await firstVisible(
  page.locator('[data-lite-sheet-variant="security"]:visible').first(),
  'Security Manage sheet',
);
await measureNestedInteraction({
  screen: 'security',
  nestedSurface: 'Security Manage / history details',
  interaction: 'history-open',
  scope: 'security-manage-history',
  surface: 'Security Manage / history details',
  action: async () => {
    await securityManageHistory.getByRole('tab', { name: /History/ }).click();
    await securityManageHistory.getByRole('button', { name: 'Open Security history details' }).click();
    await page.locator('[data-security-phase3-responsive-shell="true"]:visible').first().waitFor({ state: 'visible' });
  },
  settleMs: 900,
});

await gotoScreen('security');
const securityManageForFinding = await firstVisible(
  page.getByRole('button', { name: /Manage Security details/i }),
  'Security Manage button for finding details',
);
await securityManageForFinding.click();
const securityManageIssues = await firstVisible(
  page.locator('[data-lite-sheet-variant="security"]:visible').first(),
  'Security Manage sheet for findings',
);
await securityManageIssues.getByRole('tab', { name: /Issues/ }).click();
const findingDetailsButton = await firstVisibleOrNull(
  securityManageIssues.getByRole('button', { name: /View details for/i }).first(),
);
if (!findingDetailsButton) {
  unavailableSurfaces.push('Security Manage / finding details');
  console.log(
    '[ui-performance-android] UNAVAILABLE Security finding details: the current runtime did not expose a prepared finding projection; continuing safe read-only coverage.',
  );
} else {
  await page.waitForTimeout(240);
  await measureNestedInteraction({
    screen: 'security',
    nestedSurface: 'Security Manage / finding details',
    interaction: 'finding-detail-open',
    scope: 'security-manage-finding',
    surface: 'Security Manage / finding details',
    action: async () => {
      await findingDetailsButton.click();
      await page.getByRole('dialog').filter({ hasText: /Finding Details/i }).last().waitFor({ state: 'visible' });
    },
    settleMs: 900,
  });
}

}

// Phase 4: explicit list/page scrolling on a content-rich screen. Home-only
// qualification stops after the Home interaction matrix; it must never enter
// the unrelated Recovery flow.
if (!homeOnly) {
await gotoScreen('recovery');
await captureRecoveryScreenshot('landing', page.locator('[data-lite-screen-id="recovery"]'));
await measurePhase4Interaction({
  interaction: 'list-scroll',
  scope: 'recovery',
  surface: 'Recovery screen scroll surface',
  qualificationInteractionId: recoveryOnly ? 'R03' : null,
  action: async () => {
    await exerciseScroll(900);
  },
  settleMs: 180,
});

if (recoveryOnly) {
  await recordRecoveryInteraction('R02', 'Recovery protection hero', async () => {
    const hero = await firstVisibleOrNull(page.locator('.lite-recovery-r1-hero'));
    return hero ? { status: 'COMPLETED' } : { status: 'NOT_EXERCISED', reason: 'protection_hero_not_reported' };
  });
  markRecoveryInteraction('R03', 'Recovery landing-page scrolling', 'COMPLETED');

  await recordRecoveryInteraction('R04', 'Recovery Readiness stage selection', async () => {
    const stage = await firstVisibleOrNull(page.locator('.lite-recovery-readiness-steps button').first());
    if (!stage) return { status: 'NOT_EXERCISED', reason: 'readiness_stage_not_reported' };
    await stage.click();
    return { status: 'COMPLETED' };
  });
  await recordRecoveryInteraction('R05', 'Recovery Readiness details opening', async () => {
    const details = await firstVisibleOrNull(page.getByRole('dialog', { name: /readiness/i }));
    if (!details) return { status: 'NOT_EXERCISED', reason: 'readiness_details_not_reported' };
    await details.locator('[aria-label="Recovery stage explanation"]').waitFor({ state: 'visible' });
    return { status: 'COMPLETED' };
  });
  await recordRecoveryInteraction('R06', 'Recovery Readiness details closing', async () => {
    const details = await firstVisibleOrNull(page.getByRole('dialog', { name: /readiness/i }));
    if (!details) return { status: 'NOT_EXERCISED', reason: 'readiness_details_not_open' };
    const close = await firstVisibleOrNull(details.getByRole('button', { name: /Close/i }));
    if (!close) return { status: 'NOT_EXERCISED', reason: 'readiness_close_control_not_reported' };
    await close.click();
    await details.waitFor({ state: 'hidden', timeout: 10_000 }).catch(() => {});
    return { status: 'COMPLETED' };
  });
  await recordRecoveryInteraction('R07', 'Recovery Recent Activity rendering', async () => {
    const activity = await firstVisibleOrNull(page.locator('.lite-recovery-recent-activity'));
    return activity ? { status: 'COMPLETED' } : { status: 'NOT_EXERCISED', reason: 'recent_activity_not_reported' };
  });
  await recordRecoveryInteraction('R08', 'Recovery View All Activity', async () => {
    const viewAll = await firstVisibleOrNull(page.getByRole('button', { name: 'View all recovery activity', exact: true }));
    if (!viewAll) return { status: 'NOT_EXERCISED', reason: 'view_all_activity_not_reported' };
    await viewAll.click();
    const dialog = await firstVisibleOrNull(page.locator('[data-lite-sheet-variant="manage"]:visible').first());
    return dialog ? { status: 'COMPLETED' } : { status: 'NOT_EXERCISED', reason: 'recovery_manage_not_opened_from_activity' };
  });
}

// Identity and Rules coverage stops at presentation. No confirmation is
// accepted and no identity or policy mutation is submitted.
if (!homeOnly && !recoveryOnly) {
await gotoScreen('identity');
const manageAccessButton = await firstVisibleOrNull(page.getByRole('button', { name: /Manage Access/i }));
if (!manageAccessButton) {
  // The installed Server Phone runtime may predate the Owner-gated Identity
  // projection. Do not fabricate authorization or silently mark the surface
  // covered: continue safe read-only screens and let the final interaction
  // completeness check report confirmation-render as unavailable.
  unavailableSurfaces.push('Identity Manage Access / protected confirmation presentation');
  console.log(
    '[ui-performance-android] UNAVAILABLE identity Manage Access: the current runtime did not expose the Owner-gated surface; continuing safe read-only coverage.',
  );
} else {
  await manageAccessButton.click();
  const identityManage = await firstVisible(page.locator('.lite-identity-manage-sheet:visible'), 'Identity Manage sheet');
  const recoveryCodesButton = identityManage.getByRole('button', { name: 'Generate New Codes' });
  await measureNestedInteraction({
    screen: 'identity',
    nestedSurface: 'Manage access / protected confirmation presentation',
    interaction: 'confirmation-render',
    scope: 'identity-recovery-confirmation',
    surface: 'Identity Manage / recovery confirmation',
    action: async () => {
      await recoveryCodesButton.click();
      await page.getByRole('dialog', { name: 'Generate new recovery codes?' }).waitFor({ state: 'visible' });
    },
    settleMs: 480,
  });
  await page.getByRole('button', { name: 'Cancel' }).click();
}

await gotoScreen('rules');
const manageRulesButton = await firstVisibleOrNull(page.getByRole('button', { name: /Manage Safety Rules/i }));
if (!manageRulesButton) {
  unavailableSurfaces.push('Rules Manage / Technical status');
  console.log(
    '[ui-performance-android] UNAVAILABLE Rules Manage: the current runtime did not expose the Owner-gated surface; continuing safe read-only coverage.',
  );
} else {
  await manageRulesButton.click();
  const rulesManage = await firstVisible(page.getByRole('dialog', { name: /Manage Safety Rules/i }), 'Rules Manage dialog');
  await rulesManage.getByRole('button', { name: 'Technical Status', exact: true }).click();
  const rulesTechnicalDetails = rulesManage.locator('details.lite-ux-technical-facts');
  await measureNestedInteraction({
    screen: 'rules',
    nestedSurface: 'Manage Safety Rules / Technical status',
    interaction: 'nested-detail-open',
    scope: 'rules-technical-status',
    surface: 'Manage Safety Rules / Technical status',
    action: async () => {
      await rulesTechnicalDetails.locator('summary').click();
    },
  });
}

}

// Recovery exercises only section navigation and the Verify-backup detail
// projection. Restore apply and backup creation remain untouched.
await gotoScreen('recovery');
const manageRecoveryButton = await firstVisible(page.getByRole('button', { name: 'Manage Recovery' }), 'Recovery Manage button');
if (recoveryOnly) {
  await measurePhase4Interaction({
    interaction: 'manage-open',
    scope: 'recovery-manage',
    surface: 'Recovery Manage sheet',
    action: async () => {
      if (!await page.locator('[data-lite-sheet-variant="manage"]:visible').count()) await manageRecoveryButton.click();
      await page.locator('[data-lite-sheet-variant="manage"]:visible').first().waitFor({ state: 'visible', timeout: 10_000 });
    },
    qualificationInteractionId: 'R09',
    settleMs: 420,
  });
} else if (!await page.locator('[data-lite-sheet-variant="manage"]:visible').count()) {
  await manageRecoveryButton.click();
}
const recoveryManage = await firstVisible(page.locator('[data-lite-sheet-variant="manage"]:visible').first(), 'Recovery Manage sheet');
if (recoveryOnly) {
  markRecoveryInteraction('R09', 'Manage Recovery opening', 'COMPLETED');
  await recordRecoveryInteraction('R10', 'Manage Backup navigation', async () => {
    const backupTab = await firstVisibleOrNull(recoveryManage.getByRole('tab', { name: 'Backup', exact: true }));
    if (!backupTab) return { status: 'NOT_EXERCISED', reason: 'backup_tab_not_reported' };
    await backupTab.click();
    await recoveryManage.getByRole('tabpanel', { name: 'Backup' }).waitFor({ state: 'visible' });
    return { status: 'COMPLETED' };
  });
  await recordRecoveryInteraction('R11', 'Backup Locations details', async () => {
    const locationsButton = await firstVisibleOrNull(recoveryManage.getByRole('button', { name: /Manage locations/i }));
    if (!locationsButton) return { status: 'NOT_EXERCISED', reason: 'backup_locations_not_reported' };
    await locationsButton.click();
    const locations = await firstVisibleOrNull(recoveryManage.locator('[data-recovery-backup-location="true"]'));
    return locations ? { status: 'COMPLETED' } : { status: 'NOT_EXERCISED', reason: 'backup_locations_details_not_opened' };
  });
  await recordRecoveryInteraction('R12', 'App Protection details', async () => {
    const appsButton = await firstVisibleOrNull(recoveryManage.getByRole('button', { name: /View apps/i }));
    if (!appsButton) return { status: 'NOT_EXERCISED', reason: 'app_protection_not_reported' };
    await appsButton.click();
    const apps = await firstVisibleOrNull(recoveryManage.locator('.lite-recovery-manage-app-list'));
    return apps ? { status: 'COMPLETED' } : { status: 'NOT_EXERCISED', reason: 'app_protection_details_not_opened' };
  });
}
// The recovery sheet is lazy-mounted after the screen transition. Resolve the
// source-owned stable tab ids at page scope after the sheet is visible instead
// of retaining a role locator under a potentially replaced sheet subtree.
const recoveryHistoryTab = page.locator('#recovery-manage-tab-history');
await recoveryHistoryTab.waitFor({ state: 'visible', timeout: 10_000 });
await captureRecoveryScreenshot('manage', recoveryManage);
await measureNestedInteraction({
  screen: 'recovery',
  nestedSurface: 'Manage recovery / section tabs',
  interaction: 'section-switch',
  scope: 'recovery-manage-history',
  surface: 'Manage recovery / section tabs',
  action: async () => {
    await recoveryHistoryTab.click();
    await recoveryHistoryTab.waitFor({ state: 'visible' });
  },
  settleMs: 480,
});
if (recoveryOnly) markRecoveryInteraction('R20', 'Manage History navigation', 'COMPLETED');
const recoveryRestoreTab = page.locator('#recovery-manage-tab-restore');
await recoveryRestoreTab.waitFor({ state: 'visible', timeout: 10_000 });
await recoveryRestoreTab.click();
if (recoveryOnly) {
  markRecoveryInteraction('R13', 'Manage Restore navigation', 'COMPLETED');
  await recordRecoveryInteraction('R14', 'Restore Assistant step navigation', async () => {
    const steps = recoveryManage.locator('.lite-recovery-assistant-steps button');
    if (await steps.count() < 4) return { status: 'NOT_EXERCISED', reason: 'restore_assistant_steps_not_reported' };
    const stepIds = ['choose', 'preview', 'safety', 'confirm'];
    for (let index = 0; index < 4; index += 1) {
      await steps.nth(index).click();
      const activeStep = await recoveryManage.locator('[data-recovery-assistant="presentation-only"]').getAttribute('data-active-step');
      if (activeStep !== stepIds[index]) return { status: 'NOT_EXERCISED', reason: `restore_step_${index + 1}_not_selected` };
    }
    return { status: 'COMPLETED' };
  });
  await recoveryManage.locator('.lite-recovery-assistant-steps button').nth(0).click();
  await recordRecoveryInteraction('R15', 'Restore Point Library opening', async () => {
    await recoveryManage.locator('.lite-recovery-point-library').waitFor({ state: 'visible' });
    return { status: 'COMPLETED' };
  });
  await recordRecoveryInteraction('R16', 'Restore-point selection without mutation', async () => {
    const point = await firstVisibleOrNull(recoveryManage.locator('.lite-recovery-history-select').first());
    if (!point) return { status: 'NOT_EXERCISED', reason: 'restore_point_not_reported' };
    await point.click();
    return { status: 'COMPLETED' };
  });
  await recoveryManage.locator('.lite-recovery-assistant-steps button').nth(2).click();
  await recordRecoveryInteraction('R17', 'Restore safety details', async () => {
    const safety = await firstVisibleOrNull(recoveryManage.locator('.lite-recovery-impact'));
    return safety ? { status: 'COMPLETED' } : { status: 'NOT_EXERCISED', reason: 'restore_safety_details_not_reported' };
  });
  await recoveryManage.locator('.lite-recovery-assistant-steps button').nth(3).click();
  await recordRecoveryInteraction('R28', 'Read-only protected confirmation presentation', async () => {
    const restoreAction = await firstVisibleOrNull(recoveryManage.locator('.lite-recovery-manage-action-row').filter({ hasText: 'Restore selected backup' }));
    if (!restoreAction) return { status: 'NOT_EXERCISED', reason: 'protected_confirmation_not_reported' };
    return { status: 'COMPLETED' };
  });
} else {
  const verifyBackupDetails = await firstVisible(
    recoveryManage.getByRole('button', { name: /Details: Verify backup/i }),
    'Recovery Verify backup details button',
  );
  await measureNestedInteraction({
    screen: 'recovery',
    nestedSurface: 'Manage recovery / action details',
    interaction: 'nested-detail-open',
    scope: 'recovery-verify-details',
    surface: 'Manage recovery / action details',
    action: async () => {
      await verifyBackupDetails.click();
      await page.getByRole('dialog', { name: 'Verify Backup' }).waitFor({ state: 'visible' });
    },
    settleMs: 500,
  });
  await captureRecoveryScreenshot('verify-backup-details', page.getByRole('dialog', { name: 'Verify Backup' }));
}

if (recoveryOnly) {
  await recordRecoveryInteraction('R18', 'Manage Protection navigation', async () => {
    const protectionTab = await firstVisibleOrNull(page.locator('#recovery-manage-tab-protection'));
    if (!protectionTab) return { status: 'NOT_EXERCISED', reason: 'protection_tab_not_reported' };
    await protectionTab.click();
    await recoveryManage.locator('#recovery-manage-panel-protection').waitFor({ state: 'visible' });
    return { status: 'COMPLETED' };
  });
  await recordRecoveryInteraction('R19', 'Database protection read-only details', async () => {
    const databaseDetails = await firstVisibleOrNull(recoveryManage.getByRole('button', { name: 'Protection details', exact: true }));
    if (!databaseDetails) return { status: 'NOT_EXERCISED', reason: 'database_protection_details_not_reported' };
    await databaseDetails.click();
    const detailSheet = page.locator('[data-recovery-s8-lazy-details="true"]');
    try {
      await detailSheet.waitFor({ state: 'visible', timeout: 10_000 });
      return { status: 'COMPLETED' };
    } finally {
      await page.keyboard.press('Escape').catch(() => {});
      await detailSheet.waitFor({ state: 'hidden', timeout: 10_000 }).catch(() => {});
    }
  });
  await recordRecoveryInteraction('R21', 'Manage History scrolling and pagination', async () => {
    await recoveryHistoryTab.click();
    const historyPanel = recoveryManage.locator('#recovery-manage-panel-history');
    await historyPanel.waitFor({ state: 'visible' });
    await historyPanel.evaluate((element) => {
      const scroll = element.closest('.lite-recovery-manage-scroll') || element;
      scroll.scrollTop = Math.min(scroll.scrollHeight, scroll.scrollTop + Math.max(180, scroll.clientHeight * 0.45));
    });
    const loadMore = await firstVisibleOrNull(historyPanel.getByRole('button', { name: /Load more/i }));
    if (loadMore) await loadMore.click();
    return { status: 'COMPLETED' };
  });
  await recordRecoveryInteraction('R22', 'Mobile sheet Compact to Medium', async () => {
    const mobile = await page.evaluate(() => window.matchMedia('(max-width: 700px)').matches);
    if (!mobile) return { status: 'NOT_APPLICABLE', reason: 'physical_browser_is_not_mobile_width' };
    const sheet = page.locator('[data-lite-sheet-variant="manage"]:visible').first();
    await sheet.getByRole('button', { name: 'Compact', exact: true }).click();
    await sheet.getByRole('button', { name: 'Expand', exact: true }).click();
    return (await sheet.getAttribute('data-lite-sheet-snap')) === 'medium'
      ? { status: 'COMPLETED' }
      : { status: 'NOT_EXERCISED', reason: 'mobile_sheet_medium_snap_not_reached' };
  });
  await recordRecoveryInteraction('R23', 'Mobile sheet Medium to Expanded', async () => {
    const sheet = page.locator('[data-lite-sheet-variant="manage"]:visible').first();
    if (!await sheet.count()) return { status: 'NOT_EXERCISED', reason: 'manage_sheet_not_open' };
    await sheet.getByRole('button', { name: 'Expand', exact: true }).click();
    return (await sheet.getAttribute('data-lite-sheet-snap')) === 'expanded'
      ? { status: 'COMPLETED' }
      : { status: 'NOT_EXERCISED', reason: 'mobile_sheet_expanded_snap_not_reached' };
  });
  await recordRecoveryInteraction('R24', 'Mobile sheet Expanded to Medium', async () => {
    const sheet = page.locator('[data-lite-sheet-variant="manage"]:visible').first();
    if (!await sheet.count()) return { status: 'NOT_EXERCISED', reason: 'manage_sheet_not_open' };
    await sheet.getByRole('button', { name: 'Compact', exact: true }).click();
    return (await sheet.getAttribute('data-lite-sheet-snap')) === 'medium'
      ? { status: 'COMPLETED' }
      : { status: 'NOT_EXERCISED', reason: 'mobile_sheet_medium_return_not_reached' };
  });
  await recordRecoveryInteraction('R27', 'Offline, stale or blocked Recovery state rendering', async () => {
    const state = page.locator(
      '[data-testid="recovery-projection-stale"], .lite-recovery-premium-disabled-reason, .lite-recovery-r1-hero[data-recovery-protection-state="unknown"], .lite-recovery-manage-content [role="status"]',
    ).first();
    const unavailableSummary = page.getByText('Current recovery state unavailable', { exact: true }).first();
    return (await state.count() && await state.isVisible().catch(() => false)) || (await unavailableSummary.count() && await unavailableSummary.isVisible().catch(() => false))
      ? { status: 'COMPLETED' }
      : { status: 'NOT_EXERCISED', reason: 'live_backend_did_not_report_offline_stale_or_blocked_state' };
  });
  await recordRecoveryInteraction('R25', 'Manage sheet close and focus return', async () => {
    const sheet = page.locator('[data-lite-sheet-variant="manage"]:visible').first();
    if (!await sheet.count()) return { status: 'NOT_EXERCISED', reason: 'manage_sheet_not_open' };
    await page.keyboard.press('Escape');
    await sheet.waitFor({ state: 'hidden', timeout: 10_000 }).catch(() => {});
    const focused = await manageRecoveryButton.evaluate((node) => document.activeElement === node).catch(() => false);
    return focused ? { status: 'COMPLETED' } : { status: 'NOT_EXERCISED', reason: 'manage_focus_return_not_confirmed' };
  });
  markRecoveryInteraction('R26', 'Desktop Manage move, resize and reset', 'NOT_APPLICABLE', 'desktop qualification is executed on the Dev-PC browser matrix');
}
}

// Phase 4: truthful read-only progress/feedback lifecycle.
//
// Starting a Security scan, backup, restore, agent restart, device enrollment, Rules
// activation, or Identity mutation would distort physical UI measurements and cross
// the live read-only qualification boundary. The physical renderer therefore maps
// progress-update, toast-settle, and refresh-feedback onto the real Home refresh
// lifecycle. Evidence records this exact surface instead of claiming a write-backed
// completion toast was exercised. A bounded status-response delay makes the
// transient in-control progress state observable without changing the candidate
// application or issuing a write action.
if (!recoveryOnly) {
await page.addInitScript(() => {
  const nativeFetch = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const rawUrl = typeof input === 'string' ? input : input?.url || '';
    let pathname = '';
    try { pathname = new URL(rawUrl, window.location.origin).pathname; } catch {}
    if (pathname === '/api/lite/status' && window.sessionStorage.getItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_STATUS') === '1') {
      window.sessionStorage.removeItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_STATUS');
      await new Promise((resolve) => window.setTimeout(resolve, 250));
    }
    return nativeFetch(input, init);
  };
});
await gotoScreen('home');
const refreshControl = page.locator('.lite-refresh-control').first();
const refreshButton = await firstVisible(refreshControl.getByRole('button'), 'Home Refresh button');
// Do not race the initial status request.  If the first query is still in
// flight, React Query can coalesce the explicit refresh with that request and
// the one-shot delay marker below is never observed.  That makes the real
// in-control progress state too short to qualify even though the UI contract
// is correct.  Wait for the owned refresh control to report idle before
// scheduling the bounded read-only delay.
await page.waitForFunction(
  () => document.querySelector('button.lite-refresh-button')?.getAttribute('data-lite-refresh-state') === 'idle',
  undefined,
  { timeout: 20_000 },
);

await measurePhase4Interaction({
  interaction: 'progress-update',
  scope: 'home-refresh',
  surface: 'Home read-only refresh status lifecycle',
  action: async () => {
    await page.evaluate(() => window.sessionStorage.setItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_STATUS', '1'));
    await refreshButton.click();
    await refreshButton.locator('.lite-refresh-progress-ring').waitFor({ state: 'visible', timeout: 10_000 });
    await page.waitForTimeout(760);
  },
  settleMs: 120,
});

await settleOrResetRefreshIndicator();

await measurePhase4Interaction({
  interaction: 'toast-settle',
  scope: 'home-transient-feedback',
  surface: 'Home refresh progress indicator (read-only physical analogue)',
  action: async () => {
    await page.evaluate(() => window.sessionStorage.setItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_STATUS', '1'));
    await refreshButton.click();
    const feedback = refreshButton.locator('.lite-refresh-progress-ring');
    await feedback.waitFor({ state: 'visible', timeout: 10_000 });
    try {
      await feedback.waitFor({ state: 'hidden', timeout: 7_000 });
    } catch {
      // Keep the measured interaction complete even when the backend-owned
      // read-only refresh progress indicator outlives its normal visual lifetime. The
      // following boundary resets Home before the next measurement.
      console.warn('[ui-performance-android] toast-settle progress indicator did not settle within 7s; recording the bounded sample.');
    }
  },
  settleMs: 0,
});

await settleOrResetRefreshIndicator();

await measurePhase4Interaction({
  interaction: 'refresh-feedback',
  scope: 'home',
  surface: 'Home refresh progress indicator',
  action: async () => {
    await page.evaluate(() => window.sessionStorage.setItem('POCKETLAB_ANDROID_CDP_DELAY_NEXT_STATUS', '1'));
    await refreshButton.click();
    await refreshButton.locator('.lite-refresh-progress-ring').waitFor({ state: 'visible', timeout: 10_000 });
  },
  settleMs: 420,
});

}
}

const requiredInteractions = recoveryOnly
  ? ['screen-steady', 'list-scroll', 'manage-open', 'section-switch']
  : homeOnly
  ? ['screen-steady', 'screen-navigation', 'manage-open', 'manage-close', 'nested-detail-open', 'nested-detail-close', 'section-switch', 'progress-update', 'toast-settle', 'refresh-feedback']
  : systemHealthOnly
  ? ['screen-steady', 'manage-open', 'section-switch', 'nested-detail-open', 'nested-detail-close', 'list-scroll', 'progress-update', 'toast-settle', 'refresh-feedback']
  : LITE_PERFORMANCE_INTERACTIONS;
const missingInteractions = requiredInteractions.filter((interaction) => !exercisedInteractions.has(interaction));
const qualificationGaps = [
  ...(missingInteractions.length ? [`interaction ids: ${missingInteractions.join(', ')}`] : []),
  ...(unavailableSurfaces.length ? [`surfaces: ${unavailableSurfaces.join('; ')}`] : []),
];
if (qualificationGaps.length) {
  fail(`physical Android qualification could not exercise all requested coverage: ${qualificationGaps.join(' | ')}`);
}

if (homeOnly) {
  await writeFile(resolve(outputDir, 'android-home-visual-evidence.json'), JSON.stringify({
    schema_version: '1.0.0',
    qualification_scope: 'home',
    qualification_surface: 'physical-android-chrome',
    source_commit: commit,
    candidate_origin: base.origin,
    route: '/?screen=home',
    android_chrome_version: androidChromeVersion,
    android_package: 'com.android.chrome',
    candidate_manifest_verified: candidateManifestVerified,
    candidate_manifest_source_commit: candidateManifest.source_commit,
    candidate_manifest_response_header_verified: candidateManifestResponseHeaderVerified,
    candidate_page_response_header_verified: candidatePageResponseHeaderVerified,
    candidate_page_meta_verified: candidatePageMetaVerified,
    screenshots: homeScreenshotFiles,
    sanitized: true,
  }, null, 2) + '\n', 'utf8');
}

if (recoveryOnly) {
  const recoveryMatrix = [
    ['R01', 'Recovery page initial rendering'],
    ['R02', 'Protection hero visibility'],
    ['R03', 'Recovery landing-page scrolling'],
    ['R04', 'Recovery Readiness stage selection'],
    ['R05', 'Recovery Readiness details opening'],
    ['R06', 'Recovery Readiness details closing'],
    ['R07', 'Recent Activity rendering'],
    ['R08', 'View All Activity'],
    ['R09', 'Manage Recovery opening'],
    ['R10', 'Manage Backup navigation'],
    ['R11', 'Backup Locations details'],
    ['R12', 'App Protection details'],
    ['R13', 'Manage Restore navigation'],
    ['R14', 'Restore Assistant step navigation'],
    ['R15', 'Restore Point Library opening'],
    ['R16', 'Restore-point selection without mutation'],
    ['R17', 'Restore safety details'],
    ['R18', 'Manage Protection navigation'],
    ['R19', 'Database protection read-only details'],
    ['R20', 'Manage History navigation'],
    ['R21', 'Manage History scrolling and pagination'],
    ['R22', 'Mobile sheet Compact to Medium'],
    ['R23', 'Mobile sheet Medium to Expanded'],
    ['R24', 'Mobile sheet Expanded to Medium'],
    ['R25', 'Manage sheet close and focus return'],
    ['R26', 'Desktop Manage move, resize and reset'],
    ['R27', 'Offline, stale or blocked Recovery state rendering'],
    ['R28', 'Read-only protected confirmation presentation'],
  ];
  const recordedIds = new Set(recoveryInteractionResults.map((item) => item.id));
  for (const [id, surface] of recoveryMatrix) {
    if (!recordedIds.has(id)) markRecoveryInteraction(id, surface, 'NOT_EXERCISED', 'qualifier_path_did_not_reach_surface');
  }
  if (recoveryMutationRequests.length) {
    fail(`Recovery-only qualifier observed non-GET Recovery requests: ${recoveryMutationRequests.map((request) => `${request.method} ${request.pathname}`).join(', ')}`);
  }
  await writeFile(resolve(outputDir, 'android-recovery-interactions.json'), JSON.stringify({
    schema_version: '1.0.0',
    qualification_scope: 'recovery',
    qualification_surface: 'physical-android-chrome',
    source_commit: commit,
    candidate_origin: base.origin,
    route: '/?screen=recovery',
    android_chrome_version: androidChromeVersion,
    android_package: 'com.android.chrome',
    candidate_manifest_verified: candidateManifestVerified,
    candidate_manifest_source_commit: candidateManifest.source_commit,
    candidate_manifest_response_header_verified: candidateManifestResponseHeaderVerified,
    candidate_page_response_header_verified: candidatePageResponseHeaderVerified,
    candidate_page_meta_verified: candidatePageMetaVerified,
    recovery_mutation_requests: recoveryMutationRequests,
    interactions: recoveryInteractionResults,
    sanitized: true,
  }, null, 2) + '\n', 'utf8');
}

// The paired baseline runner reuses the ADB-opened candidate tab for its
// after-control sample.  Keep that physical foreground page alive only for
// that bounded handoff; ordinary direct qualification retains its cleanup.
if (process.env.LITE_ANDROID_KEEP_CANDIDATE_PAGE !== '1') {
  await page.close();
}

if (failures || targetMisses) {
  if (failures) console.error(`[ui-performance-android] ${failures} evidence sample(s) exceeded the hard render gate.`);
  if (targetMisses) console.error(`[ui-performance-android] ${targetMisses} evidence sample(s) missed the 60 FPS production target.`);
  process.exit(1);
}

console.log(
  `[ui-performance-android] ${evidenceCount} physical-browser ${qualificationScope} evidence samples covered the required Phase 4 interaction ids and met the 60 FPS production target`,
);
process.exit(0);
