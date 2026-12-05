import type { Meta, StoryObj } from '@storybook/react';
import { AnalyticalFlag } from './index';

const meta = {
  title: 'CHIETA Components/Analytical Flags',
  component: AnalyticalFlag,
  parameters: {
    docs: {
      description: {
        component: 'Supplementary flags add context alongside the official robot status.',
      },
    },
  },
  args: { flag: 'ahead' },
} satisfies Meta<typeof AnalyticalFlag>;

export default meta;
type Story = StoryObj<typeof meta>;

export const AllFlags: Story = {
  render: () => (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
      <AnalyticalFlag flag="ahead" />
      <AnalyticalFlag flag="annual-met" />
      <AnalyticalFlag flag="data-review-required" />
      <AnalyticalFlag flag="not-assessed" />
    </div>
  ),
};
