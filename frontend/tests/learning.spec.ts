import { expect, test } from '@playwright/test';

test('学习路径的顺序、标记及 V1 本地偏好兼容', async ({page})=>{
  await page.addInitScript(()=>{
    if (!localStorage.getItem('algorithm-museum-v1')) {
      localStorage.setItem('algorithm-museum-v1',JSON.stringify({state:{
        theme:'light', favorites:['transformer'], recent:['transformer'],
        experiments:{transformer:{params:{layers:1},seed:73}},
      },version:0}));
    }
  });
  await page.setViewportSize({width:390,height:844});
  await page.goto('/learning');
  const paths = page.locator('.learning-card');
  await expect(paths).toHaveCount(4);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await expect(page.locator('html')).toHaveAttribute('data-theme','light');
  const llm = page.getByRole('region',{name:'大语言模型原理与后训练'});
  await expect(llm.locator('li a').first()).toHaveAttribute('href','/exhibits/bpe');
  await llm.getByRole('checkbox',{name:'标记已学 Transformer 解码器',exact:true}).check();
  await expect(llm.getByRole('progressbar')).toHaveAttribute('value','1');
  await page.reload();
  await expect(llm.getByRole('checkbox',{name:'标记已学 Transformer 解码器',exact:true})).toBeChecked();
  await llm.getByRole('link',{name:'Transformer 解码器',exact:true}).click();
  await expect(page.getByLabel('随机种子')).toHaveValue('73');
  await expect(page.getByRole('button',{name:'已收藏'})).toBeVisible();
  await expect(page.getByRole('button',{name:'开始播放'})).toBeVisible();
});

test('详情页呈现四种算法关联和学习顺序，链接可进入实验', async ({page})=>{
  await page.goto('/exhibits/agent-memory');
  const relations = page.locator('.related-learning');
  await relations.getByText('相关算法与学习顺序').click();
  await expect(relations.locator('dt')).toHaveText(['前置知识','后续进阶','同类对比','相关应用技术']);
  await expect(relations.getByRole('heading',{name:'推荐学习顺序'})).toBeVisible();
  await relations.getByRole('link',{name:'AI Agent 与智能体系统'}).click();
  await expect(page).toHaveURL(/learning#agent-systems$/);
  await page.getByRole('region',{name:'AI Agent 与智能体系统'}).getByRole('link',{name:'RAG',exact:false}).click();
  await expect(page).toHaveURL(/exhibits\/rag$/);
  await expect(page.getByRole('heading',{name:/检索到了内容/})).toBeVisible();
});
