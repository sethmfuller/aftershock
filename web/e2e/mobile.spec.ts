import { test, expect, type Page } from '@playwright/test';

const tabs = (page: Page) => page.locator('nav[aria-label=Sections]');
const current = (page: Page) => tabs(page).locator('[aria-current=page]');

// Playwright has no swipe call, so send real touch events through the browser.
async function swipe(page: Page, from: [number, number], to: [number, number]) {
  const cdp = await page.context().newCDPSession(page);
  const send = (type: 'touchStart' | 'touchMove' | 'touchEnd', p: [number, number] | null) =>
    cdp.send('Input.dispatchTouchEvent', { type, touchPoints: p ? [{ x: p[0], y: p[1] }] : [] });
  await send('touchStart', from);
  for (let i = 1; i <= 6; i++) await send('touchMove', [from[0] + ((to[0] - from[0]) * i) / 6, from[1] + ((to[1] - from[1]) * i) / 6]);
  await send('touchEnd', null);
}

test('shows one pane at a time with a bottom tab bar', async ({ page }) => {
  await page.goto('/?event=e1');
  await expect(tabs(page)).toBeVisible();
  await expect(current(page)).toHaveText('Reaction');
  await expect(page.locator('.card').first()).toBeHidden();
  await tabs(page).getByText('Events').click();
  await expect(page.locator('.card').first()).toBeVisible();
  await expect(page).toHaveURL(/tab=events/);
});

test('picking an event jumps to the reaction pane', async ({ page }) => {
  await page.goto('/?event=e1&tab=events');
  await page.locator('.card', { hasText: 'tariffs' }).click();
  await expect(current(page)).toHaveText('Reaction');
  await expect(page.locator('section.panel h2')).toHaveText('US announces sweeping tariffs');
});

test('the selected-country bar opens the country pane', async ({ page }) => {
  await page.goto('/?event=e1&sel=JP');
  const bar = page.locator('.picked');
  await expect(bar).toContainText('Japan');
  await bar.click();
  await expect(current(page)).toHaveText('Country');
  await expect(page.locator('aside').last().locator('h2')).toHaveText('Japan');
  await expect(bar).toBeHidden();
});

test('the page never scrolls sideways', async ({ page }) => {
  for (const q of ['', '&view=tiles', '&view=compare', '&view=patterns', '&zoom=1&sel=JP', '&tab=events', '&tab=country']) {
    await page.goto('/?event=e1' + q);
    await expect(page.locator('nav[aria-label=Sections]')).toBeVisible();
    await page.waitForTimeout(300);
    const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(over, `overflow for "${q}"`).toBeLessThanOrEqual(0);
  }
});

test('the map and tiles fit and scroll sideways inside their own box', async ({ page }) => {
  await page.goto('/?event=e1');
  expect(await page.locator('.scroll').evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true);
  await page.getByRole('button', { name: 'Tiles' }).click();
  expect(await page.locator('.wrap').evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true);
});

test('buttons are large enough to tap', async ({ page }) => {
  await page.goto('/?event=e1');
  for (const name of ['Event day', '+1 day', 'World map', 'Vs normal']) {
    const box = await page.locator('.controls').getByRole('button', { name, exact: true }).boundingBox();
    expect(box!.height, name).toBeGreaterThanOrEqual(43);
  }
  expect((await tabs(page).locator('button').first().boundingBox())!.height).toBeGreaterThanOrEqual(48);
});

test('swiping left and right moves between panes', async ({ page }) => {
  await page.goto('/?event=e1');
  await expect(current(page)).toHaveText('Reaction');
  // Start on the headline area (not on the map, which scrolls sideways itself).
  await swipe(page, [320, 150], [60, 160]);
  await expect(current(page)).toHaveText('Country');
  await swipe(page, [60, 200], [330, 210]);
  await expect(current(page)).toHaveText('Reaction');
  await swipe(page, [60, 200], [330, 210]);
  await expect(current(page)).toHaveText('Events');
  await swipe(page, [60, 200], [330, 210]); // already first: stays
  await expect(current(page)).toHaveText('Events');
});

test('swiping on the map scrolls it and does not change pane', async ({ page }) => {
  await page.goto('/?event=e1');
  const box = (await page.locator('.scroll').boundingBox())!;
  await swipe(page, [box.x + 300, box.y + 80], [box.x + 40, box.y + 85]);
  await expect(current(page)).toHaveText('Reaction');
});

test('a mostly vertical drag does not change pane', async ({ page }) => {
  await page.goto('/?event=e1');
  await swipe(page, [200, 500], [100, 150]);
  await expect(current(page)).toHaveText('Reaction');
});

test('search works on a phone', async ({ page }) => {
  await page.goto('/?event=e1&tab=events');
  await page.getByLabel('Search events').fill('anthropic');
  await expect(page.locator('.card').first()).toContainText(/anthropic/i);
  await expect(page.locator('.card')).not.toHaveCount(0);
});

test('pinching the map zooms it, and World view resets it', async ({ page }) => {
  await page.goto('/?event=e1');
  const scene = page.locator('g.scene');
  await expect(page.locator('path[role=button]').first()).toBeVisible();
  const scale = () => scene.evaluate((el) => new DOMMatrix(getComputedStyle(el).transform).a);
  expect(await scale()).toBeCloseTo(1, 1);
  // Bring the map above the fixed bottom bars first, or the touches land on them.
  await page.locator('.map').evaluate((el) => el.scrollIntoView({ block: 'start' }));
  await expect.poll(async () => (await page.locator('.map').boundingBox())!.y).toBeLessThan(40);
  const box = (await page.locator('.map').boundingBox())!;
  const cx = box.x + box.width / 2, cy = box.y + 100;
  const cdp = await page.context().newCDPSession(page);
  const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', half: number) =>
    cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x: cx - half, y: cy, id: 1 }, { x: cx + half, y: cy, id: 2 }] });
  await touch('touchStart', 30);
  for (let h = 40; h <= 120; h += 20) await touch('touchMove', h);
  await touch('touchEnd', 0);
  await expect.poll(scale).toBeGreaterThan(2);
  await page.getByRole('button', { name: 'World view' }).click();
  await expect.poll(scale).toBeCloseTo(1, 1);
});

test('the replay plays on a phone and dragging the trace does not change pane', async ({ page }) => {
  await page.goto('/?event=e1');
  const slider = page.getByRole('slider', { name: 'Day shown on the map' });
  await slider.scrollIntoViewIfNeeded();
  await page.getByRole('button', { name: 'Play replay' }).click();
  await expect.poll(async () => Number(await slider.getAttribute('aria-valuenow'))).toBeGreaterThanOrEqual(2);
  await page.getByRole('button', { name: 'Pause replay' }).click();
  await expect(page.locator('.picked')).toContainText('Japan');
  const box = (await slider.boundingBox())!;
  await swipe(page, [box.x + box.width - 20, box.y + 30], [box.x + 40, box.y + 34]);
  await expect(current(page)).toHaveText('Reaction');
});

test('the patterns table scrolls inside its own box', async ({ page }) => {
  await page.goto('/?event=e1&view=patterns');
  await expect(page.locator('.pat tbody tr')).toHaveCount(23);
  expect(await page.locator('.pat .wrap').evaluate((el) => el.scrollWidth > el.clientWidth)).toBe(true);
});
