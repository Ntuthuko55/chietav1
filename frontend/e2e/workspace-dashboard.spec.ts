import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import {
  syntheticDocuments,
  syntheticPerformance,
  syntheticWorkspace,
} from '../src/modules/workspace/workspace.fixtures';

test('workspace shows document statuses, filters and a responsive performance summary', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.route('**/api/v1/**', (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace('/api/v1', '');
    let body: unknown = {};
    if (path === '/auth/session')
      body = { status: 'authenticated', display_name: 'Synthetic Reviewer', roles: ['Data Owner'] };
    else if (path === '/me/profile') body = syntheticWorkspace;
    else if (path === '/me/role-contexts') body = [];
    else if (path === '/me/permissions') body = { permissions: syntheticWorkspace.permissions };
    else if (path === '/me/preferences')
      body = { theme: 'light', text_size: 100, reduced_motion: true, colour_blind_safe: false };
    else if (path === '/navigation') body = { items: [] };
    else if (path === '/notifications') body = { items: [], unread_count: 0 };
    else if (path === '/reporting/context')
      body = {
        status: 'selected',
        financial_year: { id: 'year', label: 'FY 2026/27' },
        reporting_period: { id: 'period', code: 'Q1', label: 'Quarter 1' },
      };
    else if (path === '/reporting/financial-years' || path === '/reporting/periods') body = [];
    else if (path === '/workspace/summary') body = syntheticWorkspace;
    else if (path === '/workspace/tasks') {
      const status = url.searchParams.get('status');
      const items =
        status === 'rejected'
          ? syntheticDocuments.items.filter((item) => item.status === 'rejected')
          : syntheticDocuments.items;
      body = { ...syntheticDocuments, items, total: items.length };
    } else if (path === '/performance/overview/options')
      body = { financial_years: ['FY 2026/27'], periods: ['Q1'], origins: ['SYNTHETIC'] };
    else if (path === '/performance/overview') body = syntheticPerformance;
    return route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) });
  });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Welcome, Synthetic' })).toBeVisible();
  await expect(page.getByText('70%', { exact: true })).toBeVisible();
  await expect(page.getByText('Pending approval', { exact: true })).toBeVisible();
  await expect(page.getByText('Awaiting scan', { exact: true })).toBeVisible();
  const results = await new AxeBuilder({ page })
    .include('.home-dashboard')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
    .analyze();
  expect(results.violations).toEqual([]);
  await page.screenshot({ path: 'test-results/workspace-desktop.png', fullPage: true });
  await page.getByRole('button', { name: /^Rejected/ }).click();
  await expect(page.getByText('Synthetic Q1 performance workbook', { exact: true })).toHaveCount(0);
  await expect(page.getByText('Synthetic narrative report', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'View all documents' }).click();
  await expect(page).toHaveURL(/\/tasks\?document_status=rejected/);
  await expect(
    page.getByRole('heading', { name: 'Tasks and approvals', exact: true }),
  ).toBeVisible();
  await page.goto('/');
  await page.setViewportSize({ width: 320, height: 760 });
  await expect(page.getByText('Synthetic Q1 performance workbook', { exact: true })).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await page.screenshot({ path: 'test-results/workspace-mobile.png', fullPage: true });
  expect(errors).toEqual([]);
});
