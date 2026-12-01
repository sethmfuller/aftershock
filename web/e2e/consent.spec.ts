import { test, expect } from '@playwright/test';

// A first-time visitor: nothing saved.
test.use({ storageState: { cookies: [], origins: [] } });

const GA = /googletagmanager\.com\/gtag\/js/;

test('first visit shows the notice and loads no analytics', async ({ page }) => {
  const requests: string[] = [];
  page.on('request', (r) => requests.push(r.url()));
  await page.goto('/');
  await expect(page.getByRole('region', { name: 'Cookie notice' })).toBeVisible();
  await page.waitForTimeout(500);
  expect(requests.filter((u) => GA.test(u))).toEqual([]);
});

test('declining hides the notice, loads nothing and is remembered', async ({ page }) => {
  const requests: string[] = [];
  page.on('request', (r) => requests.push(r.url()));
  await page.goto('/');
  await page.getByRole('button', { name: 'Decline' }).click();
  await expect(page.getByRole('region', { name: 'Cookie notice' })).toBeHidden();
  await page.reload();
  await expect(page.locator('path[role=button]').first()).toBeVisible();
  await expect(page.getByRole('region', { name: 'Cookie notice' })).toBeHidden();
  expect(requests.filter((u) => GA.test(u))).toEqual([]);
});

test('accepting loads the Google tag, now and on later visits', async ({ page }) => {
  await page.route(GA, (route) => route.fulfill({ contentType: 'text/javascript', body: '' }));
  const requests: string[] = [];
  page.on('request', (r) => requests.push(r.url()));
  await page.goto('/');
  await page.getByRole('button', { name: 'Accept' }).click();
  await expect(page.getByRole('region', { name: 'Cookie notice' })).toBeHidden();
  await expect.poll(() => requests.filter((u) => GA.test(u)).length).toBe(1);
  expect(requests.find((u) => GA.test(u))).toContain('G-TT2HC7KF35');
  await page.reload();
  await expect.poll(() => requests.filter((u) => GA.test(u)).length).toBe(2);
  await expect(page.getByRole('region', { name: 'Cookie notice' })).toBeHidden();
});
