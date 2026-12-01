import { expect, test } from '@playwright/test';

test('本地图像合入当前草稿，重置会取消旧解码且画布放大会保留草稿', async ({page}) => {
  await page.addInitScript(() => {
    window.createImageBitmap = new Proxy(window.createImageBitmap, {
      async apply(decode, owner, args) {
        const [file] = args;
        if (!(file instanceof File)) return Reflect.apply(decode, owner, args);
        document.documentElement.dataset.decoding = file.name;
        await new Promise<void>(resolve => window.addEventListener(file.name, () => resolve(), {once: true}));
        const bitmap = await Reflect.apply(decode, owner, args);
        document.documentElement.dataset.decoded = file.name;
        return bitmap;
      },
    });
  });
  await page.goto('/exhibits/cnn');
  await expect(page.getByRole('button', {name: '开始播放'})).toBeVisible();

  const input = page.getByLabel('从本地图像读取');
  const matrix = page.getByLabel('输入矩阵或本地图像');
  const seed = page.getByLabel('随机种子');
  const stride = page.getByLabel('Stride', {exact: true});
  const reset = page.getByRole('button', {name: '恢复默认参数'});
  const defaultMatrix = await matrix.inputValue();
  const html = page.locator('html');
  const [black, white] = await page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 2;
    const context = canvas.getContext('2d')!;
    return ['#000', '#fff'].map(color => {
      context.fillStyle = color;
      context.fillRect(0, 0, 2, 2);
      return canvas.toDataURL().split(',')[1];
    });
  });

  await input.setInputFiles({name: 'older.png', mimeType: 'image/png', buffer: Buffer.from(black, 'base64')});
  await expect(html).toHaveAttribute('data-decoding', 'older.png');
  await input.setInputFiles({name: 'latest.png', mimeType: 'image/png', buffer: Buffer.from(white, 'base64')});
  await expect(html).toHaveAttribute('data-decoding', 'latest.png');
  await seed.fill('43');
  await stride.fill('2');

  await page.evaluate(() => window.dispatchEvent(new Event('latest.png')));
  await expect(matrix).toHaveValue(/^1 1 /);
  await expect(seed).toHaveValue('43');
  await expect(stride).toHaveValue('2');

  await page.evaluate(() => window.dispatchEvent(new Event('older.png')));
  await expect(html).toHaveAttribute('data-decoded', 'older.png');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await expect(matrix).toHaveValue(/^1 1 /);

  await reset.click();
  await expect(matrix).toHaveValue(defaultMatrix);
  await input.setInputFiles({name: 'reset.png', mimeType: 'image/png', buffer: Buffer.from(black, 'base64')});
  await expect(html).toHaveAttribute('data-decoding', 'reset.png');
  await stride.fill('2');
  await reset.click();
  await page.evaluate(() => window.dispatchEvent(new Event('reset.png')));
  await expect(html).toHaveAttribute('data-decoded', 'reset.png');
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await expect(matrix).toHaveValue(defaultMatrix);
  await expect(stride).toHaveValue('1');

  await input.setInputFiles({name: 'zoom.png', mimeType: 'image/png', buffer: Buffer.from(white, 'base64')});
  await expect(html).toHaveAttribute('data-decoding', 'zoom.png');
  await page.getByRole('button', {name: '放大画布'}).click();
  await expect(page.getByRole('heading', {name: '实验参数'})).toHaveCount(0);
  await page.evaluate(() => window.dispatchEvent(new Event('zoom.png')));
  await expect(html).toHaveAttribute('data-decoded', 'zoom.png');
  await page.getByRole('button', {name: '退出画布放大'}).click();
  await expect(matrix).toHaveValue(/^1 1 /);
});
