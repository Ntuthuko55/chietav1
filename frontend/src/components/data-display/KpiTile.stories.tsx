import type { Meta, StoryObj } from '@storybook/react';
import { KpiTile } from './index';

const meta = {
  title: 'CHIETA Components/KPI Tiles',
  component: KpiTile,
  parameters: {
    docs: {
      description: {
        component:
          'Show one value and unit. Add context for the period or denominator and a trend only when a comparable period is available.',
      },
    },
  },
  args: { label: 'Sample records', value: '42', context: 'Synthetic demo collection' },
} satisfies Meta<typeof KpiTile>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const Loading: Story = { args: { state: 'loading' } };
export const Error: Story = { args: { state: 'error' } };
export const Trend: Story = {
  args: { trend: { change: '5', direction: 'up', period: 'Previous sample run' } },
};
