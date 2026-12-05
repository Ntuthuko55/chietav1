import type { Meta, StoryObj } from '@storybook/react';
import { ProgressBar } from './index';

const meta = {
  title: 'Components/Feedback/Progress Bar',
  component: ProgressBar,
  parameters: {
    docs: {
      description: {
        component:
          'Supply a value and maximum for known progress. Omit the value for indeterminate progress.',
      },
    },
  },
  args: { label: 'Sample import progress', value: 68 },
} satisfies Meta<typeof ProgressBar>;

export default meta;
type Story = StoryObj<typeof meta>;
export const Default: Story = {};
export const Indeterminate: Story = { args: { value: undefined } };
