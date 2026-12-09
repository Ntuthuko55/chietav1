import { expect, test } from '@playwright/test';

test('opens authorised performance records and previews a local CSV without sending it to the API', async ({
  page,
}) => {
  const performanceRequests: string[] = [];
  await page.route('**/api/v1/auth/session', (route) =>
    route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify({
        status: 'authenticated',
        display_name: 'Synthetic Demo User',
        roles: [],
      }),
    }),
  );
  await page.route('**/api/v1/performance/**', (route) => {
    const path = new URL(route.request().url()).pathname;
    const body = path.endsWith('/options')
      ? { financial_years: [], periods: [], programmes: [], origins: [], versions: [] }
      : path.endsWith('/trends')
        ? { series: [], note: 'No authorised history in this synthetic test.' }
        : {
            data_origin: null,
            financial_year: null,
            reporting_period: null,
            last_updated_at: null,
            total_indicators: 0,
            valid_reported: 0,
            meeting_target: 0,
            below_target: 0,
            ahead_of_schedule: 0,
            data_quality_concerns: 0,
            readiness: 'NO_DATA',
            programmes: [],
            distribution: [],
            target_actual_by_unit: [],
            attention: [],
            programmes_available: [],
          };
    return route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) });
  });
  page.on('request', (request) => {
    if (request.url().includes('/api/v1/performance/')) performanceRequests.push(request.url());
  });

  await page.goto('/performance/overview');
  await expect(
    page.getByRole('heading', { level: 1, name: 'Organisational Performance Overview' }),
  ).toBeVisible();
  await expect(page.getByText(/Performance calculated from authorised APP records/)).toBeVisible();
  await expect(page.getByText(/DEMONSTRATION DATA/)).toHaveCount(0);
  await expect.poll(() => performanceRequests.length).toBeGreaterThan(0);
  await page.getByRole('button', { name: 'Explore demonstration data' }).click();
  performanceRequests.length = 0;
  await expect(page.getByText(/DEMONSTRATION DATA · SYNTHETIC EXAMPLE ONLY/)).toBeVisible();
  await expect(
    page.getByRole('figure', { name: /Selected-period target comparison/ }),
  ).toBeVisible();
  await expect(page.getByRole('figure', { name: /Actual-to-target ratio trend/ })).toBeVisible();
  await expect(
    page.getByRole('rowheader', { name: 'DEMO-ENR · Participants enrolled' }),
  ).toBeVisible();

  await page.getByLabel('Preview your own CSV').setInputFiles({
    name: 'presentation-sample.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from(
      'programme,indicator_id,indicator,unit,financial_year,reporting_period,target,actual\nSample Programme,S-1,Sample indicator,people,2026/27,Q2,10,12',
    ),
  });
  await expect(page.getByText(/LOCAL CSV PREVIEW · NOT VALIDATED/)).toBeVisible();
  await expect(page.getByRole('rowheader', { name: 'S-1 · Sample indicator' })).toBeVisible();
  await expect(page.getByRole('cell', { name: '12', exact: true })).toBeVisible();
  expect(performanceRequests).toEqual([]);

  await page.setViewportSize({ width: 320, height: 760 });
  await expect(
    page.getByRole('heading', { level: 1, name: 'Organisational Performance Overview' }),
  ).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
});
