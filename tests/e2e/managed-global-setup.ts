import type { FullConfig } from '@playwright/test';
import { writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { resolveLiteBrowser } from '../../scripts/dev/lite/resolve-browser.mjs';

export default async function globalSetup(config: FullConfig) {
  const reports = dirname(config.projects[0].outputDir);
  const browser = resolveLiteBrowser();
  await writeFile(resolve(reports, 'browser.json'),
    JSON.stringify({ browser_name: browser.browser, browser_version: browser.version,
      browser_launch_mode: browser.launch_mode, recorded_at: new Date().toISOString() }, null, 2) + '\n',
    { encoding: 'utf8', flag: 'wx', mode: 0o600 });
}
