import type { Meta, StoryObj } from '@storybook/react';
import { useState } from 'react';
import { expect, userEvent, within } from '@storybook/test';
import { DatasetDetailTabs } from './CataloguePages';

const meta = {
  title: 'Data Catalogue/Dataset detail tabs',
  component: DatasetDetailTabs,
  args: { tab: 'schema', onTabChange: () => undefined, children: 'Synthetic schema summary' },
  render: function Example(args) {
    const [tab, setTab] = useState(args.tab);
    return (
      <DatasetDetailTabs tab={tab} onTabChange={setTab}>
        <section className="catalogue-detail-panel">Synthetic {tab} summary</section>
      </DatasetDetailTabs>
    );
  },
} satisfies Meta<typeof DatasetDetailTabs>;

export default meta;
type Story = StoryObj<typeof meta>;

export const KeyboardNavigation: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(canvas.getByRole('tab', { name: 'Schema' }));
    await userEvent.keyboard('{ArrowRight}');
    await expect(canvas.getByRole('tab', { name: 'Quality profile' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    await expect(canvas.getByRole('tabpanel', { name: 'Quality profile' })).toBeVisible();
  },
};

export const MobileKeyboard: Story = {
  args: { tab: 'schema' },
};
