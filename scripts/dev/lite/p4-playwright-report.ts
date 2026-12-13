import { createHash } from 'node:crypto';
import { closeSync, fsyncSync, openSync, writeFileSync } from 'node:fs';
import type { FullResult, Reporter, TestCase, TestResult } from '@playwright/test/reporter';

type Options = { outputFile: string; producer: string; runId: string; projects: string[] };
type Row = { test_id: string; project: string; status: string; retry: number };

const LIMIT = 700;
const STATUSES = new Set(['passed', 'failed', 'timedOut', 'skipped', 'interrupted']);

/** Closed, bounded report projection. Never copies titles, errors, attachments or output. */
export default class P4PlaywrightReport implements Reporter {
  private readonly rows = new Map<string, Row>();
  private uncertain = false;
  constructor(private readonly options: Options) {}

  onTestEnd(test: TestCase, result: TestResult): void {
    const project = test.parent.project()?.name;
    if (!project || !this.options.projects.includes(project) || !STATUSES.has(result.status)
      || !Number.isInteger(result.retry) || result.retry < 0 || result.retry > 10
      || this.rows.size >= LIMIT) {
      this.uncertain = true;
      return;
    }
    const id = createHash('sha256').update(project).update('\0').update(test.id).digest('hex');
    const key = id + ':' + result.retry.toString().padStart(2, '0');
    if (this.rows.has(key)) {
      this.uncertain = true;
      return;
    }
    this.rows.set(key, { test_id: id, project, status: result.status, retry: result.retry });
  }

  onEnd(result: FullResult): void {
    if (this.uncertain || result.status !== 'passed' || !this.rows.size
      || !/^[a-f0-9]{32}$/.test(this.options.runId)
      || !['pocketlab-lite.docs-playwright', 'browser-tests'].includes(this.options.producer)) return;
    const rows = [...this.rows.entries()].sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)
      .map(([, row]) => row);
    const payload = JSON.stringify({ schema_version: 'pocketlab-lite.p4-playwright-projection/v1',
      producer_id: this.options.producer, run_id: this.options.runId, outcome: result.status, rows }) + '\n';
    if (Buffer.byteLength(payload) > 128 * 1024) return;
    try {
      const fd = openSync(this.options.outputFile, 'wx', 0o600);
      try {
        writeFileSync(fd, payload, { encoding: 'utf8' });
        fsyncSync(fd);
      } finally { closeSync(fd); }
    } catch {
      // Optional derivative must not change the actual test result.
      console.warn('P4 sanitized report projection unavailable; original evidence preserved');
    }
  }
}
