import type { Meta, StoryObj } from '@storybook/react';
import { Tabs } from './index';
import { expect, userEvent, within } from '@storybook/test';
const meta = {
  title: 'Components/Navigation/Tabs',
  component: Tabs,
  parameters: {
    docs: {
      description: {
        component: 'Use for related views at the same level. Arrow keys move between tabs.',
      },
    },
  },
  args: {
    label: 'Record views',
    items: [
      { value: 'summary', label: 'Summary', content: 'Synthetic record overview' },
      { value: 'history', label: 'History', content: 'No revisions yet' },
      { value: 'linked', label: 'Links', content: 'No linked records', disabled: true },
    ],
  },
} satisfies Meta<typeof Tabs>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Keyboard: Story = {
  play: async ({ canvasElement }) => {
    const canvas = within(canvasElement);
    await userEvent.click(canvas.getByRole('tab', { name: 'Summary' }));
    await userEvent.keyboard('{ArrowRight}');
    await expect(canvas.getByRole('tab', { name: 'History' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  },
};
