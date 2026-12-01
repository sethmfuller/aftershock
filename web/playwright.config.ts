import { defineConfig, devices } from '@playwright/test';

// Runs against the public (static) build, so it needs the exported data in static/data
// (scripts/export_static.py). Set PW_CHROME to use an installed Chromium-based browser instead of
// Playwright's own download (for example Brave or Chrome).
const executablePath = process.env.PW_CHROME || undefined;
// Every test starts with the analytics notice already declined so it never covers the page; consent.spec.ts clears this.
const declined = { cookies: [], origins: [{ origin: 'http://localhost:4174', localStorage: [{ name: 'aftershock.analytics', value: 'denied' }] }] };
const use = { launchOptions: { executablePath }, storageState: declined };

export default defineConfig({
  testDir: 'e2e',
  fullyParallel: true,
  retries: 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : [['list']],
  webServer: {
    // CI builds in its own step first and sets SKIP_BUILD.
    command: `${process.env.SKIP_BUILD ? '' : 'npm run build:public && '}node e2e/serve.mjs 4174`,
    url: 'http://localhost:4174',
    reuseExistingServer: !process.env.CI,
    timeout: 180_000
  },
  use: { baseURL: 'http://localhost:4174', trace: 'retain-on-failure', ...use },
  projects: [
    { name: 'desktop', testMatch: /(desktop|consent)\.spec\.ts/, use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 }, ...use } },
    { name: 'mobile', testMatch: /mobile\.spec\.ts/, use: { ...devices['Pixel 5'], ...use } }
  ]
});
