import { expect, test } from '@playwright/test';
import type { Catalog } from '../src/engine/types';

test('首页、键盘搜索、收藏、最近访问、主题', async ({page})=>{
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Algorithm Museum',exact:true})).toBeVisible();
  await expect(page.locator('.gallery-card')).toHaveCount(6);
  await expect(page.locator('.hero-figure svg')).toBeVisible();
  await page.keyboard.press('Control+k');
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.getByRole('combobox',{name:'搜索算法'}).fill('Self-Attention');
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/self-attention$/);
  await expect(page.getByRole('button',{name:'开始播放'})).toBeVisible();
  await page.getByRole('button',{name:'收藏',exact:true}).click();
  await page.getByRole('combobox',{name:'界面主题'}).selectOption('light');
  await expect(page.locator('html')).toHaveAttribute('data-theme','light');
  await page.getByRole('link',{name:'我的收藏',exact:true}).first().click();
  await expect(page.locator('.exhibit-card')).toHaveCount(1);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme','light');
  await page.goto('/');
  await expect(page.locator('.recent-list a')).toHaveCount(1);
});

test('排序真实播放、回放、参数校验与并排比较', async ({page})=>{
  await page.goto('/exhibits/sorting');
  const canvas = page.getByRole('region',{name:'实验画布'});
  await expect(canvas.getByRole('button',{name:'开始播放'})).toBeVisible();
  await canvas.getByRole('button',{name:'开始播放'}).click();
  await expect(canvas.getByRole('button',{name:'暂停'})).toBeVisible();
  await expect(canvas.getByRole('button',{name:'上一步'})).toBeEnabled();
  await canvas.getByRole('button',{name:'暂停'}).click();
  const slider = canvas.getByRole('slider',{name:'实验时间轴'});
  await slider.focus();
  await slider.press('End');
  await expect(canvas.getByRole('status')).toHaveText('实验已完成');
  await canvas.getByRole('button',{name:'重置实验'}).click();
  await expect(slider).toHaveValue('0');
  await page.getByLabel('自定义数组').fill('错误');
  await canvas.getByRole('button',{name:'运行实验'}).click();
  await expect(canvas.getByRole('alert')).toBeVisible();
  await page.getByLabel('自定义数组').fill('5, -1, 0, 5');
  await canvas.getByRole('button',{name:'运行实验'}).click();
  await expect(canvas.getByRole('button',{name:'暂停'})).toBeVisible();
  await canvas.getByRole('button',{name:'暂停'}).click();
  await page.getByRole('button',{name:'实验对比',exact:true}).click();
  await page.getByRole('button',{name:'运行比较'}).click();
  await expect(page.locator('.compare-visual')).toHaveCount(2);
  await page.getByRole('button',{name:'添加第三组'}).click();
  await page.getByRole('button',{name:'运行比较'}).click();
  await expect(page.locator('.compare-visual')).toHaveCount(3);
  await page.getByRole('button',{name:'移除第三组'}).click();
  await expect(page.getByLabel('实验 3 参数')).toHaveCount(0);
  await page.getByRole('button',{name:'Python 源码'}).click();
  await expect(page.locator('.active-code')).toBeVisible();
});

test('梯度下降在移动宽度切换轨迹和损失，并运行发散预设', async ({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.goto('/exhibits/gradient-descent');
  const canvas=page.getByRole('region',{name:'实验画布'});
  await expect(canvas.getByRole('button',{name:'开始播放'})).toBeVisible();
  await expect(canvas.getByRole('group',{name:'切换可视化'}).getByRole('button')).toHaveCount(2);
  await expect(page.getByRole('navigation',{name:'展品导航'})).toHaveCount(0);
  await canvas.getByRole('button',{name:'展开展品导航'}).click();
  await expect(page.getByRole('navigation',{name:'展品导航'})).toBeVisible();
  await canvas.getByRole('button',{name:'折叠展品导航'}).click();
  await canvas.getByRole('group',{name:'切换可视化'}).getByRole('button').last().click();
  await expect(canvas.locator('.canvas-figure svg')).toBeVisible();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.getByLabel('学习率').fill('1.8');
  await canvas.getByRole('button',{name:'运行实验'}).click();
  await expect(canvas.getByRole('button',{name:'暂停'})).toBeVisible();
  await canvas.getByRole('slider',{name:'实验时间轴'}).focus();
  await page.keyboard.press('End');
  await expect(canvas.getByRole('status')).toHaveText('实验已完成');
  await expect(canvas).toContainText('发散');
});

test('注意力可切换因果遮罩并查看 Query 分布', async ({page})=>{
  await page.goto('/exhibits/self-attention');
  const canvas=page.getByRole('region',{name:'实验画布'});
  await expect(canvas.getByRole('button',{name:'开始播放'})).toBeVisible();
  await canvas.getByRole('slider').focus();
  await page.keyboard.press('End');
  const attention=canvas.getByRole('button',{name:/注意力权重/});
  await attention.first().click();
  await expect(canvas.locator('.row-select')).not.toHaveCount(0);
  await canvas.locator('.row-select').last().click();
  await expect(canvas.locator('.row-select').last()).toHaveAttribute('aria-pressed','true');
  await page.getByLabel('Causal Mask').uncheck();
  await canvas.getByRole('button',{name:'运行实验'}).click();
  await expect(canvas.getByRole('button',{name:'暂停'})).toBeVisible();
  await canvas.getByRole('button',{name:'放大画布'}).click();
  await expect(page.getByRole('heading',{name:'实验参数'})).toHaveCount(0);
  await canvas.getByRole('button',{name:'退出画布放大'}).click();
  await expect(page.getByRole('heading',{name:'实验参数'})).toBeVisible();
});

test('实验导航与决策树并排显示使用布局断点的初始状态', async ({page}) => {
  for (const width of [685, 686, 1080, 1081]) {
    await page.setViewportSize({width, height: 900});
    await page.goto('/exhibits/decision-tree');
    const navigation = page.getByRole('navigation', {name: '展品导航'});
    await expect(navigation).toHaveCount(width >= 686 ? 1 : 0);
    await expect(page.getByRole('button', {name: '并排查看'})).toHaveAttribute('aria-pressed', String(width >= 1081));
  }
});

test('展馆按目录呈现学习顺序并支持目录筛选', async ({page, request})=>{
  await page.setViewportSize({width:390,height:844});
  const response = await request.get('/api/catalog');
  await expect(response).toBeOK();
  const catalog: Catalog = await response.json();
  for (const gallery of catalog.galleries) {
    await page.goto('/galleries/'+gallery.id);
    await expect(page.locator('.roadmap li a')).toHaveText(gallery.roadmap.map(id =>
      catalog.exhibits.find(item => item.id === id)!.title));
    await expect(page.locator('.exhibit-card h3')).toHaveText(catalog.exhibits
      .filter(item => item.gallery === gallery.id).map(item => item.title));
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  }
  await page.goto('/galleries/agent');
  await page.getByLabel('筛选算法').fill('不匹配');
  await expect(page.getByText('没有符合筛选条件的展品。')).toBeVisible();
  await page.getByLabel('筛选算法').fill('Agent 执行与决策');
  await expect(page.getByRole('heading',{name:'Agent 执行与决策'})).toBeVisible();
  await page.emulateMedia({colorScheme:'light'});
  await page.getByLabel('界面主题').selectOption('system');
  await expect(page.locator('html')).toHaveAttribute('data-theme','light');
});
