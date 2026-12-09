import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import type { APIRequestContext } from '@playwright/test';

const storybook = 'http://127.0.0.1:6006';
const librarySection = /^(Foundations|Components|CHIETA Components|Layouts)\//;
const storyGroupCount = 6;
const wcag21AA = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];

interface StoryIndexEntry {
  id: string;
  name: string;
  title: string;
  type: 'docs' | 'story';
}

async function getStoryIndex(request: APIRequestContext) {
  const response = await request.get(`${storybook}/index.json`);
  await expect(response).toBeOK();
  const index = (await response.json()) as { entries: Record<string, StoryIndexEntry> };
  return Object.values(index.entries);
}

test('publishes all baseline component and seven layout documentation pages', async ({
  request,
}) => {
  const entries = await getStoryIndex(request);
  const titles = entries.filter((entry) => entry.type === 'docs').map((entry) => entry.title);
  expect(
    titles.filter((title) => /^(Components|CHIETA Components)\//.test(title)).length,
  ).toBeGreaterThanOrEqual(25);
  expect(titles.filter((title) => title.startsWith('Layouts/'))).toHaveLength(7);
  for (const label of ['Colours', 'Typography', 'Spacing', 'Elevation', 'Icons', 'Themes']) {
    expect(titles).toContain(`Foundations/${label}`);
  }
});

test('applies the three theme previews to component stories', async ({ page }) => {
  for (const theme of ['light', 'dark', 'high-contrast']) {
    await page.goto(
      `${storybook}/iframe.html?id=components-buttons-button--variants&viewMode=story&globals=theme:${theme}`,
    );
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme, {
      timeout: 15_000,
    });
  }
});

test('catalogue detail tabs support keyboard navigation and mobile reflow', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await page.goto(
    `${storybook}/iframe.html?id=data-catalogue-dataset-detail-tabs--mobile-keyboard&viewMode=story`,
  );
  const schema = page.getByRole('tab', { name: 'Schema', selected: true });
  await expect(schema).toBeVisible({ timeout: 15_000 });
  await schema.focus();
  await page.keyboard.press('ArrowRight');
  const quality = page.getByRole('tab', { name: 'Quality profile', selected: true });
  await expect(quality).toBeFocused();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('tab', { name: 'Lineage', selected: true })).toBeFocused();
  await expect(page.getByRole('tabpanel', { name: 'Lineage' })).toBeVisible();
  await page.keyboard.press('End');
  await expect(page.getByRole('tab', { name: 'Activity', selected: true })).toBeFocused();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  const { violations } = await new AxeBuilder({ page }).withTags(wcag21AA).analyze();
  expect(violations.filter(({ impact }) => impact === 'critical' || impact === 'serious')).toEqual(
    [],
  );
});

for (let group = 0; group < storyGroupCount; group += 1) {
  test(`checks Storybook accessibility, group ${group + 1} of ${storyGroupCount}`, async ({
    page,
    request,
  }) => {
    test.setTimeout(120_000);
    const entries = await getStoryIndex(request);
    const stories = entries
      .filter((entry) => entry.type === 'story' && librarySection.test(entry.title))
      .sort((first, second) => first.id.localeCompare(second.id))
      .filter((_, index) => index % storyGroupCount === group);
    expect(stories.length).toBeGreaterThan(0);

    for (const story of stories) {
      const label = `${story.title} / ${story.name}`;
      await test.step(label, async () => {
        await page.goto(`${storybook}/iframe.html?id=${story.id}&viewMode=story`, {
          waitUntil: 'domcontentloaded',
          timeout: 15_000,
        });
        await expect(
          page.locator('#storybook-root:not(:empty), [role="dialog"]').first(),
        ).toBeVisible({ timeout: 15_000 });
        await page.evaluate(() => document.fonts.ready.then(() => undefined));

        const { violations } = await new AxeBuilder({ page }).withTags(wcag21AA).analyze();
        const blocking = violations
          .filter(({ impact }) => impact === 'critical' || impact === 'serious')
          .map(({ id, impact, nodes }) => ({
            rule: id,
            impact,
            targets: nodes.map(({ target }) => target.join(' ')),
          }));
        expect.soft(blocking, `Axe violations in ${label} (${story.id})`).toEqual([]);
      });
    }
  });
}
