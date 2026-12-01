import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';

async function canvasReady(page: Page, id: string) {
  await page.goto('/exhibits/'+id);
  const canvas = page.getByRole('region',{name:'实验画布'});
  await expect(canvas.getByRole('button',{name:'开始播放'})).toBeVisible();
  return canvas;
}

test('搜索容许分隔符和全角输入，并可直接切换展馆', async ({page})=>{
  await page.goto('/exhibits');
  await page.getByLabel('筛选算法').fill('ＳＶＭ support vector');
  await expect(page.locator('.exhibit-card')).toHaveCount(1);
  await expect(page.locator('.exhibit-card h3')).toContainText('SVM');
  await page.getByRole('navigation',{name:'切换展馆'}).getByRole('link',{name:'大语言模型'}).click();
  await expect(page).toHaveURL(/galleries\/llm$/);
  await page.keyboard.press('Control+k');
  await page.getByRole('combobox',{name:'搜索算法'}).fill('q learning');
  await expect(page.getByRole('listbox',{name:'搜索结果'}).getByRole('option').first()).toContainText('Q-Learning');
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/q-learning$/);
});

test('宽度 390 的浅色画布可放大、横向阅读并用 Escape 恢复', async ({page})=>{
  await page.setViewportSize({width:390,height:844});
  const canvas = await canvasReady(page,'self-attention');
  await page.getByLabel('界面主题').selectOption('light');
  await expect(page.locator('html')).toHaveAttribute('data-theme','light');
  await canvas.getByLabel('关键事件').selectOption({label:'第 5 步 · 逐行 Softmax'});
  const matrix = canvas.getByRole('table',{name:/Head 1/});
  await expect(matrix.locator('caption')).toContainText('行 · Query');
  await expect(matrix.locator('.masked-cell').first()).toHaveAttribute('title',/因果遮罩/);
  await expect(canvas.locator('.matrix-selection')).toContainText('概率和 1');
  await canvas.getByRole('button',{name:'放大画布'}).click();
  await canvas.getByLabel('图表缩放').selectOption('200');
  const scroll = canvas.getByRole('region',{name:'缩放后的画布'});
  expect(await scroll.evaluate(el=>el.scrollWidth>el.clientWidth)).toBeTruthy();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.keyboard.press('Escape');
  await expect(canvas.getByLabel('图表缩放')).toHaveCount(0);
  await expect(page.getByRole('heading',{name:'实验参数'})).toBeVisible();
});

test('切换页面时向后台取消实验并停止轮询', async ({page})=>{
  await canvasReady(page,'sorting');
  const id = 'test-cancelled-run';
  let polls = 0;
  await page.route('**/api/exhibits/sorting/runs',route=>route.fulfill({status:202,json:{
    run_id:id, algorithm_id:'sorting', status:'queued', result:null, error:null,
  }}));
  await page.route(`**/api/runs/${id}`,route=>{
    const deletion=route.request().method()==='DELETE';
    if (!deletion) polls++;
    return route.fulfill({json:{run_id:id, algorithm_id:'sorting', status:deletion?'cancelled':'running', result:null, error:null}});
  });
  await page.getByLabel('随机种子').fill('43');
  await page.getByRole('button',{name:'运行实验',exact:true}).click();
  await expect(page.getByRole('status')).toHaveText('正在计算轨迹…');
  const deletion = page.waitForRequest(req=>req.method()==='DELETE' && req.url().endsWith(id));
  await page.getByRole('navigation',{name:'主导航'}).getByRole('link',{name:'学习路径'}).click();
  await deletion;
  const last=polls;
  await expect(page.getByRole('heading',{name:'学习路径',exact:true})).toBeVisible();
  // Allow two normal polling intervals to detect an orphan timer.
  await page.waitForTimeout(220);
  expect(polls).toBe(last);
});

test('本地空间不足时保留计算和回放，快照错误有提示', async ({page})=>{
  await page.addInitScript(()=>{
    Storage.prototype.setItem = () => {throw new DOMException('test quota','QuotaExceededError');};
  });
  const canvas = await canvasReady(page,'llm-sampling');
  await expect(page.getByText('浏览器暂时无法保存本地偏好和学习进度。')).toBeVisible();
  await page.getByRole('button',{name:'实验快照',exact:true}).click();
  await page.getByLabel('实验名称').fill('尝试保存');
  await page.getByRole('button',{name:'保存快照'}).click();
  await expect(page.getByRole('alert')).toContainText('保存失败');
  await canvas.getByRole('button',{name:'下一步'}).click();
  await expect(canvas.getByRole('slider')).toHaveValue('1');
});

test('重点展品的中间结果与源码可快速定位', async ({page})=>{
  const canvas = await canvasReady(page,'mlp');
  const jump = canvas.getByLabel('关键事件');
  const backprop = jump.locator('option').filter({hasText:'反向传播'}).first();
  await jump.selectOption((await backprop.getAttribute('value'))!);
  await canvas.getByRole('button',{name:/第 1 层权重梯度/}).click();
  await expect(canvas.getByRole('table',{name:/权重梯度/})).toBeVisible();

  await canvasReady(page,'transformer');
  const moduleJump = canvas.getByLabel('关键事件');
  await moduleJump.selectOption((await moduleJump.locator('option').filter({hasText:'FFN 与残差'}).first().getAttribute('value'))!);
  await page.getByRole('button',{name:'Python 源码'}).click();
  await expect(page.locator('.active-code')).toContainText('activation_stage(trace, prefix + " · FFN 与残差"');

  await canvasReady(page,'agent-loop');
  const call = canvas.getByLabel('关键事件').locator('option').filter({hasText:'调用工具'}).first();
  await canvas.getByLabel('关键事件').selectOption((await call.getAttribute('value'))!);
  await canvas.getByRole('button',{name:'当前工具与参数'}).click();
  await expect(canvas.getByRole('table',{name:'当前工具与参数'})).toContainText('实际传入值');
});
