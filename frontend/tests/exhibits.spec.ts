import { expect, test } from '@playwright/test';

const exhibits = [
  'sorting','graph-search','dynamic-programming','gradient-descent','k-means','decision-tree','pca','mlp','cnn','rnn',
  'bpe','self-attention','transformer','kv-cache','sft','ppo','dpo','grpo','rag','agent-loop',
  'svm','normalization','rope','llm-sampling','q-learning','agent-memory',
];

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
});

test('SVM 编辑类别及坐标，再查看 RBF 的支持向量和预测', async ({page})=>{
  await page.goto('/exhibits/svm');
  await page.getByLabel('实验预设').selectOption('XOR · RBF');
  await page.getByText('散点编辑器',{exact:true}).click();
  const input = page.getByLabel('二维标注样本');
  const before = await input.inputValue();
  await page.getByLabel('数据类别').selectOption('1');
  await page.locator('.points-editor').click({position:{x:20,y:20}});
  await expect(input).toHaveValue(/ 1$/);
  const withPoint = await input.inputValue();
  expect(withPoint.split('\n')).toHaveLength(9);
  await page.getByRole('button',{name:'移动',exact:true}).click();
  await page.locator('.points-editor circle').last().click();
  await page.locator('.points-editor').click({position:{x:40,y:25}});
  await expect(input).not.toHaveValue(withPoint);
  await page.getByRole('button',{name:'删除',exact:true}).click();
  await page.locator('.points-editor circle').last().click();
  await expect(input).toHaveValue(before);
  const lab = page.getByRole('region',{name:'实验画布'});
  await lab.getByRole('button',{name:'运行实验'}).click();
  await expect(lab.getByRole('button',{name:'暂停'})).toBeVisible();
  await lab.getByRole('slider').press('End');
  await expect(lab.getByRole('img',{name:/边界及间隔/})).toBeVisible();
  await lab.getByRole('button',{name:'逐点预测与 Hinge Loss'}).click();
  await expect(lab.locator('tbody tr')).toHaveCount(8);
});

test('归一化推理与 RoPE 的参数会改变真实画布', async ({page})=>{
  await page.goto('/exhibits/normalization');
  const lab = page.getByRole('region',{name:'实验画布'});
  await expect(lab.getByRole('button',{name:'开始播放'})).toBeVisible();
  await page.getByLabel('BatchNorm 阶段').selectOption('inference');
  await lab.getByRole('button',{name:'运行实验'}).click();
  await expect(lab.getByRole('button',{name:'暂停'})).toBeVisible();
  await lab.getByRole('slider').press('Home');
  await lab.getByRole('button',{name:'下一步'}).click();
  await expect(lab).toContainText('每个特征使用冻结运行统计量');
  await lab.getByRole('button',{name:'BatchNorm 归约统计量'}).click();
  await expect(lab.locator('tbody')).toContainText('F0');

  await page.goto('/exhibits/rope');
  await expect(lab.getByRole('button',{name:'开始播放'})).toBeVisible();
  await page.getByLabel('观察分量对').fill('2');
  await lab.getByRole('button',{name:'运行实验'}).click();
  await expect(lab.getByRole('img',{name:'第 2 对向量旋转'})).toBeVisible();
  await lab.getByRole('slider').press('End');
  await expect(lab.getByRole('img',{name:'相对位置与 RoPE 点积'})).toBeVisible();
});

test('Q-Learning 用地图画笔，Agent Memory 用输入和预算构建上下文', async ({page})=>{
  await page.goto('/exhibits/q-learning');
  const lab = page.getByRole('region',{name:'实验画布'});
  await expect(lab.getByRole('button',{name:'开始播放'})).toBeVisible();
  await page.getByText('网格编辑器',{exact:true}).click();
  await page.getByLabel('地图画笔').selectOption('G');
  await page.getByRole('button',{name:/地图第 1 行第 2 列/}).click();
  await lab.getByRole('button',{name:'运行实验'}).click();
  await expect(lab.getByRole('button',{name:'暂停'})).toBeVisible();
  await lab.getByRole('slider').press('End');
  await expect(lab.getByRole('img',{name:/训练回报/})).toBeVisible();
  await lab.getByRole('button',{name:/Q-Table/}).click();
  await expect(lab.getByRole('table',{name:/Q-Table/})).toBeVisible();

  await page.goto('/exhibits/agent-memory');
  await expect(lab.getByRole('button',{name:'开始播放'})).toBeVisible();
  await page.getByLabel('记忆事件').fill('事实|hours|5|0|ten');
  await page.getByLabel('Context Window Budget').fill('8');
  await lab.getByRole('button',{name:'运行实验'}).click();
  await expect(lab.getByRole('button',{name:'暂停'})).toBeVisible();
  await lab.getByRole('slider').press('End');
  await expect(lab.locator('pre')).toContainText('hours: ten');
});
