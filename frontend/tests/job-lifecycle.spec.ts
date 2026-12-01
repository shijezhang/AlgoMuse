import { expect, test } from '@playwright/test';
import type { Route } from '@playwright/test';

const sortingRuns = '**/api/exhibits/sorting/runs';

function defer<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return {promise, resolve};
}

async function acknowledge(route: Route, runId: string, status: 'queued' | 'running') {
  await route.fulfill({json: {
    run_id: runId, algorithm_id: 'sorting', status, result: null, error: null,
  }});
}

test('替换实验会取消迟到的任务，当前结果仍可播放', async ({page}) => {
  await page.goto('/exhibits/sorting');
  const canvas = page.getByRole('region', {name: '实验画布'});
  await expect(canvas.getByRole('button', {name: '开始播放'})).toBeVisible();
  const pending = defer<Route>();
  const methods: string[] = [];
  await page.route(sortingRuns, route => {
    if (route.request().postDataJSON().seed === 43) pending.resolve(route);
    else return route.continue();
  });
  await page.route('**/api/runs/late', async route => {
    methods.push(route.request().method());
    await route.fulfill({json: {status: 'cancelled'}});
  });

  const seed = page.getByRole('spinbutton', {name: '随机种子'});
  await seed.fill('43');
  await canvas.getByRole('button', {name: '运行实验'}).click();
  const delayed = await pending.promise;
  await expect(canvas.getByRole('status')).toHaveText('正在提交实验…');
  await canvas.getByRole('button', {name: '取消计算'}).click();
  await seed.fill('44');
  await canvas.getByRole('button', {name: '运行实验'}).click();
  await expect(canvas.getByRole('button', {name: '暂停'})).toBeVisible();
  await canvas.getByRole('button', {name: '暂停'}).click();

  await acknowledge(delayed, 'late', 'queued');
  await expect.poll(() => methods).toEqual(['DELETE']);
  await expect(canvas.getByRole('alert')).toHaveCount(0);
  await expect(canvas.getByRole('button', {name: '上一步'})).toBeDisabled();
  await page.reload();
  await expect(seed).toHaveValue('44');
});

test('切换学习内容会取消正在查询结果的对比任务', async ({page}) => {
  await page.goto('/exhibits/sorting');
  const canvas = page.getByRole('region', {name: '实验画布'});
  await expect(canvas.getByRole('button', {name: '开始播放'})).toBeVisible();
  const poll = defer<Route>();
  const cancelled = defer<void>();
  await page.route('**/api/exhibits/sorting/compare', route => acknowledge(route, 'pending-comparison', 'running'));
  await page.route('**/api/runs/pending-comparison', async route => {
    if (route.request().method() === 'GET') {
      poll.resolve(route);
      return;
    }
    await route.fulfill({json: {status: 'cancelled'}});
    cancelled.resolve();
  });

  await page.getByRole('button', {name: '实验对比', exact: true}).click();
  await page.getByRole('button', {name: '运行比较'}).click();
  await expect(page.getByRole('status', {name: ''}).filter({hasText: '正在运行实验组…'})).toBeVisible();
  const get = await poll.promise;
  await page.getByRole('button', {name: 'Python 源码'}).click();
  await cancelled.promise;
  await get.fulfill({json: {status: 'completed', result: {runs: []}}});
  await page.getByRole('button', {name: '实验对比', exact: true}).click();
  await expect(page.getByRole('button', {name: '运行比较'})).toBeVisible();
  await expect(page.locator('.comparison [role=alert]')).toHaveCount(0);
});
