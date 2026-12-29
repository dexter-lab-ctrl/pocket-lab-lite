import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Locator, type Page } from '@playwright/test';

const prefix = '/pocket-lab-lite/';
const guide = prefix + 'development/storage/';
const generated = prefix + 'generated/development/storage/';
const violations = new WeakMap<Page, string[]>();

test.beforeEach(async ({ page }) => {
  const failures: string[] = [];
  violations.set(page, failures);
  page.on('pageerror', error => failures.push(error.message));
  page.on('response', response => {
    if (response.status() >= 400) failures.push(response.status() + ' ' + response.url());
  });
  await page.route(/^https?:/, route => {
    const url = new URL(route.request().url());
    if (!['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)) {
      failures.push('external ' + url.origin);
      return route.abort();
    }
    if (url.pathname.includes('/api/') || !['GET', 'HEAD'].includes(route.request().method())) {
      failures.push('unexpected runtime request ' + url.pathname);
      return route.abort();
    }
    return route.continue();
  });
});

test.afterEach(async ({ page }) => {
  expect(violations.get(page)).toEqual([]);
});

async function fits(page: Page) {
  const excess = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(excess).toBeLessThanOrEqual(1);
}

async function expectMountedMermaid(graph: Locator) {
  // MkDocs Material 9.7.7 mounts Mermaid SVG into a closed shadow root. Keep
  // the rendering assertion strict without coupling it to that inaccessible
  // implementation detail: a mounted wrapper is a DIV with no light-DOM
  // children and a non-zero rendered box; an unrendered code block is a PRE.
  await expect.poll(async () => graph.evaluate(element => {
    const box = element.getBoundingClientRect();
    return element.tagName === 'DIV'
      && element.childElementCount === 0
      && box.width > 0
      && box.height > 0;
  })).toBe(true);
  await expect(graph).not.toContainText(/Syntax error/i);
}

test('beginner route, keyboard, code copy and exact command anchor', async ({ page, context }) => {
  await page.goto(guide);
  const content = page.locator('.md-content');
  await expect(content.locator('h1')).toContainText('Development Storage Framework');
  await expect(content.locator('.grid.cards > ul > li')).toHaveCount(4);
  await expect(content.locator('a[href*="developer-storage-lifecycle"]')).toHaveCount(1);
  await fits(page);
  const audit = await new AxeBuilder({ page }).include('.md-content')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze();
  expect(audit.violations.filter(v => ['critical', 'serious'].includes(v.impact ?? ''))).toEqual([]);
  const first = content.getByRole('link', { name: /Spend five minutes/ });
  await first.focus();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/development\/storage\/first\/$/);
  await expect(content.locator('pre').first()).toContainText('task lite:dev:storage');
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: new URL(page.url()).origin });
  const copy = content.locator('button.md-code__button').first();
  await expect(copy).toBeAttached();
  await copy.focus();
  await copy.press('Enter');
  await expect.poll(() => page.evaluate(async () => (await navigator.clipboard.readText()).trim()))
    .toEqual('task lite:dev:storage');
  await content.getByRole('link', { name: 'Explore the commands' }).click();
  await expect(page).toHaveURL(/generated\/development\/storage\/everyday\/(?:#.*)?$/);
  const id = 'task-lite_c_dev_c_storage_c_preflight';
  await content.locator('a[href$="#' + id + '"]').first().click();
  await expect(content.locator('#' + id)).toBeInViewport();
  await expect(content).toContainText('Advisory full-peak estimate');
  await expect(content).toContainText('"reservation_created": false');
  await fits(page);
});

test('linked formats, search and global Task Reference', async ({ page }) => {
  await page.goto(guide + 'terminal/');
  const content = page.locator('.md-content');
  await content.locator('.tabbed-labels label').filter({ hasText: 'Plain text' }).click();
  await expect(content.locator('.tabbed-block:visible')).toContainText('--format text');
  await content.locator('.tabbed-labels label').filter({ hasText: 'Machine consumer' }).click();
  await expect(content.locator('.tabbed-block:visible')).toContainText('--producer source-packaging');
  const query = page.locator('input[data-md-component="search-query"]');
  if (!(await query.isVisible())) await page.locator('label.md-header__button[for="__search"]').click();
  await query.fill('Storage Watch');
  const hit = page.locator('[data-md-component="search-result"] a[href*="development/storage/watch/"]').first();
  await expect(hit).toBeVisible({ timeout: 15_000 });
  await hit.click();
  await expect(content.locator('h1')).toContainText('Storage Watch');
  await page.goto(prefix + 'generated/enterprise/engineering/task-reference/');
  await content.locator('a[href$="#task-lite_c_dev_c_storage_c_doctor"]').first().click();
  await expect(content.locator('#task-lite_c_dev_c_storage_c_doctor')).toBeInViewport();
});

test('local diagrams work with both palettes, print and reduced motion', async ({ page }) => {
  test.setTimeout(100_000);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto(generated + 'system/');
  const figure = page.locator('.pl-storage-map').first();
  await expect(figure.locator('figcaption')).toContainText('developer');
  for (const theme of ['light', 'dark']) {
    if (await page.locator('body').getAttribute('data-md-color-scheme') !== 'pocketlab-' + theme) {
      await page.locator('[data-md-component="palette"] label:visible').first().click();
    }
    const img = figure.locator('.pl-architecture-diagram__image--' + theme);
    await expect(img).toBeVisible();
    await expect(img).toHaveAttribute('alt', /developer/i);
    await img.scrollIntoViewIfNeeded();
    await expect.poll(() => img.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBeGreaterThan(0);
    const src = await img.evaluate((el: HTMLImageElement) => el.src);
    expect(new URL(src).origin).toEqual(new URL(page.url()).origin);
    const response = await page.request.get(src);
    expect(response.ok()).toBeTruthy();
    const svg = await response.text();
    expect(svg).toContain('role="img"');
    expect(svg).toContain('<desc id=');
    expect(svg).toContain('system/#component-developer');
    expect(svg).not.toMatch(/(?:href|src)="(?:https?:)?\/\/|<script\b/i);
    await fits(page);
  }
  await page.emulateMedia({ media: 'print' });
  await expect(figure.locator('.pl-architecture-diagram__image--light')).toBeVisible();
  await expect(figure.locator('.pl-architecture-diagram__image--dark')).toBeHidden();
  await page.emulateMedia({ media: 'screen' });
  for (const slug of ['system', 'producers', 'trust', 'lifecycle', 'maintenance', 'data']) {
    await page.goto(generated + slug + '/');
    const content = page.locator('.md-content');
    const graphs = content.locator('.mermaid');
    if (slug !== 'trust') await expect(graphs.first()).toBeVisible();
    for (const graph of await graphs.all()) {
      await graph.scrollIntoViewIfNeeded();
      await expectMountedMermaid(graph);
    }
    await expect(content.locator('summary').filter({ hasText: 'Read the path as text' }).first()).toBeVisible();
    await fits(page);
  }
});
