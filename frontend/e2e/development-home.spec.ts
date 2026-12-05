import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';

const wcag21AA = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(wcag21AA).analyze();
  expect(violations.filter(({ impact }) => impact === 'critical' || impact === 'serious')).toEqual(
    [],
  );
}

test('shows the A-01 sign-in screen with configured authentication options', async ({ page }) => {
  await page.goto('/login');
  await expect(page.getByRole('heading', { level: 1, name: 'Welcome back' })).toBeVisible();
  const logo = page.getByRole('img', { name: 'CHIETA', exact: true });
  await expect(logo).toBeVisible();
  await expect(logo).toHaveJSProperty('naturalWidth', 947);
  await expect(page.getByRole('textbox', { name: /Work email/ })).toBeVisible();
  await expect(page.getByLabel(/Password/)).toBeVisible();
  await expect(page.getByRole('checkbox', { name: /Remember this device/ })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Organisational sign-in not configured' })).toBeVisible();
  const password = page.getByLabel(/^Password/);
  const toggle = page.getByRole('button', { name: 'Show password' });
  const fieldBox = await password.boundingBox();
  const toggleBox = await toggle.boundingBox();
  expect(fieldBox).not.toBeNull();
  expect(toggleBox).not.toBeNull();
  expect(Math.abs(toggleBox!.y + toggleBox!.height / 2 - fieldBox!.y - fieldBox!.height / 2)).toBeLessThan(1);
  expect(toggleBox!.x + toggleBox!.width).toBeLessThanOrEqual(fieldBox!.x + fieldBox!.width);
  await password.fill('Synthetic-Example-42!');
  await toggle.click();
  await expect(password).toHaveAttribute('type', 'text');
  await expect(page.getByRole('button', { name: 'Hide password' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(password).toHaveAttribute('type', 'password');
  await expect(password).toHaveValue('Synthetic-Example-42!');
  await password.clear();
  await expectAccessible(page);
});

test('shows live FastAPI status through Vite and exposes developer tools', async ({ page }) => {
  await page.goto('/dev/status');
  await expect(page.getByRole('heading', { level: 1, name: 'CHIETA Data Lab' })).toBeVisible();
  await expect(page.getByText('Backend connected', { exact: true })).toBeVisible();
  await expect(page.getByText('CHIETA Data Lab API · v0.2.0', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: /open storybook/i })).toHaveAttribute(
    'href',
    'http://localhost:6006',
  );
  await expect(page.getByRole('link', { name: /open swagger ui/i })).toHaveAttribute(
    'href',
    'http://localhost:8000/docs',
  );
  await expectAccessible(page);
});

test('shows pending and offline states and recovers with a retry', async ({ page }) => {
  let releaseRequest!: () => void;
  let allowConnection = false;
  const pendingRequest = new Promise<void>((resolve) => {
    releaseRequest = resolve;
  });
  await page.route('**/api/v1/health', async (route) => {
    await pendingRequest;
    if (allowConnection) {
      await route.fulfill({
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'healthy',
          service: 'CHIETA Data Lab API',
          version: '0.2.0',
          environment: 'development',
        }),
      });
      return;
    }
    await route.fulfill({
      status: 503,
      contentType: 'application/problem+json',
      body: JSON.stringify({ status: 503, code: 'UNAVAILABLE', traceId: 'test-request-id' }),
    });
  });

  await page.goto('/dev/status');
  await expect(page.getByText('Checking API connection', { exact: true })).toBeVisible();
  releaseRequest();
  await expect(page.getByText('Backend unavailable', { exact: true })).toBeVisible();
  await expect(page.getByText('Reference test-request-id', { exact: true })).toBeVisible();
  allowConnection = true;
  await page.getByRole('button', { name: 'Retry API connection' }).click();
  await expect(page.getByText('Backend connected', { exact: true })).toBeVisible();
});

test('reflows at 320 px and supports keyboard skip navigation', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto('/dev/status');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Skip to main content' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
  await expect(page.getByText('Backend connected', { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await expectAccessible(page);
});

test('loads official branding in the responsive shell and mobile sign-in', async ({ page }) => {
  for (const width of [1440, 820, 320]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/dev/status');
    if (width === 320) {
      await expect(page.locator('.shell-sidebar')).toBeHidden();
      await page.goto('/login');
      const mobileLogo = page.getByRole('img', { name: 'CHIETA', exact: true });
      await expect(mobileLogo).toBeVisible();
      await expect(mobileLogo).toHaveJSProperty('naturalWidth', 947);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      continue;
    }
    const logo = page.locator('.shell-brand img');
    await expect(logo).toBeVisible();
    await expect(logo).toHaveJSProperty('naturalWidth', width === 820 ? 32 : 947);
    const image = await logo.boundingBox();
    const sidebar = await page.locator('.shell-sidebar').boundingBox();
    expect(image!.x + image!.width).toBeLessThanOrEqual(sidebar!.x + sidebar!.width);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
});

test('protects planned module routes and sends anonymous users to sign-in', async ({ page }) => {
  await page.route('**/api/v1/auth/session', (route) =>
    route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify({ status: 'anonymous', roles: [] }),
    }),
  );
  await page.goto('/missing');
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
});

test('switches themes and restores the last preference after reload', async ({ page }) => {
  await page.goto('/dev/status');
  const theme = page.getByRole('combobox', { name: 'Theme', exact: true });
  await theme.selectOption('dark');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.getByText('Backend connected', { exact: true })).toBeVisible();
  await expectAccessible(page);
  await theme.selectOption('high-contrast');
  await page.reload();
  await expect(theme).toHaveValue('high-contrast');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'high-contrast');
  await expectAccessible(page);
});
