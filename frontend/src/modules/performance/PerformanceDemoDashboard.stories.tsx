import type { Meta, StoryObj } from '@storybook/react';
import { PerformanceDemoDashboard } from './PerformanceDemoDashboard';

const meta = {
  title: 'CHIETA/Performance/Demonstration dashboard',
  component: PerformanceDemoDashboard,
  args: { initialMode: 'demo' },
  parameters: { layout: 'fullscreen' },
} satisfies Meta<typeof PerformanceDemoDashboard>;

export default meta;
type Story = StoryObj<typeof meta>;

export const SyntheticDemo: Story = {};
