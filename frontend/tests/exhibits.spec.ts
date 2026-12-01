import { expect, test } from '@playwright/test';
import { readdirSync } from 'node:fs';

// The backend contract tests require one Markdown file per registered exhibit.
const exhibits = readdirSync(new URL('../../content/exhibits/', import.meta.url), {withFileTypes: true})
  .filter(entry => entry.isFile() && entry.name.endsWith('.md'))
  .map(entry => entry.name.slice(0, -'.md'.length))
  .sort();

for (const id of exhibits) {
  test(`${id} · 默认实验、时间轴、更新参数、Trace 和源码`, async ({page}) => {
    const errors: string[] = [];
    page.on('pageerror', error=>errors.push(error.message));
    page.on('console', message=>{if(message.type()==='error') errors.push(message.text());});
    await page.goto('/exhibits/'+id);
    const lab = page.getByRole('region',{name:'实验画布'});
    const slider = lab.getByRole('slider',{name:'实验时间轴'});
    await expect(lab.getByRole('button',{name:'开始播放'})).toBeVisible();
    await expect(lab.locator('.canvas-figure .visual-panel').first()).toBeVisible();
    await expect(lab.getByRole('status')).toHaveText('就绪');
    await lab.getByRole('button',{name:'下一步'}).click();
    await expect(slider).toHaveValue('1');
    await lab.getByRole('button',{name:'上一步'}).click();
    await expect(slider).toHaveValue('0');
    await lab.getByLabel('播放速度').selectOption('0.5');
    await lab.getByRole('button',{name:'开始播放'}).click();
    await lab.getByRole('button',{name:'暂停'}).click();
    await slider.focus();
    await slider.press('End');
    await expect(lab.getByRole('status')).toHaveText('实验已完成');
    await expect(page.locator('.metric-panel dd').first()).toBeVisible();
    await expect(page.locator('.markdown')).toBeVisible();
    await expect(page.locator('.katex-error')).toHaveCount(0);
    await page.getByRole('button',{name:'执行 Trace'}).click();
    await expect(page.locator('.event-detail pre')).toBeVisible();
    await page.getByRole('button',{name:'Python 源码'}).click();
    await expect(page.locator('.active-code')).toBeVisible();
    await lab.getByRole('button',{name:'重置实验'}).click();
    await expect(slider).toHaveValue('0');
    await page.getByLabel('随机种子').fill('43');
    await expect(lab.getByRole('status')).toHaveText('参数已修改');
    await lab.getByRole('button',{name:'运行实验'}).click();
    await expect(lab.getByRole('button',{name:'暂停'})).toBeVisible();
    await lab.getByRole('button',{name:'暂停'}).click();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
    expect(errors).toEqual([]);
  });
}

test('图搜索编辑障碍，K-Means 添加和移除点', async ({page})=>{
  await page.goto('/exhibits/graph-search');
  const lab = page.getByRole('region',{name:'实验画布'});
  await expect(lab.getByRole('button',{name:'开始播放'})).toBeVisible();
  const map = page.getByLabel('网格地图');
  const original = await map.inputValue();
  await page.getByText('网格编辑器',{exact:true}).click();
  await page.locator('.grid-editor button').filter({hasText:'·'}).first().click();
  await expect(map).not.toHaveValue(original);
  await lab.getByRole('button',{name:'运行实验'}).click();
  await expect(lab.getByRole('button',{name:'暂停'})).toBeVisible();
  await map.fill('S . G\n\n');
  await expect(page.locator('.grid-editor button')).toHaveCount(3);
  await page.locator('.grid-editor button').nth(1).click();
  await expect(map).toHaveValue('S#G');

  await page.goto('/exhibits/k-means');
  await expect(lab.getByRole('button',{name:'开始播放'})).toBeVisible();
  await page.getByText('散点编辑器',{exact:true}).click();
  const output = page.getByLabel('二维样本');
  const before = await output.inputValue();
  await page.locator('.points-editor').click({position:{x:20,y:30}});
  await expect(output).not.toHaveValue(before);
  await page.getByRole('button',{name:'删除',exact:true}).click();
  await page.locator('.points-editor circle').last().click();
  await expect(output).toHaveValue(before);
  await output.fill('0，0\n1, 1,\n2 0');
  await expect(page.locator('.points-editor circle')).toHaveCount(3);
  await page.locator('.points-editor circle').first().click();
  await expect(output).toHaveValue('1, 1,\n2 0');
});
