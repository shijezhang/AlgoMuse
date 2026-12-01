import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';
import type { Job, Run } from '../src/engine/types';

async function completedRun(page: Page, action: ()=>Promise<void>) {
  const finished = page.waitForResponse(async response=>{
    if (response.request().method()!=='GET' || !/\/api\/runs\/[\da-f]+$/.test(response.url()) || !response.ok()) return false;
    const job: Job<Run> = await response.json();
    return job.status==='completed';
  });
  await action();
  const job: Job<Run> = await (await finished).json();
  return job.result!;
}

test('按名称保存、比较、恢复和删除采样快照', async ({page})=>{
  const canvas = page.getByRole('region',{name:'实验画布'});
  const edit = page.getByRole('button',{name:'运行实验',exact:true});
  await page.goto('/exhibits/llm-sampling');
  await expect(canvas.getByRole('button',{name:'开始播放'})).toBeVisible();

  await page.getByLabel('Top-P',{exact:true}).fill('0.52');
  await page.getByLabel('随机种子',{exact:true}).fill('123');
  const first = await completedRun(page,()=>edit.click());
  await page.getByRole('button',{name:'实验快照',exact:true}).click();
  await page.getByLabel('实验名称').fill('低 Top-P');
  await page.getByRole('button',{name:'保存快照'}).click();
  await expect(page.getByText('快照已保存。')).toBeVisible();

  await page.getByLabel('Top-P',{exact:true}).fill('0.95');
  await page.getByLabel('随机种子',{exact:true}).fill('222');
  await expect(page.getByRole('button',{name:'保存快照'})).toBeDisabled();
  await completedRun(page,()=>edit.click());
  await page.getByLabel('实验名称').fill('高 Top-P');
  await page.getByRole('button',{name:'保存快照'}).click();

  await page.getByRole('button',{name:'实验对比',exact:true}).click();
  await page.getByLabel('比较方式').selectOption('snapshots');
  await page.getByLabel('快照 1').selectOption({label:'低 Top-P · 种子 123'});
  await page.getByLabel('快照 2').selectOption({label:'高 Top-P · 种子 222'});
  await expect(page.getByLabel('对比随机种子')).toHaveValue('123');
  const request = page.waitForRequest(req=>req.method()==='POST' && req.url().endsWith('/llm-sampling/compare'));
  await page.getByRole('button',{name:'运行比较'}).click();
  const body = (await request).postDataJSON();
  expect(body.seed).toBe(123);
  expect(body.variants).toEqual([first.params,{...first.params,top_p:.95}]);
  await expect(page.locator('.compare-visual')).toHaveCount(2);
  await page.getByLabel('并排图表').selectOption('实际采样频率');
  await expect(page.getByRole('img',{name:'实际采样频率'})).toHaveCount(2);
  await page.getByText('对比配置 · 共同种子 123').click();
  await expect(page.locator('.comparison-config tbody')).toContainText('0.52');

  await page.goto('/experiments');
  await page.reload();
  const entry = page.getByRole('listitem').filter({hasText:'低 Top-P'});
  await entry.getByText('查看保存的配置与结果').click();
  await expect(entry).toContainText('数据版本 1');
  await expect(entry).toContainText('0.52');
  await expect(entry).toContainText('总变差距离');
  const restored = await completedRun(page,()=>entry.getByRole('link',{name:'恢复实验'}).click());
  expect(restored.params).toEqual(first.params);
  expect(restored.seed).toBe(first.seed);
  expect(restored.result).toEqual(first.result);
  expect(restored.events).toEqual(first.events);
  await expect(page.getByLabel('Top-P',{exact:true})).toHaveValue('0.52');
  await expect(canvas).toContainText('来自快照 · 低 Top-P');

  await page.goto('/experiments');
  await page.getByRole('button',{name:'删除快照 低 Top-P'}).click();
  await page.reload();
  await expect(page.getByRole('heading',{name:'低 Top-P'})).toHaveCount(0);
  await expect(page.getByRole('heading',{name:'高 Top-P'})).toBeVisible();
});

for (const [id,phase,type] of [
  ['sorting','分区完成','partition'],
  ['k-means','更新质心','centroid_update'],
  ['transformer','因果注意力','module'],
  ['ppo','Actor-Critic 更新','policy_update'],
  ['agent-loop','调用工具','tool_call'],
]) {
  test(`${id} 关键事件跳转到真实 Trace`, async ({page})=>{
    await page.goto('/exhibits/'+id);
    const canvas = page.getByRole('region',{name:'实验画布'});
    await expect(canvas.getByRole('button',{name:'开始播放'})).toBeVisible();
    const keyframes = canvas.getByLabel('关键事件');
    const target = await keyframes.locator('option').filter({hasText:phase}).first().getAttribute('value');
    expect(Number(target)).toBeGreaterThan(0);
    await keyframes.selectOption(target!);
    await expect(canvas.getByRole('slider')).toHaveValue(target!);
    await page.getByRole('button',{name:'执行 Trace'}).click();
    await expect(page.locator('.event-detail .mono')).toContainText(type);
  });
}

test('Q-Learning 奖励与 GRPO Group Size 共用快速比较', async ({page})=>{
  for (const [id,param,first,second] of [
    ['q-learning','wall_reward','-0.5','-2'],
    ['grpo','group_size','8','16'],
  ]) {
    await page.goto('/exhibits/'+id);
    await expect(page.getByRole('button',{name:'开始播放'})).toBeVisible();
    await page.getByRole('button',{name:'实验对比',exact:true}).click();
    await page.getByLabel('对比参数').selectOption(param);
    await page.getByLabel('实验 1 参数').fill(first);
    await page.getByLabel('实验 2 参数').fill(second);
    await page.getByRole('button',{name:'运行比较'}).click();
    await expect(page.locator('.compare-visual')).toHaveCount(2);
    await expect(page.locator('.comparison-config summary')).toContainText('共同种子 42');
    await expect(page.locator('.comparison .data-table').first()).toContainText('最终指标');
  }
});
