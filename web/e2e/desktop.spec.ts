import { test, expect } from '@playwright/test';

const TARIFFS = 'US announces sweeping tariffs';
const centre = (page: import('@playwright/test').Page) => page.locator('section.panel');
const country = (page: import('@playwright/test').Page) => page.locator('aside').last();

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => { Object.defineProperty(Navigator.prototype, 'share', { value: undefined, configurable: true }); });
});

test('loads the list, the headline and a map of countries', async ({ page }) => {
  await page.goto('/');
  await expect.poll(() => page.locator('.card').count()).toBeGreaterThanOrEqual(8);
  await expect(centre(page).locator('h2')).not.toBeEmpty();
  await expect(page.locator('path[role=button]')).toHaveCount(23);
  await expect(page.locator('nav[aria-label=Sections]')).toBeHidden();
});

test('the centre panel scrolls on its own', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('path[role=button]').first()).toBeVisible();
  const r = await centre(page).evaluate((el) => {
    el.scrollTop = 300;
    return { scrollable: el.scrollHeight > el.clientHeight, top: el.scrollTop };
  });
  expect(r.scrollable).toBe(true);
  expect(r.top).toBeGreaterThan(0);
});

test('the address follows the view and a deep link restores it', async ({ page }) => {
  await page.goto('/?event=e2&sel=de&win=2&view=tiles&mode=raw');
  await expect(country(page).locator('h2')).toHaveText('Germany');
  await expect(page).toHaveURL(/sel=DE/);
  await expect(page.getByRole('button', { name: '+1 week' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: 'Tiles' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: '% move' })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'World map' }).click();
  await page.getByRole('button', { name: 'Event day' }).click();
  await expect(page).not.toHaveURL(/view=tiles/);
  await expect(page).not.toHaveURL(/win=/);
});

test('picking a country on the map zooms and updates the panel', async ({ page }) => {
  await page.goto('/?event=e1');
  await page.locator('path[aria-label^="United States"]').click();
  await expect(country(page).locator('h2')).toHaveText('United States');
  await expect(page).toHaveURL(/zoom=1/);
  await page.getByRole('button', { name: 'World view' }).click();
  await expect(page).not.toHaveURL(/zoom=1/);
});

test('hovering a country shows its name and value', async ({ page }) => {
  await page.goto('/?event=e1');
  // Retry the hover: under load it can fire before the map has attached its handlers.
  await expect(async () => {
    await page.locator('path[aria-label^="United States"]').hover();
    await expect(page.locator('.hover')).toContainText('United States', { timeout: 1000 });
  }).toPass({ timeout: 10_000 });
});

test('country dropdown switches country', async ({ page }) => {
  await page.goto('/?event=e1');
  await page.getByLabel('Jump to country').selectOption('FR');
  await expect(country(page).locator('h2')).toHaveText('France');
  await expect(page).toHaveURL(/sel=FR/);
});

test('keys: j/k step through events, 1-4 pick the window, ? toggles tips', async ({ page }) => {
  await page.goto('/?event=e2');
  await expect(centre(page).locator('h2')).toHaveText(TARIFFS);
  await page.keyboard.press('j');
  await expect(page).toHaveURL(/event=e1/);
  await page.keyboard.press('3');
  await expect(page).toHaveURL(/win=2/);
  await page.keyboard.press('k');
  await expect(page).toHaveURL(/event=e2/);
  await expect(page).not.toHaveURL(/win=/); // a new event starts at the event day
  const tips = page.getByRole('button', { name: 'Help tips' });
  const before = await tips.getAttribute('aria-pressed');
  await page.keyboard.press('?');
  expect(await tips.getAttribute('aria-pressed')).not.toBe(before);
});

test('windows without data are disabled and 1-4 keys skip them', async ({ page }) => {
  // Make +1 month empty for this event whatever the live data says (it fills in as days pass).
  await page.route('**/data/events/e8.json', async (route) => {
    const res = await route.fetch();
    const body = await res.json();
    for (const c of body.countries) { c.moves[3] = null; c.z[3] = null; }
    await route.fulfill({ response: res, json: body });
  });
  await page.goto('/?event=e8');
  await expect(page.getByRole('button', { name: '+1 month' })).toBeDisabled();
  await page.keyboard.press('4');
  await expect(page).not.toHaveURL(/win=3/);
});

test('search and category chips filter the event list', async ({ page }) => {
  await page.goto('/');
  const search = page.getByLabel('Search events');
  await search.fill('tariff');
  await expect(page.locator('.card')).toHaveCount(1);
  await expect(page.locator('.card')).toContainText(TARIFFS);
  await search.fill('zzzz');
  await expect(page.locator('.card')).toHaveCount(0);
  await expect(page.getByText('No events match')).toBeVisible();
  await search.fill('');
  await page.getByRole('button', { name: 'Policy', exact: true }).click();
  await expect(page.locator('.card').first()).toBeVisible();
  const cats = await page.locator('.card .meta > span:last-child').allTextContents();
  expect(cats.length).toBeGreaterThan(0);
  expect(cats.every((c) => c === 'Policy')).toBe(true);
});

test('typing in search does not trigger the keyboard shortcuts', async ({ page }) => {
  await page.goto('/?event=e2');
  await page.getByLabel('Search events').fill('jk1234?');
  await expect(page).toHaveURL(/event=e2/);
  await expect(page).not.toHaveURL(/win=/);
});

test('the legend shows nine shades and the step sizes', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('.legend i')).toHaveCount(9);
  await expect(page.locator('.legnote')).toContainText('0.3x, 1x, 2x, 3x');
  await page.getByRole('button', { name: '% move' }).click();
  await expect(page.locator('.legnote')).toContainText('0.5%, 1.5%, 3%, 5%');
});

test('changing event scrolls the centre panel back to the top', async ({ page }) => {
  await page.goto('/?event=e1');
  await expect(page.locator('path[role=button]').first()).toBeVisible();
  await centre(page).evaluate((el) => { el.scrollTop = 400; });
  await page.locator('.card').first().click();
  await expect.poll(() => centre(page).evaluate((el) => el.scrollTop)).toBe(0);
});

test('share copies the link when the share sheet is not available', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.goto('/?event=e2');
  await page.getByRole('button', { name: 'Share', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Link copied' })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('event=e2');
});

test('shows an error with a retry when the data cannot be loaded', async ({ page }) => {
  let fail = true;
  await page.route('**/data/events.json', (route) => (fail ? route.fulfill({ status: 500 }) : route.continue()));
  await page.goto('/');
  await expect(page.getByRole('alert')).toContainText('Could not load');
  fail = false;
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.locator('.card').first()).toBeVisible();
});

test('the country panel shows the currency against the dollar, and a note for the US', async ({ page, request }) => {
  // Pull requests test against the live site's published data; skip until that data carries currency.
  const published = await (await request.get('/data/events/e1/JP.json')).json();
  test.skip(!published.currency, 'the data in use has no currency field yet');
  await page.goto('/?event=e1&sel=jp');
  await expect(country(page).getByText('JPY against the US dollar')).toBeVisible();
  await expect(country(page).getByText('A rise means the currency strengthened', { exact: false })).toBeVisible();
  await page.goto('/?event=e1&sel=us');
  await expect(country(page).getByText('no exchange rate to show', { exact: false })).toBeVisible();
});

test('a contributor\'s "pts" never wraps onto its own line', async ({ page }) => {
  await page.goto('/?event=e1&sel=jp');
  await country(page).locator('summary', { hasText: 'Biggest contributors' }).click();
  const pts = country(page).locator('.player .pts').first();
  await expect(pts).toBeVisible();
  const lineHeight = await pts.evaluate((el) => parseFloat(getComputedStyle(el).lineHeight) || el.getBoundingClientRect().height);
  const height = await pts.evaluate((el) => el.getBoundingClientRect().height);
  expect(height).toBeLessThanOrEqual(lineHeight * 1.2);
});

test('why it moved, contributors and sources start collapsed and open on click', async ({ page }) => {
  await page.goto('/?event=e1&sel=jp');
  for (const name of ['Why it moved', 'Biggest contributors', 'Sources']) {
    const fold = country(page).locator('details.fold', { has: page.locator('summary', { hasText: name }) });
    await expect(fold).toBeVisible();
    await expect(fold).not.toHaveAttribute('open', '');
    await fold.locator('summary').click();
    await expect(fold).toHaveAttribute('open', '');
    await fold.locator('summary').click();
    await expect(fold).not.toHaveAttribute('open', '');
  }
  // picking another country keeps the choice the reader made (here: Sources open)
  await country(page).locator('summary', { hasText: 'Sources' }).click();
  await country(page).locator('select').selectOption('KR');
  await expect(country(page).locator('h2')).toHaveText('South Korea');
  await expect(country(page).locator('details.fold', { has: page.locator('summary', { hasText: 'Sources' }) })).toHaveAttribute('open', '');
  await expect(country(page).locator('details.fold', { has: page.locator('summary', { hasText: 'Why it moved' }) })).not.toHaveAttribute('open', '');
});

test('the map zooms with the buttons and with ctrl+wheel, and World view resets it', async ({ page }) => {
  await page.goto('/?event=e1');
  const scene = page.locator('g.scene');
  await expect(page.locator('path[role=button]').first()).toBeVisible();
  const scale = async () => scene.evaluate((el) => new DOMMatrix(getComputedStyle(el).transform).a);
  await expect.poll(scale).toBeCloseTo(1, 2);
  await page.getByRole('button', { name: 'Zoom in' }).click();
  await expect.poll(scale).toBeGreaterThan(1.5);
  await page.getByRole('button', { name: 'Zoom out' }).click();
  await expect.poll(scale).toBeCloseTo(1, 1);
  const box = (await page.locator('.map .inner').boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.keyboard.down('Control');
  await page.mouse.wheel(0, -300);
  await page.keyboard.up('Control');
  await expect.poll(scale).toBeGreaterThan(1.5);
  await page.getByRole('button', { name: 'World view' }).click();
  await expect.poll(scale).toBeCloseTo(1, 1);
});

test('the portfolio lens weights countries, shows the result and keeps the mix in the address', async ({ page }) => {
  await page.goto('/?event=e1');
  const lens = page.locator('details.lens');
  await lens.locator('summary').click();
  await lens.getByLabel('Add a country').selectOption({ label: 'Japan' });
  await lens.getByLabel('Add a country').selectOption({ label: 'United States' });
  await expect(page).toHaveURL(/pf=JP%3A100%2CUS%3A/);
  await lens.getByLabel('Weight for Japan').fill('75');
  await lens.getByLabel('Weight for Japan').dispatchEvent('change');
  await lens.getByLabel('Weight for United States').fill('25');
  await lens.getByLabel('Weight for United States').dispatchEvent('change');
  await expect(lens.locator('.share').first()).toHaveText('75%');
  const jp = await page.evaluate(async () => (await (await fetch('/data/events/e1.json')).json()).countries.find((c: { code: string }) => c.code === 'JP').moves[0]);
  const us = await page.evaluate(async () => (await (await fetch('/data/events/e1.json')).json()).countries.find((c: { code: string }) => c.code === 'US').moves[0]);
  const want = 0.75 * jp + 0.25 * us;
  const shown = await lens.locator('.wins .w.on .big').innerText();
  expect(Math.abs(parseFloat(shown) - want)).toBeLessThan(0.01);
  await page.reload();
  await expect(lens.getByLabel('Weight for Japan')).toHaveValue('75');
  await lens.getByRole('button', { name: 'Clear' }).click();
  await expect(page).not.toHaveURL(/pf=/);
});

test('compare shows one country across every event and a row opens that event', async ({ page }) => {
  await page.goto('/?event=e1&sel=JP&view=compare');
  const rows = page.locator('.cmp li .row');
  await expect.poll(() => rows.count()).toBeGreaterThanOrEqual(13);
  await expect(page.locator('.cmp .sum')).toContainText('Japan');
  await expect(page.locator('.cmp .sum')).toContainText(/fell in \d+ of \d+ events/);
  await expect(page.locator('section.panel .legend')).toHaveCount(0);
  // Same number as the data for the open event.
  const jp = await page.evaluate(async () => (await (await fetch('/data/events/e1.json')).json()).countries.find((c: { code: string }) => c.code === 'JP').z[0]);
  const open = page.locator('.cmp .row.on .val');
  expect(Math.abs(parseFloat((await open.innerText()).replace('x', '')) - jp)).toBeLessThan(0.06);
  // Another country, then another event.
  await page.locator('.cmp select').selectOption({ label: 'Germany' });
  await expect(page.locator('.cmp .sum')).toContainText('Germany');
  await expect(page).toHaveURL(/sel=DE/);
  await rows.nth(1).click();
  await expect(page.locator('.cmp .row.on')).toHaveCount(1);
  await expect(page).toHaveURL(/view=compare/);
  await page.getByRole('button', { name: 'World map' }).click();
  await expect(page).not.toHaveURL(/view=/);
});

test('compare can use the portfolio mix', async ({ page }) => {
  await page.goto('/?event=e1&view=compare&pf=JP:50,US:50&cmp=mix');
  await expect(page.locator('.cmp .sum')).toContainText('Your portfolio');
  await expect(page.locator('.cmp select')).toHaveValue('__mix');
  await page.locator('.cmp select').selectOption({ label: 'France' });
  await expect(page.locator('.cmp .sum')).toContainText('France');
  await expect(page).not.toHaveURL(/cmp=mix/);
  await expect(page).toHaveURL(/pf=/);
});
