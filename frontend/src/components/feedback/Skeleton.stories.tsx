import type { Meta, StoryObj } from '@storybook/react';
import { Skeleton } from './index';

const meta = {
  title: 'Components/Feedback/Skeleton',
  component: Skeleton,
  parameters: {
    docs: {
      description: {
        component:
          'Use placeholders that match the final content structure. Label one placeholder per group to avoid repeated announcements.',
      },
    },
  },
  args: { label: 'Loading records', width: '16rem', height: '1rem' },
} satisfies Meta<typeof Skeleton>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
