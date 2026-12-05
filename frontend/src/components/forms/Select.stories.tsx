import type { Meta, StoryObj } from '@storybook/react';
import { Select } from './index';

const meta = {
  title: 'Components/Forms/Select',
  component: Select,
  parameters: {
    docs: {
      description: {
        component:
          'Use for one choice. Options can be grouped and individually disabled. The list opens near the trigger or at the bottom on mobile.',
      },
    },
  },
  args: {
    label: 'Reporting period',
    options: [
      { value: 'q1', label: 'First quarter' },
      { value: 'q2', label: 'Second quarter' },
      {
        value: 'annual',
        label: 'Annual',
        disabled: true,
        disabledReason: 'Available once the year closes',
      },
    ],
  },
} satisfies Meta<typeof Select>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = { args: { defaultValue: 'q2' } };
export const Grouped: Story = {
  args: {
    options: [
      {
        label: 'Quarters',
        options: [
          { value: 'q1', label: 'First quarter' },
          { value: 'q2', label: 'Second quarter' },
        ],
      },
      {
        label: 'Aggregates',
        options: [
          { value: 'h1', label: 'Six-monthly' },
          { value: 'annual', label: 'Annual' },
        ],
      },
    ],
  },
};
