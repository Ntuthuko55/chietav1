import type { Meta, StoryObj } from '@storybook/react';
import { ValidationSummaryCards } from './ValidationSummaryCards';

const meta = {
  title: 'APP Validation/Run summary',
  component: ValidationSummaryCards,
  args: {
    summary: {
      indicator_count: 58,
      programme_count: 4,
      finding_count: 12,
      readiness: 'BLOCKED',
      rules_passed: 5,
      rules_total: 8,
    },
  },
} satisfies Meta<typeof ValidationSummaryCards>;

export default meta;
type Story = StoryObj<typeof meta>;

export const SyntheticBlockedRun: Story = {};
export const CleanControl: Story = {
  args: {
    summary: {
      indicator_count: 58,
      programme_count: 4,
      finding_count: 0,
      readiness: 'READY',
      rules_passed: 8,
      rules_total: 8,
    },
  },
};
