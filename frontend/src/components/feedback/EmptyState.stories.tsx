import type { Meta, StoryObj } from '@storybook/react';
import { EmptyState } from './index';

const meta = {
  title: 'Components/Feedback/Empty State',
  component: EmptyState,
  parameters: {
    docs: {
      description: {
        component: 'Explain why content is absent and offer a next action when available.',
      },
    },
  },
  args: {
    title: 'No synthetic records',
    description: 'Choose a different filter to see sample records.',
  },
} satisfies Meta<typeof EmptyState>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
export const Restricted: Story = {
  args: {
    restricted: true,
    title: 'You don’t have access',
    description: 'Request access from the data owner.',
  },
};
