import type { Meta, StoryObj } from '@storybook/react';
import { Spinner } from './index';

const meta = {
  title: 'Components/Feedback/Spinner',
  component: Spinner,
  parameters: {
    docs: {
      description: {
        component:
          'A short-lived loading indicator. The label is announced and the animation respects reduced motion.',
      },
    },
  },
  args: { label: 'Loading sample' },
} satisfies Meta<typeof Spinner>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
